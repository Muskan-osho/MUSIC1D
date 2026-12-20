import json
import os
import re
from pathlib import Path

import librosa
import numpy as np
import torch
import torchaudio
import uroman


# ============================================================
# MUSIC1D - MMS HINDI LYRIC ALIGNMENT WITH QUALITY RETRIES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent


def get_configured_path(environment_variable, default_path):
    value = os.environ.get(environment_variable, default_path)
    path = Path(value)
    return path if path.is_absolute() else BASE_DIR / path


LYRICS_FILE = get_configured_path(
    "MUSIC1D_LYRICS_FILE", "lyrics.json"
)
ACOUSTIC_FILE = get_configured_path(
    "MUSIC1D_WORD_TIMESTAMPS_FILE", "word_timestamps.json"
)
AUDIO_FILE = get_configured_path(
    "MUSIC1D_VOCALS_FILE",
    "separated/htdemucs/test-song/vocals.wav"
)
OUTPUT_FILE = get_configured_path(
    "MUSIC1D_MMS_OUTPUT_FILE", "mms_word_timestamps.json"
)

# Process every line unless temporarily limited for testing.
TEST_LINES = None

# Initial attempt uses the acoustic line interval.
CONTEXT_PADDING = 0.0

# Retry includes surrounding audio but clips results to the line.
RETRY_CONTEXT_PADDING = 0.75

# Review thresholds. These flag suspicious results; they do not
# automatically correct or invent word timestamps.
LOW_SCORE_THRESHOLD = 0.10
VERY_SHORT_WORD_SECONDS = 0.06
LONG_WORD_SECONDS = 2.5
RETRY_LOW_SCORE_RATIO = 0.30
MIN_RETRY_IMPROVEMENT = 0.05

# Words near a line boundary can have been clipped by the line
# interval. Record this rather than silently treating them as exact.
BOUNDARY_CLIP_TOLERANCE = 0.01


# ============================================================
# VALIDATE INPUT FILES
# ============================================================

for input_file in (LYRICS_FILE, ACOUSTIC_FILE, AUDIO_FILE):
    if not input_file.is_file():
        raise FileNotFoundError(
            f"Required input file not found: {input_file}"
        )

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)


# ============================================================
# LOAD INPUT JSON
# ============================================================

with open(LYRICS_FILE, "r", encoding="utf-8") as file:
    lyrics_data = json.load(file)

with open(ACOUSTIC_FILE, "r", encoding="utf-8") as file:
    acoustic_data = json.load(file)

lyrics = lyrics_data.get("lines", [])
acoustic_lines = acoustic_data.get("lines", [])

if not lyrics:
    raise ValueError(f"No lyric lines found in {LYRICS_FILE}")

if len(lyrics) != len(acoustic_lines):
    raise ValueError(
        "Lyrics and acoustic files have different line counts: "
        f"{len(lyrics)} versus {len(acoustic_lines)}. "
        "Confirm both files belong to the same song."
    )

print("=" * 68)
print("MUSIC1D - MMS HINDI LYRIC ALIGNMENT")
print("=" * 68)
print(f"Lyrics:         {LYRICS_FILE}")
print(f"Acoustic data:  {ACOUSTIC_FILE}")
print(f"Vocal audio:    {AUDIO_FILE}")
print(f"Output:         {OUTPUT_FILE}")
print(f"Lyrics lines:   {len(lyrics)}")


# ============================================================
# ROMANIZATION
# ============================================================

uro = uroman.Uroman()
print("uroman ready")


def clean_mms_word(word):
    """Keep lowercase Latin letters for MMS alignment."""
    return re.sub(r"[^a-z]+", "", word.lower())


def romanize_word(word):
    """Convert a Hindi word to a Roman representation."""
    return uro.romanize_string(word, lcode="hin").strip()


