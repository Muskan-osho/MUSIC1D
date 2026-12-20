import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - VOCAL MELODY ANALYZER
# ============================================================

AUDIO_FILE = Path(
    "separated/htdemucs/test-song/vocals.wav"
)

PHRASE_FILE = Path(
    "vocal_phrases_v4_final.json"
)

OUTPUT_FILE = Path(
    "vocal_melody_analysis.json"
)


# ============================================================
# SETTINGS
# ============================================================

SAMPLE_RATE = 24000

FRAME_LENGTH = 2048
HOP_LENGTH = 256

# Human singing fundamental-frequency range.
FMIN = librosa.note_to_hz("C2")
FMAX = librosa.note_to_hz("C7")

# Minimum confidence for accepting a pitch frame.
MIN_PITCH_CONFIDENCE = 0.65

# Minimum voiced ratio for a phrase to receive melody data.
MIN_VOICED_RATIO = 0.25

# Minimum duration for a stable note event.
MIN_NOTE_DURATION = 0.12

# Maximum pitch jump between neighboring frames
# before treating the movement cautiously.
MAX_MELODY_JUMP_SEMITONES = 12


# ============================================================
# NOTE HELPERS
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


def hz_to_note(frequency):
    """
    Convert frequency to nearest musical note.
    """

    if frequency <= 0:
        return None

    midi = librosa.hz_to_midi(frequency)

    midi_rounded = int(
        round(float(midi))
    )

    octave = (
        midi_rounded // 12
    ) - 1

    note_name = NOTE_NAMES[
        midi_rounded % 12
    ]

    return f"{note_name}{octave}"


def hz_to_midi_value(frequency):
    """
    Convert frequency to MIDI pitch.
    """

    if frequency <= 0:
        return None

    return float(
        librosa.hz_to_midi(frequency)
    )


def median_or_none(values):
    """
    Safe median helper.
    """

    if len(values) == 0:
        return None

    return float(
        np.median(values)
    )


def percentile_or_none(values, percentile):
    """
    Safe percentile helper.
    """

    if len(values) == 0:
        return None

    return float(
        np.percentile(
            values,
            percentile
        )
    )


# ============================================================
# NOTE EVENT EXTRACTION
# ============================================================

def build_note_events(
    times,
    frequencies,
    confidences
):
    """
    Convert stable frame-level pitches
    into approximate musical note events.
    """

    events = []

    current_note = None
    current_start = None
    current_pitches = []
    current_confidences = []

    def finish_event(end_time):

        nonlocal current_note
        nonlocal current_start
        nonlocal current_pitches
        nonlocal current_confidences

        if current_note is None:
            return

        duration = (
            end_time
            - current_start
        )

        if duration >= MIN_NOTE_DURATION:

            median_frequency = (
                median_or_none(
                    current_pitches
                )
            )

            median_confidence = (
                median_or_none(
                    current_confidences
                )
            )

            events.append(
                {
                    "note": current_note,
                    "start": round(
                        float(current_start),
                        3
                    ),
                    "end": round(
                        float(end_time),
                        3
                    ),
                    "duration": round(
                        float(duration),
                        3
                    ),
                    "median_frequency": round(
                        median_frequency,
                        2
                    ),
                    "pitch_confidence": round(
                        median_confidence,
                        3
                    ),
                }
            )

        current_note = None
        current_start = None
        current_pitches = []
        current_confidences = []

    for time, frequency, confidence in zip(
        times,
        frequencies,
        confidences
    ):

        valid = (
            np.isfinite(frequency)
            and
            frequency > 0
            and
            confidence >= MIN_PITCH_CONFIDENCE
        )

        if not valid:

            finish_event(
                float(time)
            )

            continue

        note = hz_to_note(
            float(frequency)
        )

        if note is None:

            finish_event(
                float(time)
            )

            continue

        # ----------------------------------------------------
        # Start first note.
        # ----------------------------------------------------

        if current_note is None:

            current_note = note
            current_start = float(time)

            current_pitches = [
                float(frequency)
            ]

            current_confidences = [
                float(confidence)
            ]

            continue

        # ----------------------------------------------------
        # Same note.
        # ----------------------------------------------------

        if note == current_note:

            current_pitches.append(
                float(frequency)
            )

            current_confidences.append(
                float(confidence)
            )

            continue

        # ----------------------------------------------------
        # Different note.
        # ----------------------------------------------------

        finish_event(
            float(time)
        )

        current_note = note
        current_start = float(time)

        current_pitches = [
            float(frequency)
        ]

        current_confidences = [
            float(confidence)
        ]

    # Finish final event.

    if len(times) > 0:

        finish_event(
            float(times[-1])
            + HOP_LENGTH / SAMPLE_RATE
        )

    return events


