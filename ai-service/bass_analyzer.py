import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - BASS ANALYZER
# ============================================================
#
# Purpose:
#   Analyze the separated bass stem and estimate:
#
#   - Bass activity
#   - Fundamental frequency
#   - Musical note
#   - Note range
#   - Stable bass-note regions
#   - Root-note movement
#
# IMPORTANT:
#   These are estimated bass notes.
#   They are NOT guaranteed ground truth.
# ============================================================


# ============================================================
# FILES
# ============================================================

BASS_FILE = Path(
    "separated/htdemucs_6s/test-song/bass.wav"
)

OUTPUT_FILE = Path(
    "bass_analysis.json"
)


# ============================================================
# AUDIO SETTINGS
# ============================================================

TARGET_SR = 24000

# Bass fundamentals are normally much lower than guitar.
FMIN = 35.0
FMAX = 350.0

FRAME_LENGTH = 4096
HOP_LENGTH = 512

# A note must persist for approximately this long before
# becoming a stable candidate.
MIN_NOTE_SECONDS = 0.35

# Merge tiny gaps between the same note.
MAX_MERGE_GAP = 0.25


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
# HELPERS
# ============================================================


def hz_to_note(frequency):
    """
    Convert frequency in Hz to nearest equal-temperament note.
    """

    if frequency is None:
        return None

    if not np.isfinite(frequency):
        return None

    if frequency <= 0:
        return None

    midi = (
        69
        + 12
        * np.log2(
            frequency / 440.0
        )
    )

    midi_note = int(
        round(midi)
    )

    octave = (
        midi_note // 12
    ) - 1

    note = NOTE_NAMES[
        midi_note % 12
    ]

    return f"{note}{octave}"


def note_name_only(note):
    """
    Remove octave and return pitch class.
    """

    if not note:
        return None

    if len(note) >= 2 and note[1] == "#":
        return note[:2]

    return note[:1]


def median_or_zero(values):

    if not values:
        return 0.0

    return float(
        np.median(values)
    )


# ============================================================
# LOAD AUDIO
# ============================================================

print()
print("=" * 72)
print("MUSIC1D - BASS ANALYZER")
print("=" * 72)
print()

if not BASS_FILE.exists():

    raise FileNotFoundError(
        f"Missing bass stem:\n{BASS_FILE}"
    )


print("Loading bass stem...")

audio, sr = librosa.load(
    BASS_FILE,
    sr=TARGET_SR,
    mono=True,
)

duration = (
    len(audio) / sr
)

print(
    f"Duration: {duration:.2f} seconds"
)


# ============================================================
# RMS ACTIVITY
# ============================================================

print("Calculating bass activity...")

rms = librosa.feature.rms(
    y=audio,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH,
)[0]

max_rms = float(
    np.max(rms)
)

median_rms = float(
    np.median(rms)
)

# Relative activity threshold.
activity_threshold = (
    max_rms * 0.15
)


active_frames = (
    rms >= activity_threshold
)

activity_ratio = (
    float(
        np.mean(active_frames)
    )
    if len(active_frames)
    else 0.0
)


# ============================================================
# PITCH ESTIMATION
# ============================================================

print("Estimating bass fundamental frequency...")

f0, voiced_flag, voiced_prob = (
    librosa.pyin(
        audio,
        fmin=FMIN,
        fmax=FMAX,
        sr=sr,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
        fill_na=np.nan,
    )
)


times = librosa.times_like(
    f0,
    sr=sr,
    hop_length=HOP_LENGTH,
)


# ============================================================
# BUILD FRAME DATA
# ============================================================

frame_data = []