def prepare_line(text):
    """
    Keep Hindi display words and corresponding Romanized words.

    A display word is retained only if usable Roman text exists.
    """
    display_words = []
    alignment_words = []

    for original_word in text.split():
        romanized = romanize_word(original_word)

        clean_parts = [
            clean_mms_word(part)
            for part in romanized.split()
        ]
        clean_parts = [part for part in clean_parts if part]

        if not clean_parts:
            continue

        display_words.append(original_word)
        alignment_words.append("".join(clean_parts))

    return display_words, alignment_words


# ============================================================
# ACOUSTIC LINE BOUNDARIES
# ============================================================

def get_line_timing(acoustic_line, lyric):
    """Prefer acoustic boundaries over lyric-source timestamps."""
    start_value = acoustic_line.get("acoustic_start")
    if start_value is None:
        start_value = acoustic_line.get("start")
    if start_value is None:
        start_value = lyric.get(
            "start", lyric.get("lrclib_start", 0.0)
        )

    end_value = acoustic_line.get("acoustic_end")
    if end_value is None:
        end_value = acoustic_line.get("end")
    if end_value is None:
        end_value = lyric.get(
            "end", lyric.get("lrclib_next_start", start_value)
        )

    start = float(start_value)
    end = float(end_value)

    if not np.isfinite(start) or not np.isfinite(end):
        raise ValueError(
            f"Non-finite timing: start={start}, end={end}"
        )

    if start < 0 or end < 0:
        raise ValueError(
            f"Negative timing: start={start}, end={end}"
        )

    if end <= start:
        raise ValueError(
            f"End must be after start: start={start}, end={end}"
        )

    return start, end


# ============================================================
# LOAD MMS MODEL
# ============================================================

device = torch.device("cpu")

print(f"Device: {device}")
print("Loading MMS model...")

bundle = torchaudio.pipelines.MMS_FA
model = bundle.get_model().to(device)
model.eval()

tokenizer = bundle.get_tokenizer()
aligner = bundle.get_aligner()

print("MMS model, tokenizer and aligner ready")


# ============================================================
# LOAD VOCALS
# ============================================================

print("\nLoading vocal audio...")

audio, original_sample_rate = librosa.load(
    str(AUDIO_FILE),
    sr=None,
    mono=True
)

if audio.size == 0:
    raise ValueError(f"Audio file is empty: {AUDIO_FILE}")

if not np.isfinite(audio).all():
    raise ValueError(f"Audio contains invalid samples: {AUDIO_FILE}")

mms_sample_rate = bundle.sample_rate

print(f"Original sample rate: {original_sample_rate} Hz")
print(f"MMS sample rate:      {mms_sample_rate} Hz")

if original_sample_rate != mms_sample_rate:
    print("Resampling audio for MMS...")
    audio = librosa.resample(
        audio,
        orig_sr=original_sample_rate,
        target_sr=mms_sample_rate
    )

sample_rate = mms_sample_rate

waveform = torch.from_numpy(
    np.asarray(audio, dtype=np.float32)
).unsqueeze(0)

audio_duration = waveform.shape[1] / sample_rate

print(f"Audio duration: {audio_duration:.3f} seconds")


# ============================================================
# CONFIDENCE CALCULATION
# ============================================================

def weighted_span_score(spans):
    """
    Calculate confidence weighted by token-span frame count.

    A token occupying more frames contributes more than a token
    occupying just one frame. This changes confidence calculation;
    it does NOT establish whether the word duration is correct.
    """
    weighted_total = 0.0
    total_frames = 0

    for span in spans:
        frame_count = max(
            0, int(span.end) - int(span.start)
        )

        if frame_count == 0:
            continue

        weighted_total += float(span.score) * frame_count
        total_frames += frame_count

    if total_frames == 0:
        return 0.0

    return weighted_total / total_frames


def weighted_word_score(words):
    """Duration-weighted average of the word-level scores."""
    weighted_total = 0.0
    total_duration = 0.0

    for word in words:
        duration = max(
            0.0,
            float(word["end"]) - float(word["start"])
        )

        if duration <= 0:
            continue

        weighted_total += float(word["score"]) * duration
        total_duration += duration

    if total_duration <= 0:
        return 0.0

    return weighted_total / total_duration


