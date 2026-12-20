
import json
import os
from pathlib import Path

import librosa
import numpy as np


# ------------------------------------------------------------
# MUSIC1D: ACOUSTIC WORD-BOUNDARY REFINEMENT (PROPOSAL MODE)
#
# Reads raw MMS word timestamps and the separated vocal stem.
# Writes a separate JSON file with proposed boundaries.
# Never silently replaces the original timestamps.
# ------------------------------------------------------------

MMS_INPUT = Path(
    os.environ.get(
        "MUSIC1D_MMS_OUTPUT_FILE",
        r"jobs\20261010_161404_dee129db\mms_word_timestamps_test.json",
    )
)

VOCALS_INPUT = Path(
    os.environ.get(
        "MUSIC1D_VOCALS_FILE",
        r"separated\htdemucs\uploaded_audio\vocals.wav",
    )
)

OUTPUT_FILE = MMS_INPUT.with_name("acoustic_refinement_proposals.json")

TARGET_SR = 16000
FRAME_SECONDS = 0.01
HOP_LENGTH = int(TARGET_SR * FRAME_SECONDS)

# Search near each raw boundary, but don't move it arbitrarily far.
NORMAL_SEARCH_SECONDS = 0.35
SUSPICIOUS_SEARCH_SECONDS = 0.75
MAX_NORMAL_SHIFT_SECONDS = 0.25
MAX_SUSPICIOUS_SHIFT_SECONDS = 0.60

MIN_PROPOSED_DURATION = 0.06
MAX_REASONABLE_DURATION = 2.50

# A boundary proposal is only a candidate, never proof of correctness.
MIN_ENERGY_THRESHOLD = 1e-5
LOCAL_PEAK_RATIO = 0.15
LOCAL_PERCENTILE_RATIO = 1.8


def load_json(path):
    with path.open("r", encoding="utf-8-sig") as file:
        return json.load(file)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def get_line_bounds(line, words, duration):
    """Use explicit line bounds when present; otherwise use word bounds."""
    starts = [
        float(w["start"])
        for w in words
        if is_number(w.get("start"))
    ]
    ends = [
        float(w["end"])
        for w in words
        if is_number(w.get("end"))
    ]

    line_start = line.get("start", min(starts) if starts else 0.0)
    line_end = line.get("end", max(ends) if ends else duration)

    try:
        line_start = float(line_start)
        line_end = float(line_end)
    except (TypeError, ValueError):
        line_start = min(starts) if starts else 0.0
        line_end = max(ends) if ends else duration

    return (
        max(0.0, min(line_start, duration)),
        max(0.0, min(line_end, duration)),
    )


def is_number(value):
    try:
        return value is not None and np.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def frame_index(seconds, frame_count):
    return max(0, min(int(round(seconds / FRAME_SECONDS)), frame_count - 1))


def local_activity_threshold(rms, left, right):
    """Estimate a conservative local activity threshold."""
    region = rms[left:right + 1]

    if region.size == 0:
        return MIN_ENERGY_THRESHOLD

    peak = float(np.max(region))
    if peak <= 0:
        return MIN_ENERGY_THRESHOLD

    noise_floor = float(np.percentile(region, 20))
    threshold = max(
        MIN_ENERGY_THRESHOLD,
        noise_floor * LOCAL_PERCENTILE_RATIO,
        peak * LOCAL_PEAK_RATIO,
    )

    # Avoid a threshold above the local peak.
    return min(threshold, peak * 0.90)


def nearest_active_frame(rms, target_seconds, low_seconds, high_seconds):
    """Find active audio near a raw boundary, if any."""
    count = len(rms)
    if count == 0 or high_seconds <= low_seconds:
        return None

    left = frame_index(low_seconds, count)
    right = frame_index(high_seconds, count)
    target = frame_index(target_seconds, count)

    if right < left:
        return None

    threshold = local_activity_threshold(rms, left, right)
    active = np.flatnonzero(rms[left:right + 1] >= threshold) + left

    if active.size == 0:
        return None

    best = int(active[np.argmin(np.abs(active - target))])
    return best * FRAME_SECONDS


