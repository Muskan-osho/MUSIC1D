import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - GUITAR ANALYZER
# ============================================================
#
# Input:
#   Demucs 6-stem guitar.wav
#
# Produces:
#   - active guitar regions
#   - estimated notes
#   - pitch range
#   - pitch stability
#   - candidate chord information
#
# IMPORTANT:
# This is an analysis of the separated guitar stem.
# It does NOT guarantee that every detected note/chord
# belongs exclusively to the guitar.
# ============================================================


STEM_FILE = Path(
    "separated/htdemucs_6s/test-song/guitar.wav"
)

OUTPUT_FILE = Path(
    "guitar_analysis.json"
)

SAMPLE_RATE = 24000

FRAME_LENGTH = 4096
HOP_LENGTH = 1024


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
# LOAD AUDIO
# ============================================================


print()
print("=" * 70)
print("MUSIC1D - GUITAR ANALYSIS")
print("=" * 70)
print()

print("Loading guitar stem...")

y, sr = librosa.load(
    STEM_FILE,
    sr=SAMPLE_RATE,
    mono=True,
)

print(
    f"Duration: {len(y) / sr:.2f} seconds"
)


# ============================================================
# RMS ACTIVITY
# ============================================================


print("Calculating activity...")

rms = librosa.feature.rms(
    y=y,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH,
)[0]


max_rms = np.max(rms)

if max_rms > 0:
    normalized_rms = rms / max_rms
else:
    normalized_rms = np.zeros_like(rms)


# Guitar activity threshold.

activity_mask = normalized_rms >= 0.12


times = librosa.frames_to_time(
    np.arange(len(rms)),
    sr=sr,
    hop_length=HOP_LENGTH,
)


# ============================================================
# ACTIVE REGIONS
# ============================================================


def build_regions(mask, times):

    regions = []

    start = None

    for i, active in enumerate(mask):

        if active and start is None:

            start = i

        elif not active and start is not None:

            start_time = times[start]
            end_time = times[i]

            if end_time - start_time >= 0.5:

                regions.append({
                    "start": round(
                        float(start_time),
                        2,
                    ),
                    "end": round(
                        float(end_time),
                        2,
                    ),
                    "duration": round(
                        float(end_time - start_time),
                        2,
                    ),
                })

            start = None

    return regions


regions = build_regions(
    activity_mask,
    times,
)


# ============================================================
# PITCH TRACKING
# ============================================================


print("Estimating guitar pitch...")

f0, voiced_flag, voiced_prob = librosa.pyin(
    y,
    fmin=librosa.note_to_hz("E2"),
    fmax=librosa.note_to_hz("E6"),
    sr=sr,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH,
)


valid = np.isfinite(f0)


if np.any(valid):

    valid_f0 = f0[valid]

    median_f0 = float(
        np.median(valid_f0)
    )

    min_f0 = float(
        np.min(valid_f0)
    )

    max_f0 = float(
        np.max(valid_f0)
    )

    voiced_ratio = float(
        np.mean(valid)
    )

else:

    median_f0 = None
    min_f0 = None
    max_f0 = None
    voiced_ratio = 0.0


# ============================================================
# CONVERT FREQUENCY TO NOTE
# ============================================================


def frequency_to_note(frequency):

    if frequency is None:
        return None

    midi = librosa.hz_to_midi(
        frequency
    )

    midi_note = int(
        round(float(midi))
    )

    octave = (
        midi_note // 12
    ) - 1

    note_name = NOTE_NAMES[
        midi_note % 12
    ]

    return f"{note_name}{octave}"


median_note = frequency_to_note(
    median_f0
)

min_note = frequency_to_note(
    min_f0
)

max_note = frequency_to_note(
    max_f0
)


# ============================================================
# NOTE EVENTS
# ============================================================


print("Extracting candidate note events...")

note_events = []


if np.any(valid):

    previous_note = None
    note_start = None

    for i in range(len(f0)):

        if not np.isfinite(f0[i]):

            if previous_note is not None:

                end_time = times[i]

                if (
                    end_time - note_start
                    >= 0.12
                ):

                    note_events.append({
                        "note": previous_note,
                        "start": round(
                            float(note_start),
                            2,
                        ),
                        "end": round(
                            float(end_time),
                            2,
                        ),
                    })

                previous_note = None
                note_start = None

            continue

        current_note = frequency_to_note(
            f0[i]
        )

        if current_note != previous_note:

            if previous_note is not None:

                end_time = times[i]

                if (
                    end_time - note_start
                    >= 0.12
                ):

                    note_events.append({
                        "note": previous_note,
                        "start": round(
                            float(note_start),
                            2,
                        ),
                        "end": round(
                            float(end_time),
                            2,
                        ),
                    })

            previous_note = current_note
            note_start = times[i]

    if previous_note is not None:

        end_time = times[-1]

        if (
            end_time - note_start
            >= 0.12
        ):

            note_events.append({
                "note": previous_note,
                "start": round(
                    float(note_start),
                    2,
                ),
                "end": round(
                    float(end_time),
                    2,
                ),
            })