# ============================================================
# ALIGN A LINE WITH A SPECIFIED CONTEXT WIDTH
# ============================================================

def align_line_attempt(text, start, end, context_padding):
    """
    Align one lyric line.

    The initial attempt clips timestamps to the original line interval.
    A wider-context retry may retain a boundary-crossing word only when
    its midpoint belongs to this line. Such spans remain flagged for review.

    Suspicious durations and boundary-crossing timestamps are never
    silently treated as verified.
    """
    display_words, roman_words = prepare_line(text)

    if not roman_words:
        return []

    start = max(0.0, float(start))
    end = min(float(end), audio_duration)

    if end <= start:
        return []

    context_start = max(0.0, start - context_padding)
    context_end = min(audio_duration, end + context_padding)

    sample_start = int(context_start * sample_rate)
    sample_end = int(context_end * sample_rate)

    audio_chunk = waveform[:, sample_start:sample_end]

    if audio_chunk.numel() == 0:
        return []

    try:
        with torch.inference_mode():
            emissions, _ = model(audio_chunk)

        tokenized = tokenizer(roman_words)
        token_spans = aligner(emissions[0], tokenized)

    except Exception as error:
        print(f"    Alignment error: {error}")
        return []

    num_frames = emissions.shape[1]

    if num_frames <= 0:
        return []

    chunk_duration = audio_chunk.shape[1] / sample_rate
    seconds_per_frame = chunk_duration / num_frames

    words = []

    for word_index, spans in enumerate(token_spans):
        if word_index >= len(display_words):
            break

        if not spans:
            continue

        frame_start = int(spans[0].start)
        frame_end = int(spans[-1].end)

        if frame_end <= frame_start:
            continue

        # Convert model frame positions to absolute audio times.
        raw_start = (
            context_start + frame_start * seconds_per_frame
        )
        raw_end = (
            context_start + frame_end * seconds_per_frame
        )

        # Detect a model span that crosses the original line boundary.
        crosses_line_boundary = (
            raw_start < start - BOUNDARY_CLIP_TOLERANCE
            or raw_end > end + BOUNDARY_CLIP_TOLERANCE
        )

        if context_padding > 0 and crosses_line_boundary:
            # During a wider-context retry, keep the span only if its
            # midpoint belongs to this line. Do not silently clip it:
            # the global quality audit must see any boundary violation.
            midpoint = (raw_start + raw_end) / 2.0

            if midpoint < start or midpoint >= end:
                continue

            word_start = max(0.0, raw_start)
            word_end = min(audio_duration, raw_end)
        else:
            # Preserve original clipping behavior for the initial attempt
            # and for retry spans fully inside the line interval.
            word_start = max(start, raw_start)
            word_end = min(end, raw_end)

        if word_end <= word_start:
            continue

        score = weighted_span_score(spans)
        duration = word_end - word_start

        timing_flags = []

        if duration < VERY_SHORT_WORD_SECONDS:
            timing_flags.append("very_short_word_span")

        if duration > LONG_WORD_SECONDS:
            timing_flags.append("long_word_span_review")

        if score < LOW_SCORE_THRESHOLD:
            timing_flags.append("low_mms_score")

        if crosses_line_boundary:
            if context_padding > 0:
                timing_flags.append("extends_beyond_line_boundary_review")
            else:
                timing_flags.append("clipped_to_line_boundary")

        words.append({
            "word": display_words[word_index],
            "romanized": roman_words[word_index],
            "start": round(word_start, 3),
            "end": round(word_end, 3),
            "score": round(float(score), 4),
            "timing_flags": timing_flags
        })

    words.sort(key=lambda item: (item["start"], item["end"]))
    return words


# ============================================================
# MEASURE CANDIDATE QUALITY
# ============================================================