def refine_one_word(
    word,
    previous_midpoint,
    next_midpoint,
    line_start,
    line_end,
    rms,
    duration,
):
    raw_start = float(word["start"])
    raw_end = float(word["end"])
    raw_duration = raw_end - raw_start

    result = dict(word)
    result["raw_start"] = round(raw_start, 3)
    result["raw_end"] = round(raw_end, 3)
    result["proposed_start"] = round(raw_start, 3)
    result["proposed_end"] = round(raw_end, 3)
    result["boundary_refinement_status"] = "review_required"
    result["boundary_refinement_reason"] = []
    result["boundary_refinement_method"] = "local_vocal_rms_proposal"

    reasons = result["boundary_refinement_reason"]

    if raw_duration <= 0:
        reasons.append("invalid_raw_duration")
        result["boundary_refinement_status"] = "not_refined"
        return result

    if raw_duration < MIN_PROPOSED_DURATION:
        reasons.append("raw_span_is_very_short")

    if raw_duration > MAX_REASONABLE_DURATION:
        reasons.append("raw_span_is_unusually_long")

    flags = word.get("timing_flags", [])
    if isinstance(flags, list) and "clipped_to_line_boundary" in flags:
        reasons.append("raw_span_was_clipped_to_line_boundary")

    suspicious = (
        raw_duration < MIN_PROPOSED_DURATION
        or raw_duration > MAX_REASONABLE_DURATION
        or "clipped_to_line_boundary" in flags
    )

    search_radius = (
        SUSPICIOUS_SEARCH_SECONDS
        if suspicious
        else NORMAL_SEARCH_SECONDS
    )
    max_shift = (
        MAX_SUSPICIOUS_SHIFT_SECONDS
        if suspicious
        else MAX_NORMAL_SHIFT_SECONDS
    )

    # Neighbor midpoints constrain proposals so words don't cross.
    allowed_start = max(
        line_start,
        previous_midpoint if previous_midpoint is not None else line_start,
        raw_start - max_shift,
    )
    allowed_end = min(
        line_end,
        next_midpoint if next_midpoint is not None else line_end,
        raw_end + max_shift,
    )

    start_low = max(line_start, raw_start - search_radius)
    start_high = min(raw_start + search_radius, allowed_end)
    end_low = max(raw_end - search_radius, allowed_start)
    end_high = min(line_end, raw_end + search_radius)

    proposed_start = nearest_active_frame(
        rms, raw_start, start_low, start_high
    )
    proposed_end = nearest_active_frame(
        rms, raw_end, end_low, end_high
    )

    if proposed_start is None:
        reasons.append("no_local_activity_found_near_start")
    else:
        proposed_start = max(allowed_start, proposed_start)

    if proposed_end is None:
        reasons.append("no_local_activity_found_near_end")
    else:
        proposed_end = min(allowed_end, proposed_end)

    if proposed_start is not None and proposed_end is not None:
        # Only accept a plausible candidate span. Keep raw values untouched.
        if proposed_end - proposed_start >= MIN_PROPOSED_DURATION:
            result["proposed_start"] = round(proposed_start, 3)
            result["proposed_end"] = round(proposed_end, 3)

            shift_start = proposed_start - raw_start
            shift_end = proposed_end - raw_end

            result["proposed_start_shift_seconds"] = round(shift_start, 3)
            result["proposed_end_shift_seconds"] = round(shift_end, 3)

            if abs(shift_start) >= 0.02 or abs(shift_end) >= 0.02:
                reasons.append("vocal_energy_suggests_boundary_change")
            else:
                reasons.append("no_material_boundary_change_suggested")
        else:
            reasons.append("candidate_span_would_be_too_short")

    if not reasons:
        reasons.append("insufficient_evidence_for_change")

    # Deliberately do not set start/end to the proposal.
    result["boundary_refinement_status"] = "review_required"
    return result


