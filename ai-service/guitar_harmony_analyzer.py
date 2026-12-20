import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - GUITAR HARMONY ANALYZER
# ============================================================
#
# Purpose:
#   Estimate major/minor chord candidates directly from the
#   separated guitar stem.
#
# This is intentionally different from the previous detector:
#
#   Previous:
#       raw chroma -> major-style chord guess
#
#   This version:
#       guitar audio
#           ↓
#       harmonic chroma
#           ↓
#       major + minor chord templates
#           ↓
#       six validated song-level chord candidates
#           ↓
#       temporal smoothing
#           ↓
#       stable chord sections
#
# IMPORTANT:
# Results are estimated guitar harmony candidates.
# They are NOT guaranteed ground-truth chords.
# ============================================================


# ============================================================
# FILES
# ============================================================

GUITAR_FILE = Path(
    "separated/htdemucs_6s/test-song/guitar.wav"
)

OUTPUT_FILE = Path(
    "guitar_harmony_analysis.json"
)


# ============================================================
# AUDIO SETTINGS
# ============================================================

TARGET_SR = 24000

# Longer windows give more stable harmonic information.
WINDOW_SECONDS = 4.0

# Move forward by 2 seconds.
HOP_SECONDS = 2.0

# Ignore extremely quiet windows.
MIN_RMS_RATIO = 0.18


# ============================================================
# CHORDS FROM INDEPENDENT SONG ANALYSIS
# ============================================================

CHORDS = [
    "A",
    "Bm",
    "C#m",
    "D",
    "E",
    "F#m",
]


# ============================================================
# NOTE NAMES
# ============================================================

NOTE_NAMES = [
    "C",
    "C#",
    "D",
    "D#",
    "E",
    "F",
    "F#",
    "G",
    "G#",
    "A",
    "A#",
    "B",
]


# ============================================================
# CHORD DEFINITIONS
# ============================================================
#
# Pitch-class intervals:
#
# Major = root, major 3rd, perfect 5th
# Minor = root, minor 3rd, perfect 5th
# ============================================================

CHORD_INTERVALS = {
    "A": [0, 4, 7],
    "Bm": [0, 3, 7],
    "C#m": [0, 3, 7],
    "D": [0, 4, 7],
    "E": [0, 4, 7],
    "F#m": [0, 3, 7],
}


CHORD_ROOTS = {
    "A": 9,
    "Bm": 11,
    "C#m": 1,
    "D": 2,
    "E": 4,
    "F#m": 6,
}


# ============================================================
# SETTINGS FOR TEMPORAL STABILIZATION
# ============================================================

# Minimum similarity between chroma and chord template.
MIN_SIMILARITY = 0.42

# Penalize changing chords between neighboring windows.
CHANGE_PENALTY = 0.08

# Require this much improvement before changing from the
# previous chord.
SWITCH_MARGIN = 0.025

# Very short final sections are removed.
MIN_SECTION_SECONDS = 3.0


# ============================================================
# BUILD CHORD TEMPLATES
# ============================================================


def build_template(chord):

    root = CHORD_ROOTS[chord]

    intervals = CHORD_INTERVALS[chord]

    template = np.zeros(12, dtype=np.float32)

    for interval in intervals:

        pitch_class = (
            root + interval
        ) % 12

        template[pitch_class] = 1.0

    # Normalize
    norm = np.linalg.norm(template)

    if norm > 0:

        template /= norm

    return template


TEMPLATES = {
    chord: build_template(chord)
    for chord in CHORDS
}


# ============================================================
# COSINE SIMILARITY
# ============================================================


def cosine_similarity(a, b):

    a_norm = np.linalg.norm(a)
    b_norm = np.linalg.norm(b)

    if a_norm == 0 or b_norm == 0:

        return 0.0

    return float(
        np.dot(a, b)
        / (a_norm * b_norm)
    )


# ============================================================
# LOAD AUDIO
# ============================================================


print()
print("=" * 72)
print("MUSIC1D - GUITAR HARMONY ANALYZER")
print("=" * 72)
print()

if not GUITAR_FILE.exists():

    raise FileNotFoundError(
        f"Missing guitar stem:\n{GUITAR_FILE}"
    )


print("Loading guitar stem...")

audio, sr = librosa.load(
    GUITAR_FILE,
    sr=TARGET_SR,
    mono=True,
)


duration = len(audio) / sr


print(
    f"Duration: {duration:.2f} seconds"
)


# ============================================================
# RMS
# ============================================================


print("Calculating guitar activity...")

rms = librosa.feature.rms(
    y=audio,
    frame_length=2048,
    hop_length=512,
)[0]