def measure_quality(words, expected_word_count, line_start, line_end):
    """
    Compare alignment attempts using coverage, confidence,
    suspicious durations, clipping and overlap.

    This is a heuristic, not proof that words match the singing.
    """
    aligned_count = len(words)

    coverage = (
        aligned_count / expected_word_count
        if expected_word_count else 1.0
    )

    durations = [
        float(word["end"]) - float(word["start"])
        for word in words
    ]

    short_count = sum(
        duration < VERY_SHORT_WORD_SECONDS
        for duration in durations
    )

    long_count = sum(
        duration > LONG_WORD_SECONDS
        for duration in durations
    )

    low_score_count = sum(
        float(word["score"]) < LOW_SCORE_THRESHOLD
        for word in words
    )

    outside_count = sum(
        float(word["start"]) < line_start - 0.01
        or float(word["end"]) > line_end + 0.01
        or float(word["end"]) <= float(word["start"])
        for word in words
    )

    clipped_count = sum(
        "clipped_to_line_boundary" in word.get("timing_flags", [])
        for word in words
    )

    # Count overlaps between neighboring sorted word intervals.
    ordered = sorted(
        words, key=lambda item: (item["start"], item["end"])
    )

    overlap_count = 0
    previous_end = None

    for word in ordered:
        word_start = float(word["start"])
        word_end = float(word["end"])

        if (
            previous_end is not None
            and word_start < previous_end - 0.05
        ):
            overlap_count += 1

        previous_end = max(
            previous_end if previous_end is not None else word_end,
            word_end
        )

    mean_score = weighted_word_score(words)

    low_ratio = (
        low_score_count / aligned_count if aligned_count else 1.0
    )
    short_ratio = (
        short_count / aligned_count if aligned_count else 1.0
    )
    long_ratio = (
        long_count / aligned_count if aligned_count else 1.0
    )
    clipped_ratio = (
        clipped_count / aligned_count if aligned_count else 1.0
    )

    # A higher score is preferable. Coverage is important, but
    # suspicious durations, clipping and weak scores are penalized.
    quality_rank = (
        100.0 * coverage
        + 20.0 * mean_score
        - 10.0 * low_ratio
        - 8.0 * short_ratio
        - 3.0 * long_ratio
        - 8.0 * clipped_ratio
        - 5.0 * overlap_count
        - 25.0 * outside_count
    )

    return {
        "expected_words": expected_word_count,
        "aligned_words": aligned_count,
        "coverage": round(coverage, 4),
        "average_score": round(mean_score, 4),
        "low_score_words": low_score_count,
        "very_short_words": short_count,
        "long_words": long_count,
        "clipped_words": clipped_count,
        "overlapping_word_pairs": overlap_count,
        "boundary_violations": outside_count,
        "quality_rank": round(quality_rank, 4)
    }


def needs_retry(metrics):
    """Determine whether an alignment attempt warrants a retry."""
    count = metrics["aligned_words"]
    expected = metrics["expected_words"]

    if count < expected:
        return True

    if metrics["very_short_words"] > 0:
        return True

    if metrics["long_words"] > 0:
        return True

    if metrics["clipped_words"] > 0:
        return True

    if metrics["boundary_violations"] > 0:
        return True

    if metrics["overlapping_word_pairs"] > 0:
        return True

    if count and (
        metrics["low_score_words"] / count
        >= RETRY_LOW_SCORE_RATIO
    ):
        return True

    if count and metrics["average_score"] < LOW_SCORE_THRESHOLD:
        return True

    return False


def build_quality_flags(words, metrics, line_start, line_end):
    """Attach review flags without changing the word timestamps."""
    flags = []

    if metrics["aligned_words"] < metrics["expected_words"]:
        flags.append("missing_word_spans")

    if metrics["low_score_words"] > 0:
        flags.append("low_mms_scores")

    if metrics["very_short_words"] > 0:
        flags.append("very_short_word_spans")

    if metrics["long_words"] > 0:
        flags.append("long_word_spans_review")

    if metrics["clipped_words"] > 0:
        flags.append("word_spans_clipped_to_line")

    if metrics["boundary_violations"] > 0:
        flags.append("boundary_or_duration_violation")

    if metrics["overlapping_word_pairs"] > 0:
        flags.append("overlapping_word_spans")

    if not flags:
        flags.append("no_automatic_flags")

    return sorted(set(flags))