for i in range(len(f0)):

    frequency = f0[i]

    probability = (
        float(
            voiced_prob[i]
        )
        if np.isfinite(
            voiced_prob[i]
        )
        else 0.0
    )

    frame_rms = (
        float(rms[i])
        if i < len(rms)
        else 0.0
    )


    # Require both pitch confidence and meaningful signal.
    if (
        np.isfinite(frequency)
        and probability >= 0.55
        and frame_rms
        >= activity_threshold
    ):

        note = hz_to_note(
            frequency
        )

        pitch_class = note_name_only(
            note
        )

        frame_data.append({

            "time":
                float(times[i]),

            "frequency":
                float(frequency),

            "probability":
                probability,

            "rms":
                frame_rms,

            "note":
                note,

            "pitch_class":
                pitch_class,

        })


# ============================================================
# BASIC PITCH STATISTICS
# ============================================================

frequencies = [
    x["frequency"]
    for x in frame_data
]

notes = [
    x["note"]
    for x in frame_data
]


if frequencies:

    median_frequency = float(
        np.median(
            frequencies
        )
    )

    min_frequency = float(
        np.min(
            frequencies
        )
    )

    max_frequency = float(
        np.max(
            frequencies
        )
    )

    median_note = hz_to_note(
        median_frequency
    )

    lowest_note = hz_to_note(
        min_frequency
    )

    highest_note = hz_to_note(
        max_frequency
    )

else:

    median_frequency = 0.0
    min_frequency = 0.0
    max_frequency = 0.0

    median_note = None
    lowest_note = None
    highest_note = None


# ============================================================
# BUILD CONTIGUOUS NOTE REGIONS
# ============================================================

print(
    "Extracting stable bass-note regions..."
)


regions = []


current = None


for item in frame_data:

    pitch_class = item[
        "pitch_class"
    ]

    time = item[
        "time"
    ]

    if current is None:

        current = {

            "pitch_class":
                pitch_class,

            "start":
                time,

            "end":
                time,

            "frequencies":
                [
                    item[
                        "frequency"
                    ]
                ],

            "probabilities":
                [
                    item[
                        "probability"
                    ]
                ],

        }

        continue


    gap = (
        time
        - current["end"]
    )


    same_note = (
        pitch_class
        == current[
            "pitch_class"
        ]
    )


    if same_note and gap <= MAX_MERGE_GAP:

        current["end"] = time

        current[
            "frequencies"
        ].append(
            item[
                "frequency"
            ]
        )

        current[
            "probabilities"
        ].append(
            item[
                "probability"
            ]
        )

    else:

        duration_region = (
            current["end"]
            - current["start"]
        )


        if (
            duration_region
            >= MIN_NOTE_SECONDS
        ):

            regions.append(
                current
            )


        current = {

            "pitch_class":
                pitch_class,

            "start":
                time,

            "end":
                time,

            "frequencies":
                [
                    item[
                        "frequency"
                    ]
                ],

            "probabilities":
                [
                    item[
                        "probability"
                    ]
                ],

        }


# Add final region.

if current is not None:

    duration_region = (
        current["end"]
        - current["start"]
    )

    if (
        duration_region
        >= MIN_NOTE_SECONDS
    ):

        regions.append(
            current
        )


# ============================================================
# FINALIZE REGIONS
# ============================================================


final_regions = []


for region in regions:

    start = float(
        region["start"]
    )

    end = float(
        region["end"]
    )

    region_duration = (
        end - start
    )


    median_region_frequency = (
        float(
            np.median(
                region[
                    "frequencies"
                ]
            )
        )
    )


    average_probability = (
        float(
            np.mean(
                region[
                    "probabilities"
                ]
            )
        )
    )


    note = hz_to_note(
        median_region_frequency
    )


    final_regions.append({

        "note":
            note,

        "pitch_class":
            region[
                "pitch_class"
            ],

        "start":
            round(
                start,
                2,
            ),

        "end":
            round(
                end,
                2,
            ),

        "duration":
            round(
                region_duration,
                2,
            ),

        "median_frequency":
            round(
                median_region_frequency,
                2,
            ),

        "pitch_confidence":
            round(
                average_probability,
                3,
            ),

    })