# ============================================================
# MELODY MOVEMENT
# ============================================================

def analyze_melody_movement(
    note_events
):
    """
    Analyze interval movement between
    consecutive detected note events.
    """

    movements = []

    for previous, current in zip(
        note_events[:-1],
        note_events[1:]
    ):

        previous_midi = librosa.note_to_midi(
            previous["note"]
        )

        current_midi = librosa.note_to_midi(
            current["note"]
        )

        interval = (
            current_midi
            - previous_midi
        )

        movements.append(
            {
                "from": previous["note"],
                "to": current["note"],
                "semitones": int(interval),
                "start": previous["start"],
                "end": current["start"],
            }
        )

    if not movements:

        return {
            "movement_count": 0,
            "ascending": 0,
            "descending": 0,
            "same_note": 0,
            "average_interval": None,
            "max_interval": None,
            "movements": [],
        }

    ascending = sum(
        1
        for item in movements
        if item["semitones"] > 0
    )

    descending = sum(
        1
        for item in movements
        if item["semitones"] < 0
    )

    same_note = sum(
        1
        for item in movements
        if item["semitones"] == 0
    )

    intervals = [
        item["semitones"]
        for item in movements
    ]

    return {
        "movement_count": len(
            movements
        ),
        "ascending": ascending,
        "descending": descending,
        "same_note": same_note,
        "average_interval": round(
            float(
                np.mean(
                    np.abs(intervals)
                )
            ),
            3
        ),
        "max_interval": int(
            np.max(
                np.abs(intervals)
            )
        ),
        "movements": movements,
    }


# ============================================================
# PHRASE ANALYSIS
# ============================================================

def analyze_phrase(
    phrase,
    times,
    frequencies,
    confidences
):
    """
    Analyze pitch inside one vocal phrase.
    """

    start = float(
        phrase["start"]
    )

    end = float(
        phrase["end"]
    )

    mask = (
        (times >= start)
        &
        (times <= end)
    )

    phrase_times = times[mask]
    phrase_frequencies = frequencies[mask]
    phrase_confidences = confidences[mask]

    if len(phrase_times) == 0:

        return {
            **phrase,
            "voiced_ratio": 0.0,
            "pitch_confidence": 0.0,
            "median_frequency": None,
            "median_note": None,
            "pitch_min": None,
            "pitch_max": None,
            "note_events": [],
            "melody": analyze_melody_movement([]),
        }

    valid = (
        np.isfinite(
            phrase_frequencies
        )
        &
        (phrase_frequencies > 0)
        &
        (
            phrase_confidences
            >= MIN_PITCH_CONFIDENCE
        )
    )

    valid_frequencies = (
        phrase_frequencies[valid]
    )

    valid_confidences = (
        phrase_confidences[valid]
    )

    voiced_ratio = (
        len(valid_frequencies)
        /
        len(phrase_times)
    )

    if len(valid_frequencies) == 0:

        return {
            **phrase,
            "voiced_ratio": round(
                float(voiced_ratio),
                3
            ),
            "pitch_confidence": 0.0,
            "median_frequency": None,
            "median_note": None,
            "pitch_min": None,
            "pitch_max": None,
            "note_events": [],
            "melody": analyze_melody_movement([]),
        }

    median_frequency = (
        median_or_none(
            valid_frequencies
        )
    )

    median_note = hz_to_note(
        median_frequency
    )

    pitch_min = float(
        np.min(
            valid_frequencies
        )
    )

    pitch_max = float(
        np.max(
            valid_frequencies
        )
    )

    note_events = build_note_events(
        phrase_times[valid],
        valid_frequencies,
        valid_confidences
    )

    melody = analyze_melody_movement(
        note_events
    )

    confidence = median_or_none(
        valid_confidences
    )

    return {
        **phrase,
        "voiced_ratio": round(
            float(voiced_ratio),
            3
        ),
        "pitch_confidence": round(
            float(confidence),
            3
        ),
        "median_frequency": round(
            median_frequency,
            2
        ),
        "median_note": median_note,
        "pitch_min": round(
            pitch_min,
            2
        ),
        "pitch_max": round(
            pitch_max,
            2
        ),
        "pitch_min_note": hz_to_note(
            pitch_min
        ),
        "pitch_max_note": hz_to_note(
            pitch_max
        ),
        "note_events": note_events,
        "melody": melody,
    }