def retry_is_better(retry_metrics, primary_metrics):
    """
    Choose a retry when coverage is not reduced and quality improves,
    with diagnostic logging and a balanced improvement hurdle.
    """
    retry_count = retry_metrics["aligned_words"]
    primary_count = primary_metrics["aligned_words"]
    retry_rank = retry_metrics["quality_rank"]
    primary_rank = primary_metrics["quality_rank"]

    # Never accept a retry that loses aligned words.
    if retry_count < primary_count:
        print(f"    [Retry Rejected] Loss of coverage: retry has {retry_count} words, primary has {primary_count}.")
        return False

    # More aligned words is useful only if quality is not substantially worse.
    if retry_count > primary_count:
        accepted = retry_rank >= primary_rank - MIN_RETRY_IMPROVEMENT
        print(f"    [Retry Greater Words] retry_rank={retry_rank:.3f}, primary_rank={primary_rank:.3f}, diff={retry_rank - primary_rank:.3f} -> {'ACCEPTED' if accepted else 'REJECTED'}")
        return accepted

    # With equal coverage, require a meaningful quality improvement or reduction in flaws.
    diff = retry_rank - primary_rank
    accepted = diff >= -0.01 and (
        diff >= MIN_RETRY_IMPROVEMENT or 
        retry_metrics["low_score_words"] < primary_metrics["low_score_words"] or
        retry_metrics["very_short_words"] < primary_metrics["very_short_words"]
    )
    print(f"    [Retry Equal Words] retry_rank={retry_rank:.3f}, primary_rank={primary_rank:.3f}, diff={diff:.3f} (threshold {MIN_RETRY_IMPROVEMENT}) -> {'ACCEPTED' if accepted else 'REJECTED'}")
    return accepted



# ============================================================
# PROCESS LYRICS
# ============================================================

results = []

successful_lines = 0
skipped_lines = 0
total_aligned_words = 0
retried_lines = 0
retry_improved_lines = 0

lines_to_process = (
    len(lyrics)
    if TEST_LINES is None
    else min(max(0, int(TEST_LINES)), len(lyrics))
)

print(f"\nLines to process: {lines_to_process}")
print(f"Initial context:  {CONTEXT_PADDING:.2f}s")
print(f"Retry context:    {RETRY_CONTEXT_PADDING:.2f}s\n")


# ============================================================
# MAIN ALIGNMENT LOOP
# ============================================================