# ============================================================
# CHROMA / CHORD CANDIDATES
# ============================================================


print("Estimating chord candidates...")

chroma = librosa.feature.chroma_cqt(
    y=y,
    sr=sr,
    hop_length=HOP_LENGTH,
)


# Basic chord templates.
#
# This is intentionally conservative.
# We call them "candidate" chords rather than
# claiming exact guitar chord identification.


CHORD_TEMPLATES = {

    "C": [0, 4, 7],

    "C#": [1, 5, 8],

    "D": [2, 6, 9],

    "D#": [3, 7, 10],

    "E": [4, 8, 11],

    "F": [0, 5, 9],

    "F#": [1, 6, 10],

    "G": [2, 7, 11],

    "G#": [0, 3, 8],

    "A": [1, 4, 9],

    "A#": [2, 5, 10],

    "B": [3, 6, 11],
}


def estimate_chord(chroma_vector):

    best_name = None
    best_score = -1

    for name, notes in CHORD_TEMPLATES.items():

        score = np.mean(
            chroma_vector[notes]
        )

        if score > best_score:

            best_score = score
            best_name = name

    return (
        best_name,
        float(best_score),
    )


# Analyze approximately every 2 seconds.

chord_candidates = []

window_seconds = 2.0

frames_per_window = int(
    window_seconds
    * sr
    / HOP_LENGTH
)


for start in range(
    0,
    chroma.shape[1],
    frames_per_window,
):

    end = min(
        start + frames_per_window,
        chroma.shape[1],
    )

    chunk = chroma[
        :,
        start:end,
    ]

    if chunk.shape[1] == 0:
        continue

    vector = np.mean(
        chunk,
        axis=1,
    )

    chord, score = estimate_chord(
        vector
    )

    start_time = (
        start
        * HOP_LENGTH
        / sr
    )

    end_time = (
        end
        * HOP_LENGTH
        / sr
    )

    chord_candidates.append({

        "chord": chord,

        "start": round(
            float(start_time),
            2,
        ),

        "end": round(
            float(end_time),
            2,
        ),

        "evidence": round(
            score,
            3,
        ),

    })


# ============================================================
# SUMMARY
# ============================================================


activity_percent = (
    float(np.mean(activity_mask))
    * 100
)


result = {

    "instrument": "guitar",

    "source_stem": str(
        STEM_FILE
    ),

    "duration_seconds": round(
        len(y) / sr,
        3,
    ),

    "activity_percent": round(
        activity_percent,
        2,
    ),

    "pitch": {

        "voiced_ratio": round(
            voiced_ratio,
            4,
        ),

        "median_hz": median_f0,

        "min_hz": min_f0,

        "max_hz": max_f0,

        "median_note": median_note,

        "min_note": min_note,

        "max_note": max_note,

    },

    "active_regions": regions,

    "note_events": note_events,

    "candidate_chords": chord_candidates,

    "warning": (
        "Notes and chords are candidate estimates "
        "from the separated guitar stem. "
        "They are not guaranteed ground truth."
    ),

}


# ============================================================
# SAVE
# ============================================================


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
# TERMINAL OUTPUT
# ============================================================


print()
print("=" * 70)
print("GUITAR ANALYSIS RESULT")
print("=" * 70)
print()

print(
    f"Activity: {activity_percent:.2f}%"
)

print(
    f"Voiced ratio: {voiced_ratio:.2%}"
)

print(
    f"Median pitch: "
    f"{median_f0:.2f} Hz"
    if median_f0 is not None
    else "Median pitch: unavailable"
)

print(
    f"Median note: {median_note}"
)

print(
    f"Pitch range: {min_note} - {max_note}"
)

print(
    f"Active regions: {len(regions)}"
)

print(
    f"Candidate note events: "
    f"{len(note_events)}"
)

print(
    f"Candidate chord windows: "
    f"{len(chord_candidates)}"
)

print()
print(
    f"Saved: {OUTPUT_FILE}"
)
print()