# ============================================================
# MAIN
# ============================================================

print("=" * 60)
print("MUSIC1D - VOCAL MELODY ANALYZER")
print("=" * 60)


# ============================================================
# LOAD AUDIO
# ============================================================

print()
print("Loading vocals:")
print(AUDIO_FILE)

y, sr = librosa.load(
    AUDIO_FILE,
    sr=SAMPLE_RATE,
    mono=True
)

duration = librosa.get_duration(
    y=y,
    sr=sr
)

print(
    f"Sample rate : {sr}"
)

print(
    f"Duration    : {duration:.2f}s"
)


# ============================================================
# LOAD PHRASES
# ============================================================

with open(
    PHRASE_FILE,
    "r",
    encoding="utf-8"
) as f:

    phrase_data = json.load(f)

phrases = phrase_data[
    "phrases"
]

print(
    f"Vocal phrases : {len(phrases)}"
)


# ============================================================
# PITCH DETECTION
# ============================================================

print()
print("=" * 60)
print("ANALYZING VOCAL PITCH")
print("=" * 60)

print(
    "Running librosa.pyin..."
)

f0, voiced_flag, voiced_prob = (
    librosa.pyin(
        y,
        fmin=FMIN,
        fmax=FMAX,
        sr=sr,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
        fill_na=np.nan
    )
)

times = librosa.times_like(
    f0,
    sr=sr,
    hop_length=HOP_LENGTH
)

# ------------------------------------------------------------
# librosa.pyin provides a voiced probability.
# We also require a valid F0.
# ------------------------------------------------------------

valid_pitch = (
    np.isfinite(f0)
    &
    (f0 > 0)
)

valid_prob = np.where(
    np.isfinite(voiced_prob),
    voiced_prob,
    0.0
)

print(
    f"Pitch frames : {len(f0)}"
)

print(
    f"Valid F0     : "
    f"{np.sum(valid_pitch)}"
)


# ============================================================
# GLOBAL VOCAL MELODY
# ============================================================

global_valid = (
    valid_pitch
    &
    (
        valid_prob
        >= MIN_PITCH_CONFIDENCE
    )
)

global_frequencies = (
    f0[global_valid]
)

global_confidences = (
    valid_prob[global_valid]
)

global_times = (
    times[global_valid]
)

global_voiced_ratio = (
    np.sum(global_valid)
    /
    len(f0)
)

global_median_frequency = (
    median_or_none(
        global_frequencies
    )
)

global_pitch_min = (
    float(
        np.min(
            global_frequencies
        )
    )
    if len(global_frequencies)
    else None
)

global_pitch_max = (
    float(
        np.max(
            global_frequencies
        )
    )
    if len(global_frequencies)
    else None
)

global_note_events = build_note_events(
    global_times,
    global_frequencies,
    global_confidences
)

global_melody = analyze_melody_movement(
    global_note_events
)


# ============================================================
# PHRASE ANALYSIS
# ============================================================

print()
print("=" * 60)
print("ANALYZING VOCAL PHRASES")
print("=" * 60)

phrase_results = []

for index, phrase in enumerate(
    phrases,
    start=1
):

    result = analyze_phrase(
        phrase,
        times,
        f0,
        valid_prob
    )

    result["phrase_number"] = index

    phrase_results.append(
        result
    )

    if (
        result["voiced_ratio"]
        >= MIN_VOICED_RATIO
        and
        result["median_note"] is not None
    ):

        print(
            f"{index:03d} "
            f"{result['start']:7.2f} -> "
            f"{result['end']:7.2f} "
            f"{result['median_note']:>4} "
            f"voiced="
            f"{result['voiced_ratio']:.2f} "
            f"conf="
            f"{result['pitch_confidence']:.2f}"
        )


# ============================================================
# SUMMARY STATISTICS
# ============================================================