# ============================================================
# REMOVE IMMEDIATE DUPLICATES
# ============================================================
#
# Sometimes pitch tracking produces:
#
# A2 -> A2 -> A2
#
# across tiny separate regions.
#
# Merge those again here.
# ============================================================


stable_regions = []


for region in final_regions:

    if not stable_regions:

        stable_regions.append(
            region.copy()
        )

        continue


    previous = stable_regions[-1]


    gap = (
        region["start"]
        - previous["end"]
    )


    same_pitch = (
        region["pitch_class"]
        == previous[
            "pitch_class"
        ]
    )


    if (
        same_pitch
        and gap <= MAX_MERGE_GAP
    ):

        previous["end"] = (
            region["end"]
        )

        previous["duration"] = (
            previous["end"]
            - previous["start"]
        )

        previous[
            "pitch_confidence"
        ] = max(
            previous[
                "pitch_confidence"
            ],
            region[
                "pitch_confidence"
            ],
        )

    else:

        stable_regions.append(
            region.copy()
        )


# ============================================================
# ROOT MOVEMENT
# ============================================================


root_progression = []


for region in stable_regions:

    pitch_class = region[
        "pitch_class"
    ]


    if not root_progression:

        root_progression.append(
            pitch_class
        )

        continue


    if (
        root_progression[-1]
        != pitch_class
    ):

        root_progression.append(
            pitch_class
        )


unique_pitch_classes = sorted(
    set(root_progression)
)


# ============================================================
# SAVE
# ============================================================


result = {

    "instrument":
        "bass",

    "source":
        str(BASS_FILE),

    "duration_seconds":
        round(
            duration,
            3,
        ),

    "sample_rate":
        sr,

    "activity":
        round(
            activity_ratio,
            3,
        ),

    "pitch": {

        "median_frequency_hz":
            round(
                median_frequency,
                2,
            ),

        "median_note":
            median_note,

        "lowest_note":
            lowest_note,

        "highest_note":
            highest_note,

        "min_frequency_hz":
            round(
                min_frequency,
                2,
            ),

        "max_frequency_hz":
            round(
                max_frequency,
                2,
            ),

        "voiced_frames":
            len(frame_data),

    },

    "root_progression":
        root_progression,

    "unique_pitch_classes":
        unique_pitch_classes,

    "stable_note_regions":
        len(stable_regions),

    "regions":
        stable_regions,

    "warning":
        (
            "Estimated bass notes from the separated bass stem. "
            "Pitch tracking may contain octave errors or "
            "non-bass bleed."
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
# TERMINAL OUTPUT
# ============================================================


print()
print("=" * 72)
print("BASS ANALYSIS RESULT")
print("=" * 72)
print()

print(
    f"Bass activity: "
    f"{activity_ratio:.2%}"
)

print(
    f"Voiced frames: "
    f"{len(frame_data)}"
)

print(
    f"Median frequency: "
    f"{median_frequency:.2f} Hz"
)

print(
    f"Median note: "
    f"{median_note}"
)

print(
    f"Pitch range: "
    f"{lowest_note} - "
    f"{highest_note}"
)

print(
    f"Stable note regions: "
    f"{len(stable_regions)}"
)

print()

print(
    "Root-note progression:"
)

if root_progression:

    print(
        " → ".join(
            root_progression
        )
    )

else:

    print(
        "No stable progression found."
    )


print()

print(
    "Unique bass notes:"
)

if unique_pitch_classes:

    print(
        ", ".join(
            unique_pitch_classes
        )
    )

else:

    print("None")


print()

print(
    "First bass-note regions:"
)

for region in stable_regions[:40]:

    print(
        f"{region['start']:7.2f}s - "
        f"{region['end']:7.2f}s   "
        f"{region['note']:4s}   "
        f"confidence="
        f"{region['pitch_confidence']:.3f}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()