median_rms = float(
    np.median(rms)
)

max_rms = float(
    np.max(rms)
)


if max_rms > 0:

    activity_threshold = (
        max_rms * MIN_RMS_RATIO
    )

else:

    activity_threshold = 0.0


# ============================================================
# ANALYZE WINDOWS
# ============================================================


print(
    "Analyzing major/minor harmonic content..."
)


window_samples = int(
    WINDOW_SECONDS * sr
)

hop_samples = int(
    HOP_SECONDS * sr
)


windows = []


for start_sample in range(
    0,
    len(audio) - window_samples + 1,
    hop_samples,
):

    end_sample = (
        start_sample
        + window_samples
    )


    start_time = (
        start_sample / sr
    )

    end_time = (
        end_sample / sr
    )


    segment = audio[
        start_sample:end_sample
    ]


    segment_rms = float(
        np.sqrt(
            np.mean(
                segment ** 2
            )
        )
    )


    # --------------------------------------------------------
    # Skip extremely quiet guitar sections
    # --------------------------------------------------------

    if (
        segment_rms
        < activity_threshold
    ):

        continue


    # --------------------------------------------------------
    # Chroma CQT
    # --------------------------------------------------------

    chroma = librosa.feature.chroma_cqt(
        y=segment,
        sr=sr,
        hop_length=512,
        bins_per_octave=36,
        n_chroma=12,
    )


    # Median is more robust than taking only one frame.
    chroma_vector = np.median(
        chroma,
        axis=1,
    )


    # Normalize
    chroma_norm = np.linalg.norm(
        chroma_vector
    )


    if chroma_norm == 0:

        continue


    chroma_vector = (
        chroma_vector
        / chroma_norm
    )


    # --------------------------------------------------------
    # Compare against each known chord
    # --------------------------------------------------------

    scores = {}


    for chord in CHORDS:

        similarity = cosine_similarity(
            chroma_vector,
            TEMPLATES[chord],
        )

        scores[chord] = similarity


    best_chord = max(
        scores,
        key=scores.get,
    )


    best_score = scores[
        best_chord
    ]


    sorted_scores = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True,
    )


    second_score = (
        sorted_scores[1][1]
        if len(sorted_scores) > 1
        else 0.0
    )


    margin = (
        best_score
        - second_score
    )


    windows.append({

        "start": start_time,

        "end": end_time,

        "duration":
            WINDOW_SECONDS,

        "rms":
            segment_rms,

        "best_chord":
            best_chord,

        "similarity":
            best_score,

        "margin":
            margin,

        "scores":
            scores,

    })


# ============================================================
# WINDOW SUMMARY
# ============================================================


print(
    f"Harmonic windows analyzed: "
    f"{len(windows)}"
)


if not windows:

    raise RuntimeError(
        "No usable guitar harmonic windows were found."
    )


# ============================================================
# TEMPORAL RESOLUTION
# ============================================================
#
# The raw best chord can jump:
#
# A -> D -> A -> D
#
# even when the underlying harmony is probably stable.
#
# We therefore walk through time and only switch when the new
# chord has enough evidence to justify a change.
# ============================================================


print(
    "Stabilizing chord sequence..."
)


resolved_windows = []


previous_chord = None


for window in windows:

    scores = window["scores"]


    best_chord = max(
        scores,
        key=scores.get,
    )


    best_score = scores[
        best_chord
    ]


    if previous_chord is None:

        selected = best_chord

    else:

        previous_score = scores[
            previous_chord
        ]


        improvement = (
            best_score
            - previous_score
        )


        # Keep the previous chord unless the new candidate
        # has enough evidence to justify a change.

        if (
            best_chord
            != previous_chord
            and improvement
            < SWITCH_MARGIN
        ):

            selected = previous_chord

        elif (
            best_chord
            != previous_chord
            and improvement
            < CHANGE_PENALTY
        ):

            selected = previous_chord

        else:

            selected = best_chord


    selected_score = scores[
        selected
    ]


    resolved_windows.append({

        "start":
            window["start"],

        "end":
            window["end"],

        "chord":
            selected,

        "similarity":
            selected_score,

        "margin":
            window["margin"],

        "rms":
            window["rms"],

        "all_scores":
            scores,

    })


    previous_chord = selected


# ============================================================
# REMOVE LOW-CONFIDENCE WINDOWS
# ============================================================


usable_windows = []


for window in resolved_windows:

    if (
        window["similarity"]
        >= MIN_SIMILARITY
    ):

        usable_windows.append(
            window
        )


