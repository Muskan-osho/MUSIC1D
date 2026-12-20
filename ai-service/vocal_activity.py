import json
import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - CLEAN VOCAL ACTIVITY ANALYSIS
# ============================================================

AUDIO_FILE = Path(
    "separated/htdemucs/test-song/vocals.wav"
)

OUTPUT_FILE = Path(
    "vocal_regions.json"
)


# ============================================================
# SETTINGS
# ============================================================

FRAME_LENGTH = 2048
HOP_LENGTH = 512

# Vocal energy threshold
THRESHOLD = 0.08

# Ignore very tiny fragments
MIN_REGION_DURATION = 0.80

# Merge regions separated by short gaps
MERGE_GAP = 0.70


# ============================================================
# LOAD AUDIO
# ============================================================

print()
print("=" * 60)
print("MUSIC1D - CLEAN VOCAL ACTIVITY ANALYSIS")
print("=" * 60)

print()
print("Loading vocals.wav...")
print()

y, sr = librosa.load(
    AUDIO_FILE,
    sr=None,
    mono=True
)

duration = librosa.get_duration(
    y=y,
    sr=sr
)

print(
    f"Sample rate: {sr} Hz"
)

print(
    f"Duration: {duration:.2f} seconds"
)


# ============================================================
# RMS ENERGY
# ============================================================

print()
print("Analyzing vocal energy...")
print()

rms = librosa.feature.rms(
    y=y,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH
)[0]


times = librosa.frames_to_time(
    np.arange(len(rms)),
    sr=sr,
    hop_length=HOP_LENGTH
)


# ============================================================
# NORMALIZE
# ============================================================

max_energy = np.max(rms)

if max_energy > 0:

    normalized = rms / max_energy

else:

    normalized = rms


# ============================================================
# INITIAL DETECTION
# ============================================================

active = normalized > THRESHOLD

regions = []

start_index = None


for i, is_active in enumerate(active):

    if is_active and start_index is None:

        start_index = i

    elif not is_active and start_index is not None:

        start = times[start_index]
        end = times[i]

        if (
            end - start
            >= MIN_REGION_DURATION
        ):

            regions.append(
                [start, end]
            )

        start_index = None


# Handle final region

if start_index is not None:

    start = times[start_index]
    end = times[-1]

    if (
        end - start
        >= MIN_REGION_DURATION
    ):

        regions.append(
            [start, end]
        )


# ============================================================
# MERGE CLOSE REGIONS
# ============================================================

merged = []


for start, end in regions:

    if not merged:

        merged.append(
            [start, end]
        )

        continue


    previous = merged[-1]

    gap = start - previous[1]


    if gap <= MERGE_GAP:

        previous[1] = end

    else:

        merged.append(
            [start, end]
        )


# ============================================================
# CREATE JSON DATA
# ============================================================

output = []


for number, (start, end) in enumerate(
    merged,
    start=1
):

    output.append({

        "region": number,

        "start": round(
            float(start),
            2
        ),

        "end": round(
            float(end),
            2
        ),

        "duration": round(
            float(end - start),
            2
        )

    })


# ============================================================
# SAVE
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        output,
        file,
        indent=2
    )


# ============================================================
# DISPLAY
# ============================================================

print()
print("=" * 60)
print("CLEAN VOCAL REGIONS")
print("=" * 60)

print()


for region in output:

    print(
        f"{region['region']:02d}. "
        f"{region['start']:7.2f}s -> "
        f"{region['end']:7.2f}s "
        f"({region['duration']:5.2f}s)"
    )


print()
print("=" * 60)

print(
    f"Total clean vocal regions: "
    f"{len(output)}"
)

print(
    f"Saved to: {OUTPUT_FILE}"
)

print("=" * 60)