def main():
    if not MMS_INPUT.is_absolute():
        input_path = Path.cwd() / MMS_INPUT
    else:
        input_path = MMS_INPUT

    if not VOCALS_INPUT.is_absolute():
        vocals_path = Path.cwd() / VOCALS_INPUT
    else:
        vocals_path = VOCALS_INPUT

    if not input_path.exists():
        raise FileNotFoundError(
            f"MMS input not found: {input_path}\n"
            "Check MUSIC1D_MMS_OUTPUT_FILE."
        )

    if not vocals_path.exists():
        raise FileNotFoundError(
            f"Vocal audio not found: {vocals_path}\n"
            "Check MUSIC1D_VOCALS_FILE."
        )

    print("Music1D acoustic boundary refinement")
    print(f"MMS input: {input_path}")
    print(f"Vocal audio: {vocals_path}")
    print("Loading vocal audio...")

    audio, sr = librosa.load(
        str(vocals_path),
        sr=TARGET_SR,
        mono=True,
    )
    duration = len(audio) / sr

    # 10 ms RMS envelope.
    rms = librosa.feature.rms(
        y=audio,
        frame_length=HOP_LENGTH,
        hop_length=HOP_LENGTH,
        center=True,
    )[0]

    data = load_json(input_path)
    lines = data.get("lines")

    if not isinstance(lines, list):
        raise ValueError("Input JSON must contain a top-level 'lines' list.")

    output = dict(data)
    refined_lines = []
    total_words = 0
    suspicious_words = 0
    proposed_changes = 0

    for line in lines:
        if not isinstance(line, dict):
            refined_lines.append(line)
            continue

        words = line.get("words", [])
        if not isinstance(words, list) or not words:
            refined_lines.append(dict(line))
            continue

        valid_words = [
            w for w in words
            if isinstance(w, dict)
            and is_number(w.get("start"))
            and is_number(w.get("end"))
        ]

        if not valid_words:
            refined_lines.append(dict(line))
            continue

        ordered = sorted(valid_words, key=lambda w: float(w["start"]))
        line_start, line_end = get_line_bounds(line, ordered, duration)

        # Midpoints between adjacent raw spans are conservative guardrails.
        midpoints = []
        for i in range(len(ordered) - 1):
            left_end = float(ordered[i]["end"])
            right_start = float(ordered[i + 1]["start"])
            midpoints.append((left_end + right_start) / 2.0)

        proposals = []
        for i, word in enumerate(ordered):
            previous_midpoint = midpoints[i - 1] if i > 0 else None
            next_midpoint = midpoints[i] if i < len(midpoints) else None

            proposal = refine_one_word(
                word=word,
                previous_midpoint=previous_midpoint,
                next_midpoint=next_midpoint,
                line_start=line_start,
                line_end=line_end,
                rms=rms,
                duration=duration,
            )
            proposals.append(proposal)
            total_words += 1

            raw_duration = float(word["end"]) - float(word["start"])
            if (
                raw_duration < MIN_PROPOSED_DURATION
                or raw_duration > MAX_REASONABLE_DURATION
                or "clipped_to_line_boundary" in word.get("timing_flags", [])
            ):
                suspicious_words += 1

            if (
                abs(proposal["proposed_start"] - float(word["start"])) >= 0.02
                or abs(proposal["proposed_end"] - float(word["end"])) >= 0.02
            ):
                proposed_changes += 1

        # Restore the original order and preserve words without valid times.
        proposal_by_identity = {
            id(original): proposal
            for original, proposal in zip(ordered, proposals)
        }
        refined_line = dict(line)
        refined_line["words"] = [
            proposal_by_identity.get(id(word), dict(word))
            if isinstance(word, dict)
            else word
            for word in words
        ]
        refined_line["acoustic_refinement_status"] = "review_required"
        refined_lines.append(refined_line)

    output["lines"] = refined_lines
    output["acoustic_refinement"] = {
        "method": "local_vocal_rms_proposal",
        "input_mms_file": str(input_path),
        "vocal_audio_file": str(vocals_path),
        "audio_duration_seconds": round(duration, 3),
        "analysis_frame_seconds": FRAME_SECONDS,
        "raw_timestamps_preserved": True,
        "proposals_automatically_applied": False,
        "review_required": True,
        "total_words_processed": total_words,
        "suspicious_raw_spans": suspicious_words,
        "words_with_material_proposals": proposed_changes,
        "warning": (
            "Vocal energy is not phoneme recognition. Proposals may include "
            "breaths, reverberation, accompaniment bleed, or neighboring sounds. "
            "Listen to the audio before accepting any proposed boundary."
        ),
    }

    # Keep output next to the MMS input, not over the original file.
    output_path = input_path.with_name("acoustic_refinement_proposals.json")
    save_json(output_path, output)

    print("\nRefinement proposal complete")
    print(f"Words processed:                 {total_words}")
    print(f"Suspicious raw spans:            {suspicious_words}")
    print(f"Words with proposed changes:     {proposed_changes}")
    print("Original timestamps overwritten: NO")
    print("Automatic corrections applied:   NO")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
