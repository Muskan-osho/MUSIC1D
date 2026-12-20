import librosa
import numpy as np
import json
from pathlib import Path


# ============================================================
# MUSIC1D - SPLIT LARGE VOCAL PHRASES V4
# ============================================================

AUDIO_FILE = Path("separated/htdemucs/test-song/vocals.wav")
INPUT_FILE = Path("vocal_phrases_v4.json")
OUTPUT_FILE = Path("vocal_phrases_v4_split.json")

SAMPLE_RATE = 22050
FRAME_LENGTH = 2048
HOP_LENGTH = 256

# Regions longer than this will be analyzed for internal splits
LONG_REGION_THRESHOLD = 3.5

# Minimum distance between two detected phrase boundaries
MIN_SPLIT_DISTANCE = 0.55

# Search window around a possible split
VALLEY_SEARCH_RADIUS = 0.75

# How deep the energy valley should be
VALLEY_THRESHOLD = 0.72

# Minimum resulting phrase length
MIN_PHRASE_DURATION = 0.30


print("=" * 60)
print("MUSIC1D - VOCAL PHRASE SPLITTER V4")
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

print(f"Sample rate : {sr}")
print(f"Duration    : {duration:.2f}s")


# ============================================================
# LOAD PREVIOUS PHRASES
# ============================================================

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

input_phrases = data["phrases"]

print(f"Input phrases : {len(input_phrases)}")


# ============================================================
# RMS ENERGY
# ============================================================

print()
print("=" * 60)
print("CALCULATING ENERGY")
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

rms_max = np.max(rms)

if rms_max <= 0:
    raise RuntimeError("Audio contains no measurable energy.")

rms_norm = rms / rms_max


# ============================================================
# SMOOTH ENERGY
# ============================================================

smooth_kernel = np.ones(9) / 9

smooth_rms = np.convolve(
    rms_norm,
    smooth_kernel,
    mode="same"
)


# ============================================================
# SPECTRAL FLUX
# ============================================================

print("Calculating spectral flux...")

stft = librosa.stft(
    y,
    n_fft=FRAME_LENGTH,
    hop_length=HOP_LENGTH
)

magnitude = np.abs(stft)

flux = librosa.onset.onset_strength(
    S=magnitude,
    sr=sr,
    hop_length=HOP_LENGTH
)

if np.max(flux) > 0:
    flux = flux / np.max(flux)


# ============================================================
# UTILITY FUNCTIONS
# ============================================================

def nearest_frame(time_value):
    index = np.searchsorted(times, time_value)

    if index <= 0:
        return 0

    if index >= len(times):
        return len(times) - 1

    left = index - 1
    right = index

    if abs(times[left] - time_value) <= abs(times[right] - time_value):
        return left

    return right


def local_energy(time_value):
    index = nearest_frame(time_value)

    radius = max(
        1,
        int(VALLEY_SEARCH_RADIUS * sr / HOP_LENGTH)
    )

    start = max(0, index - radius)
    end = min(len(smooth_rms), index + radius + 1)

    section = smooth_rms[start:end]

    if len(section) == 0:
        return 1.0

    return float(np.min(section))


def local_flux(time_value):
    index = nearest_frame(time_value)

    radius = max(
        1,
        int(VALLEY_SEARCH_RADIUS * sr / HOP_LENGTH)
    )

    start = max(0, index - radius)
    end = min(len(flux), index + radius + 1)

    section = flux[start:end]

    if len(section) == 0:
        return 0.0

    return float(np.max(section))


# ============================================================
# FIND INTERNAL VALLEYS
# ============================================================