for index in range(lines_to_process):
    lyric = lyrics[index]
    acoustic_line = acoustic_lines[index]
    text = str(lyric.get("text", "")).strip()
    line_number = index + 1

    if not text:
        print(f"{line_number:02d}: Empty lyric; skipping.")

        results.append({
            "line_number": line_number,
            "text": text,
            "start": 0.0,
            "end": 0.0,
            "words": [],
            "average_score": 0.0,
            "alignment_attempt": "none",
            "quality_flags": ["empty_lyric"],
            "quality_metrics": {}
        })

        skipped_lines += 1
        continue

    try:
        start, end = get_line_timing(acoustic_line, lyric)

    except (TypeError, ValueError) as error:
        print(f"{line_number:02d}: Invalid timing: {error}")

        results.append({
            "line_number": line_number,
            "text": text,
            "start": 0.0,
            "end": 0.0,
            "words": [],
            "average_score": 0.0,
            "alignment_attempt": "none",
            "quality_flags": ["invalid_line_timing"],
            "quality_metrics": {}
        })

        skipped_lines += 1
        continue

    start = min(start, audio_duration)
    end = min(end, audio_duration)

    print(
        f"{line_number:02d}/{lines_to_process:02d} "
        f"{start:.3f} -> {end:.3f} | {text}"
    )

    if end <= start:
        print("    Invalid or empty interval.")

        results.append({
            "line_number": line_number,
            "text": text,
            "start": round(start, 3),
            "end": round(end, 3),
            "words": [],
            "average_score": 0.0,
            "alignment_attempt": "none",
            "quality_flags": ["invalid_line_interval"],
            "quality_metrics": {}
        })

        skipped_lines += 1
        continue

    display_words, _ = prepare_line(text)
    expected_word_count = len(display_words)

    # Attempt 1: use the original acoustic interval.
    primary_words = align_line_attempt(
        text, start, end, CONTEXT_PADDING
    )

    primary_metrics = measure_quality(
        primary_words, expected_word_count, start, end
    )

    chosen_words = primary_words
    chosen_metrics = primary_metrics
    chosen_attempt = "initial"

    print(
        f"    Initial: {primary_metrics['aligned_words']}/"
        f"{expected_word_count} words; "
        f"score={primary_metrics['average_score']:.4f}; "
        f"rank={primary_metrics['quality_rank']:.3f}"
    )

    # Attempt 2: retry suspicious lines with wider audio context.
    if needs_retry(primary_metrics):
        retried_lines += 1
        print("    Quality warning: retrying with wider context...")

        retry_words = align_line_attempt(
            text, start, end, RETRY_CONTEXT_PADDING
        )

        retry_metrics = measure_quality(
            retry_words, expected_word_count, start, end
        )

        print(
            f"    Retry:   {retry_metrics['aligned_words']}/"
            f"{expected_word_count} words; "
            f"score={retry_metrics['average_score']:.4f}; "
            f"rank={retry_metrics['quality_rank']:.3f}"
        )

        if retry_words and retry_is_better(
            retry_metrics, primary_metrics
        ):
            chosen_words = retry_words
            chosen_metrics = retry_metrics
            chosen_attempt = "retry"
            retry_improved_lines += 1
            print("    Selected: retry")
        else:
            print("    Selected: initial")

    flags = build_quality_flags(
        chosen_words, chosen_metrics, start, end
    )

    average_score = weighted_word_score(chosen_words)

    results.append({
        "line_number": line_number,
        "text": text,
        "start": round(start, 3),
        "end": round(end, 3),
        "words": chosen_words,
        "average_score": round(average_score, 4),
        "alignment_attempt": chosen_attempt,
        "quality_flags": flags,
        "quality_metrics": chosen_metrics
    })

    if chosen_words:
        successful_lines += 1
        total_aligned_words += len(chosen_words)
    else:
        skipped_lines += 1

    print(
        f"    Final: {len(chosen_words)} words; "
        f"flags={', '.join(flags)}"
    )

    for word in chosen_words:
        duration = float(word["end"]) - float(word["start"])
        word_flags = word.get("timing_flags", [])

        print(
            f"      {word['word']} "
            f"{word['start']:.3f} -> {word['end']:.3f} "
            f"(duration {duration:.3f}s, "
            f"score {word['score']:.4f})"
            + (
                f" [REVIEW: {', '.join(word_flags)}]"
                if word_flags else ""
            )
        )

    print()


# ============================================================
# GLOBAL QUALITY AUDIT
# ============================================================

all_words = [
    word
    for line in results
    for word in line.get("words", [])
]

outside_boundary_count = 0
invalid_duration_count = 0
very_short_count = 0
long_count = 0
low_score_count = 0
clipped_word_count = 0
overlapping_word_pairs = 0
missing_word_lines = 0
flagged_lines = 0

for line in results:
    line_start = float(line.get("start", 0.0))
    line_end = float(line.get("end", 0.0))
    words = line.get("words", [])
    metrics = line.get("quality_metrics", {})

    if metrics and (
        metrics.get("aligned_words", 0)
        < metrics.get("expected_words", 0)
    ):
        missing_word_lines += 1

    flags = line.get("quality_flags", [])

    if any(flag != "no_automatic_flags" for flag in flags):
        flagged_lines += 1

    previous_end = None

    for word in words:
        word_start = float(word["start"])
        word_end = float(word["end"])
        duration = word_end - word_start

        if (
            word_start < line_start - 0.01
            or word_end > line_end + 0.01
        ):
            outside_boundary_count += 1

        if duration <= 0:
            invalid_duration_count += 1

        if duration < VERY_SHORT_WORD_SECONDS:
            very_short_count += 1

        if duration > LONG_WORD_SECONDS:
            long_count += 1

        if float(word["score"]) < LOW_SCORE_THRESHOLD:
            low_score_count += 1

        if (
            "clipped_to_line_boundary"
            in word.get("timing_flags", [])
        ):
            clipped_word_count += 1

        if (
            previous_end is not None
            and word_start < previous_end - 0.05
        ):
            overlapping_word_pairs += 1

        previous_end = max(
            previous_end if previous_end is not None else word_end,
            word_end
        )