usable_phrases = [
    phrase
    for phrase in phrase_results
    if (
        phrase["voiced_ratio"]
        >= MIN_VOICED_RATIO
        and
        phrase["median_note"] is not None
    )
]

all_phrase_notes = [
    phrase["median_note"]
    for phrase in usable_phrases
]

unique_notes = sorted(
    set(all_phrase_notes),
    key=lambda note: (
        librosa.note_to_midi(note)
    )
)

# ------------------------------------------------------------
# Confidence classification.
# ------------------------------------------------------------

if (
    global_voiced_ratio >= 0.45
    and
    len(global_frequencies) > 0
):

    overall_confidence = "high"

elif (
    global_voiced_ratio >= 0.25
    and
    len(global_frequencies) > 0
):

    overall_confidence = "medium"

else:

    overall_confidence = "low"


# ============================================================
# SAVE RESULT
# ============================================================

output = {
    "instrument": "vocals",
    "source": str(AUDIO_FILE),
    "duration_seconds": round(
        float(duration),
        3
    ),
    "sample_rate": sr,

    "pitch_detection": {
        "method": "librosa.pyin",
        "fmin_hz": round(
            float(FMIN),
            3
        ),
        "fmax_hz": round(
            float(FMAX),
            3
        ),
        "minimum_pitch_confidence": (
            MIN_PITCH_CONFIDENCE
        ),
    },

    "summary": {
        "voiced_ratio": round(
            float(global_voiced_ratio),
            3
        ),
        "pitch_confidence": round(
            median_or_none(
                global_confidences
            )
            if len(global_confidences)
            else 0.0,
            3
        ),
        "median_frequency_hz": (
            round(
                global_median_frequency,
                2
            )
            if global_median_frequency
            else None
        ),
        "median_note": (
            hz_to_note(
                global_median_frequency
            )
            if global_median_frequency
            else None
        ),
        "pitch_min_hz": (
            round(
                global_pitch_min,
                2
            )
            if global_pitch_min
            else None
        ),
        "pitch_max_hz": (
            round(
                global_pitch_max,
                2
            )
            if global_pitch_max
            else None
        ),
        "pitch_min_note": (
            hz_to_note(
                global_pitch_min
            )
            if global_pitch_min
            else None
        ),
        "pitch_max_note": (
            hz_to_note(
                global_pitch_max
            )
            if global_pitch_max
            else None
        ),
        "note_event_count": len(
            global_note_events
        ),
        "usable_phrase_count": len(
            usable_phrases
        ),
        "overall_confidence": (
            overall_confidence
        ),
    },

    "unique_phrase_notes": unique_notes,

    "melody": global_melody,

    "phrase_melody": phrase_results,

    "warning": (
        "Vocal melody is an estimated F0-based analysis. "
        "Pitch tracking can be affected by vibrato, breath, "
        "consonants, harmonies, vocal effects, and overlapping voices."
    ),
}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        output,
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# FINAL OUTPUT
# ============================================================

print()
print("=" * 60)
print("VOCAL MELODY SUMMARY")
print("=" * 60)

print(
    f"Voiced ratio       : "
    f"{global_voiced_ratio * 100:.1f}%"
)

print(
    f"Pitch confidence   : "
    f"{median_or_none(global_confidences) * 100:.1f}%"
    if len(global_confidences)
    else "Pitch confidence   : 0.0%"
)

print(
    f"Median note        : "
    f"{hz_to_note(global_median_frequency)}"
    if global_median_frequency
    else "Median note        : None"
)

print(
    f"Pitch range        : "
    f"{hz_to_note(global_pitch_min)} "
    f"-> "
    f"{hz_to_note(global_pitch_max)}"
    if global_pitch_min
    and global_pitch_max
    else "Pitch range        : None"
)

print(
    f"Note events        : "
    f"{len(global_note_events)}"
)

print(
    f"Usable phrases     : "
    f"{len(usable_phrases)} / "
    f"{len(phrases)}"
)

print(
    f"Overall confidence : "
    f"{overall_confidence}"
)

print()
print(
    "Unique phrase notes:"
)

print(
    " -> ".join(unique_notes)
    if unique_notes
    else "None"
)

print()
print(
    "Output:"
)

print(
    OUTPUT_FILE
)

print()
print("=" * 60)
print("VOCAL MELODY ANALYSIS COMPLETE")
print("=" * 60)