def find_split_points(start, end):

    start_index = nearest_frame(start)
    end_index = nearest_frame(end)

    if end_index <= start_index:
        return []

    region_energy = smooth_rms[start_index:end_index + 1]

    if len(region_energy) < 10:
        return []

    # --------------------------------------------------------
    # Find local minima
    # --------------------------------------------------------

    minima = []

    for i in range(2, len(region_energy) - 2):

        value = region_energy[i]

        if (
            value <= region_energy[i - 1]
            and value <= region_energy[i + 1]
            and value <= region_energy[i - 2]
            and value <= region_energy[i + 2]
        ):
            absolute_index = start_index + i
            minima.append(absolute_index)

    # --------------------------------------------------------
    # Score minima
    # --------------------------------------------------------

    candidates = []

    region_max = float(np.max(region_energy))
    region_median = float(np.median(region_energy))

    for index in minima:

        time_value = float(times[index])
        energy_value = float(smooth_rms[index])

        # Normalize valley depth
        if region_max > 0:
            energy_ratio = energy_value / region_max
        else:
            energy_ratio = 1.0

        # A strong spectral change can also indicate
        # the beginning of another vocal phrase.
        flux_value = local_flux(time_value)

        score = (
            (1.0 - energy_ratio) * 0.75
            +
            flux_value * 0.25
        )

        # Only consider sufficiently deep valleys
        if (
            energy_ratio <= VALLEY_THRESHOLD
            or
            energy_value <= region_median * 0.85
        ):
            candidates.append(
                {
                    "time": time_value,
                    "score": score,
                    "energy": energy_value,
                    "energy_ratio": energy_ratio,
                    "flux": flux_value
                }
            )

    # --------------------------------------------------------
    # Sort strongest valleys first
    # --------------------------------------------------------

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    selected = []

    for candidate in candidates:

        point = candidate["time"]

        too_close = False

        for existing in selected:
            if abs(point - existing) < MIN_SPLIT_DISTANCE:
                too_close = True
                break

        if too_close:
            continue

        # Do not create tiny fragments
        if point - start < MIN_PHRASE_DURATION:
            continue

        if end - point < MIN_PHRASE_DURATION:
            continue

        selected.append(point)

    selected.sort()

    return selected


# ============================================================
# SPLIT REGIONS
# ============================================================

print()
print("=" * 60)
print("SPLITTING LARGE REGIONS")
print("=" * 60)

new_phrases = []

for phrase_number, phrase in enumerate(input_phrases, start=1):

    start = float(phrase["start"])
    end = float(phrase["end"])

    length = end - start

    # --------------------------------------------------------
    # Short region
    # --------------------------------------------------------

    if length < LONG_REGION_THRESHOLD:

        new_phrases.append(
            {
                "start": start,
                "end": end
            }
        )

        continue

    # --------------------------------------------------------
    # Long region
    # --------------------------------------------------------

    split_points = find_split_points(
        start,
        end
    )

    boundaries = [start]

    boundaries.extend(split_points)

    boundaries.append(end)

    # --------------------------------------------------------
    # Create smaller regions
    # --------------------------------------------------------

    created = 0

    for i in range(len(boundaries) - 1):

        part_start = boundaries[i]
        part_end = boundaries[i + 1]

        part_duration = part_end - part_start

        if part_duration < MIN_PHRASE_DURATION:
            continue

        new_phrases.append(
            {
                "start": part_start,
                "end": part_end
            }
        )

        created += 1

    print(
        f"{phrase_number:03d} "
        f"{start:8.2f} -> "
        f"{end:8.2f} "
        f"({length:5.2f}s) "
        f"=> {created} parts"
    )


# ============================================================
# CLEAN / MERGE INVALID FRAGMENTS
# ============================================================

cleaned = []

for phrase in new_phrases:

    start = phrase["start"]
    end = phrase["end"]

    if end <= start:
        continue

    if end - start < MIN_PHRASE_DURATION:
        continue

    cleaned.append(
        {
            "start": round(float(start), 3),
            "end": round(float(end), 3),
            "duration": round(float(end - start), 3)
        }
    )


# ============================================================
# GAP INFORMATION
# ============================================================

for index, phrase in enumerate(cleaned):

    if index == 0:

        gap = phrase["start"]

    else:

        previous = cleaned[index - 1]

        gap = (
            phrase["start"]
            -
            previous["end"]
        )

    phrase["gap_before"] = round(
        float(max(0, gap)),
        3
    )


# ============================================================
# SAVE
# ============================================================

output_data = {
    "audio_file": str(AUDIO_FILE),
    "sample_rate": sr,
    "duration": round(duration, 3),
    "source_phrase_count": len(input_phrases),
    "phrase_count": len(cleaned),
    "phrases": cleaned
}

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        output_data,
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# PRINT RESULT
# ============================================================

print()
print("=" * 60)
print("V4 SPLIT VOCAL PHRASES")
print("=" * 60)

for index, phrase in enumerate(cleaned, start=1):

    print(
        f"{index:03d} "
        f"{phrase['start']:8.2f} -> "
        f"{phrase['end']:8.2f} "
        f"({phrase['duration']:5.2f}s) "
        f"gap={phrase['gap_before']:5.2f}s"
    )


print()
print("=" * 60)
print("V4 SPLIT COMPLETE")
print("=" * 60)

print(f"Original phrases : {len(input_phrases)}")
print(f"New phrases      : {len(cleaned)}")
print(f"Audio duration   : {duration:.2f}s")
print(f"Output file      : {OUTPUT_FILE}")