print(
    f"Usable harmonic windows: "
    f"{len(usable_windows)}"
)


# ============================================================
# MERGE CONSECUTIVE CHORDS
# ============================================================


sections = []


for window in usable_windows:

    if not sections:

        sections.append({

            "chord":
                window["chord"],

            "start":
                window["start"],

            "end":
                window["end"],

            "similarities":
                [window["similarity"]],

            "margins":
                [window["margin"]],

        })

        continue


    previous = sections[-1]


    same_chord = (
        previous["chord"]
        == window["chord"]
    )


    gap = (
        window["start"]
        - previous["end"]
    )


    if (
        same_chord
        and gap <= 1.0
    ):

        previous["end"] = (
            window["end"]
        )

        previous["similarities"].append(
            window["similarity"]
        )

        previous["margins"].append(
            window["margin"]
        )

    else:

        sections.append({

            "chord":
                window["chord"],

            "start":
                window["start"],

            "end":
                window["end"],

            "similarities":
                [window["similarity"]],

            "margins":
                [window["margin"]],

        })


# ============================================================
# FINALIZE SECTIONS
# ============================================================


final_sections = []


for section in sections:

    duration_seconds = (
        section["end"]
        - section["start"]
    )


    if (
        duration_seconds
        < MIN_SECTION_SECONDS
    ):

        continue


    avg_similarity = float(
        np.mean(
            section["similarities"]
        )
    )


    avg_margin = float(
        np.mean(
            section["margins"]
        )
    )


    # Simple evidence classification.
    if (
        avg_similarity >= 0.62
        and avg_margin >= 0.05
    ):

        confidence = "high"

    elif (
        avg_similarity >= 0.50
    ):

        confidence = "medium"

    else:

        confidence = "low"


    final_sections.append({

        "chord":
            section["chord"],

        "start":
            round(
                section["start"],
                2,
            ),

        "end":
            round(
                section["end"],
                2,
            ),

        "duration":
            round(
                duration_seconds,
                2,
            ),

        "similarity":
            round(
                avg_similarity,
                3,
            ),

        "margin":
            round(
                avg_margin,
                3,
            ),

        "confidence":
            confidence,

    })


# ============================================================
# BUILD PROGRESSION
# ============================================================


progression = []


for section in final_sections:

    chord = section["chord"]

    if not progression:

        progression.append(chord)

    elif progression[-1] != chord:

        progression.append(chord)


unique_chords = sorted(
    set(progression)
)


# ============================================================
# COVERAGE
# ============================================================


covered_duration = sum(
    section["duration"]
    for section in final_sections
)


coverage = (
    covered_duration / duration
    if duration > 0
    else 0.0
)


# ============================================================
# SAVE RESULT
# ============================================================


result = {

    "instrument":
        "guitar",

    "method":
        "Chroma CQT + major/minor chord templates "
        "+ temporal stabilization",

    "audio":
        str(GUITAR_FILE),

    "duration_seconds":
        round(
            duration,
            3,
        ),

    "candidate_chords":
        CHORDS,

    "window_seconds":
        WINDOW_SECONDS,

    "hop_seconds":
        HOP_SECONDS,

    "harmonic_windows":
        len(windows),

    "usable_windows":
        len(usable_windows),

    "final_sections":
        len(final_sections),

    "progression":
        progression,

    "unique_chords":
        unique_chords,

    "coverage":
        round(
            coverage,
            3,
        ),

    "sections":
        final_sections,

    "warning":
        (
            "Estimated guitar harmony. "
            "Chord labels should be treated as candidates "
            "and validated against the original recording."
        ),

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        result,
        f,
        indent=2,
        ensure_ascii=False,
    )


# ============================================================
# DISPLAY
# ============================================================


print()
print("=" * 72)
print("GUITAR HARMONY RESULT")
print("=" * 72)
print()

print(
    "Candidate progression:"
)

if progression:

    print(
        " → ".join(progression)
    )

else:

    print(
        "No stable progression found."
    )


print()

print(
    "Unique chords:"
)

if unique_chords:

    print(
        ", ".join(unique_chords)
    )

else:

    print("None")


print()

print(
    f"Final sections: "
    f"{len(final_sections)}"
)

print(
    f"Estimated guitar-harmony coverage: "
    f"{coverage:.1%}"
)

print()

print(
    "Chord sections:"
)

for section in final_sections:

    print(
        f"{section['start']:7.2f}s - "
        f"{section['end']:7.2f}s   "
        f"{section['chord']:4s}   "
        f"{section['confidence']:6s}   "
        f"similarity="
        f"{section['similarity']:.3f}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()