automatic_quality_passed = (
    outside_boundary_count == 0
    and invalid_duration_count == 0
    and very_short_count == 0
    and long_count == 0
    and low_score_count == 0
    and clipped_word_count == 0
    and overlapping_word_pairs == 0
    and missing_word_lines == 0
)


# ============================================================
# BUILD OUTPUT JSON
# ============================================================

output = {
    "song": lyrics_data.get("title", "Unknown"),
    "artist": lyrics_data.get("artist", "Unknown"),
    "album": lyrics_data.get("album", "Unknown"),
    "method": (
        "MMS forced alignment with Hindi romanization, "
        "duration-weighted confidence and quality retries"
    ),
    "model": "MMS_FA",
    "sample_rate": sample_rate,
    "audio_duration": round(audio_duration, 3),
    "audio_file": str(AUDIO_FILE),
    "lyrics_file": str(LYRICS_FILE),
    "acoustic_file": str(ACOUSTIC_FILE),
    "lines_processed": lines_to_process,
    "total_lyrics_lines": len(lyrics),
    "successful_lines": successful_lines,
    "skipped_or_unaligned_lines": skipped_lines,
    "total_aligned_words": total_aligned_words,
    "initial_context_padding_seconds": CONTEXT_PADDING,
    "retry_context_padding_seconds": RETRY_CONTEXT_PADDING,
    "lines_retried": retried_lines,
    "lines_improved_by_retry": retry_improved_lines,
    "quality_audit": {
        "words_checked": len(all_words),
        "outside_line_boundaries": outside_boundary_count,
        "invalid_durations": invalid_duration_count,
        "very_short_durations": very_short_count,
        "long_durations": long_count,
        "low_score_words": low_score_count,
        "clipped_word_spans": clipped_word_count,
        "overlapping_word_pairs": overlapping_word_pairs,
        "lines_with_missing_word_spans": missing_word_lines,
        "lines_with_quality_flags": flagged_lines,
        "automatic_quality_check_passed": automatic_quality_passed
    },
    # Automatic alignment is not sufficient to certify timing.
    "production_ready": False,
    "timing_quality_review_required": True,
    "lines": results
}


# ============================================================
# WRITE OUTPUT JSON
# ============================================================

with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
    json.dump(output, file, ensure_ascii=False, indent=2)


# ============================================================
# FINAL SUMMARY
# ============================================================

print("=" * 68)
print("MUSIC1D MMS ALIGNMENT SUMMARY")
print("=" * 68)
print(f"Lines processed:              {lines_to_process}")
print(f"Lines with word spans:        {successful_lines}")
print(f"Skipped/unaligned lines:      {skipped_lines}")
print(f"Aligned words:                {total_aligned_words}")
print(f"Lines retried:                {retried_lines}")
print(f"Retries that were selected:   {retry_improved_lines}")
print(f"Outside line boundaries:      {outside_boundary_count}")
print(f"Invalid durations:            {invalid_duration_count}")
print(f"Very short word spans:        {very_short_count}")
print(f"Long word spans:              {long_count}")
print(f"Low-score words:              {low_score_count}")
print(f"Clipped word spans:           {clipped_word_count}")
print(f"Overlapping word pairs:       {overlapping_word_pairs}")
print(f"Lines with missing word spans:{missing_word_lines}")
print(
    "Automatic quality check:      "
    + ("PASS" if automatic_quality_passed else "REVIEW REQUIRED")
)
print(f"Output:                        {OUTPUT_FILE}")
print("Production ready:              NO (audio verification required)")
print("=" * 68)