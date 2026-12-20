import librosa
import numpy as np
import json
from pathlib import Path


# ============================================================
# MUSIC1D - VOCAL PHRASE ANALYZER V4
# ============================================================

AUDIO_FILE = Path(
    "separated/htdemucs/test-song/vocals.wav"
)

BEAT_FILE = Path(
    "beat_grid.json"
)

OUTPUT_FILE = Path(
    "vocal_phrases_v4.json"
)


# ============================================================
# SETTINGS
# ============================================================

SAMPLE_RATE = 22050

FRAME_LENGTH = 2048
HOP_LENGTH = 256

# Energy threshold relative to the vocal track.
ENERGY_THRESHOLD_RATIO = 0.12

# Minimum vocal phrase duration.
MIN_PHRASE_DURATION = 0.25

# Very small gaps can belong to the same sung phrase.
MAX_INTERNAL_GAP = 0.35

# Minimum gap that we consider a meaningful phrase break.
MIN_PHRASE_GAP = 0.40

# Smooth energy over this many frames.
SMOOTH_FRAMES = 7


# ============================================================
# LOAD AUDIO
# ============================================================

print("=" * 60)
print("MUSIC1D - VOCAL PHRASE ANALYZER V4")
print("=" * 60)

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
# RMS ENERGY
# ============================================================

print()
print("=" * 60)
print("ANALYZING VOCAL ENERGY")
print("=" * 60)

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
# NORMALIZE ENERGY
# ============================================================

rms_max = np.max(rms)

if rms_max <= 0:
    raise RuntimeError(
        "Vocal audio contains no measurable energy."
    )

normalized = rms / rms_max


# ============================================================
# SMOOTH ENERGY
# ============================================================

kernel = np.ones(
    SMOOTH_FRAMES
) / SMOOTH_FRAMES

smooth = np.convolve(
    normalized,
    kernel,
    mode="same"
)


# ============================================================
# DYNAMIC THRESHOLD
# ============================================================

threshold = max(
    ENERGY_THRESHOLD_RATIO,
    np.percentile(
        smooth,
        35
    )
)

print(
    f"Energy threshold : {threshold:.4f}"
)


# ============================================================
# ACTIVE FRAMES
# ============================================================

active = smooth >= threshold


# ============================================================
# BUILD RAW REGIONS
# ============================================================

raw_regions = []

inside = False
start_time = None

for index, is_active in enumerate(active):

    current_time = times[index]

    if is_active and not inside:

        inside = True
        start_time = current_time

    elif not is_active and inside:

        inside = False

        end_time = current_time

        if (
            end_time - start_time
            >= MIN_PHRASE_DURATION
        ):
            raw_regions.append(
                (
                    start_time,
                    end_time
                )
            )


# Handle final active region.

if inside:

    end_time = duration

    if (
        end_time - start_time
        >= MIN_PHRASE_DURATION
    ):
        raw_regions.append(
            (
                start_time,
                end_time
            )
        )


# ============================================================
# MERGE SMALL GAPS
# ============================================================

merged_regions = []

for start, end in raw_regions:

    if not merged_regions:

        merged_regions.append(
            [start, end]
        )

        continue

    previous_start = (
        merged_regions[-1][0]
    )

    previous_end = (
        merged_regions[-1][1]
    )

    gap = start - previous_end

    if gap <= MAX_INTERNAL_GAP:

        merged_regions[-1][1] = end

    else:

        merged_regions.append(
            [start, end]
        )


# ============================================================
# REMOVE VERY SHORT REGIONS
# ============================================================

final_regions = []

for start, end in merged_regions:

    if (
        end - start
        >= MIN_PHRASE_DURATION
    ):

        final_regions.append(
            {
                "start": round(
                    float(start),
                    3
                ),
                "end": round(
                    float(end),
                    3
                ),
                "duration": round(
                    float(end - start),
                    3
                )
            }
        )


# ============================================================
# FIND PHRASE GAPS
# ============================================================

for index, region in enumerate(
    final_regions
):

    if index == 0:

        region["gap_before"] = round(
            region["start"],
            3
        )

    else:

        previous = (
            final_regions[index - 1]
        )

        gap = (
            region["start"]
            - previous["end"]
        )

        region["gap_before"] = round(
            gap,
            3
        )


# ============================================================
# SAVE
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        {
            "audio_file": str(
                AUDIO_FILE
            ),
            "sample_rate": sr,
            "duration": round(
                duration,
                3
            ),
            "threshold": round(
                float(threshold),
                5
            ),
            "phrase_count": len(
                final_regions
            ),
            "phrases": final_regions
        },
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# PRINT RESULTS
# ============================================================

print()
print("=" * 60)
print("V4 VOCAL PHRASES")
print("=" * 60)

for index, region in enumerate(
    final_regions,
    start=1
):

    print(
        f"{index:03d} "
        f"{region['start']:8.2f} -> "
        f"{region['end']:8.2f} "
        f"({region['duration']:5.2f}s) "
        f"gap={region['gap_before']:5.2f}s"
    )


# ============================================================
# SUMMARY
# ============================================================

print()
print("=" * 60)
print("V4 COMPLETE")
print("=" * 60)

print(
    f"Detected phrases : "
    f"{len(final_regions)}"
)

print(
    f"Audio duration   : "
    f"{duration:.2f}s"
)

print(
    f"Output file      : "
    f"{OUTPUT_FILE}"
)