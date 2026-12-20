
import json
import os
import re
from pathlib import Path

import numpy as np
import librosa


# ============================================================
# MUSIC1D - PHASE 7
# ACOUSTIC WORD ALIGNMENT
#
# Stage 1:
#   - Read LRCLIB line timestamps
#   - Detect vocal activity inside each line region
#   - Handle large instrumental gaps
#   - Create preliminary word timing candidates
#
# Word boundaries are estimated from vocal activity.
# They are NOT phonetic word-level alignments.
# ============================================================


# ============================================================
# INPUT / OUTPUT PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent


def get_configured_path(environment_variable, default_path):
    """
    Resolve a configured path.

    Absolute paths are used directly.
    Relative paths are resolved from the ai-service directory.
    Existing default paths remain unchanged.
    """
    configured_value = os.environ.get(
        environment_variable,
        default_path
    )

    path = Path(configured_value)

    if not path.is_absolute():
        path = BASE_DIR / path

    return path


LYRICS_FILE = get_configured_path(
    "MUSIC1D_LYRICS_FILE",
    "lyrics.json"
)

AUDIO_FILE = get_configured_path(
    "MUSIC1D_VOCALS_FILE",
    "separated/htdemucs/test-song/vocals.wav"
)

OUTPUT_FILE = get_configured_path(
    "MUSIC1D_WORD_TIMESTAMPS_FILE",
    "word_timestamps.json"
)


# ============================================================
# ALIGNMENT SETTINGS
# ============================================================

MIN_VOCAL_DURATION = 0.12

FRAME_LENGTH = 2048
HOP_LENGTH = 256

# Conservative threshold for potentially active vocals.
TOP_DB = 35

# A gap larger than this is treated as extended.
MAX_NORMAL_GAP = 12.0

# Padding around detected vocal regions.
PADDING = 0.08

# Merge vocal regions separated by short silences.
MERGE_GAP = 0.15


# ============================================================
# CHECK FILES
# ============================================================

if not LYRICS_FILE.is_file():
    raise FileNotFoundError(
        f"Lyrics file not found: {LYRICS_FILE}"
    )

if not AUDIO_FILE.is_file():
    raise FileNotFoundError(
        f"Vocal file not found: {AUDIO_FILE}"
    )

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)


# ============================================================
# LOAD LYRICS
# ============================================================

with LYRICS_FILE.open(
    "r",
    encoding="utf-8"
) as file:
    lyrics_data = json.load(file)


lines = lyrics_data.get("lines", [])

if not lines:
    raise RuntimeError(
        f"No lyric lines found in {LYRICS_FILE}"
    )


# ============================================================
# LOAD VOCALS
# ============================================================

print()
print("=" * 60)
print("MUSIC1D - PHASE 7")
print("ACOUSTIC WORD ALIGNMENT")
print("=" * 60)

print()
print(f"Lyrics file : {LYRICS_FILE}")
print(f"Vocal file  : {AUDIO_FILE}")
print(f"Output file : {OUTPUT_FILE}")
print()

audio, sample_rate = librosa.load(
    str(AUDIO_FILE),
    sr=None,
    mono=True
)

if len(audio) == 0:
    raise RuntimeError(
        f"Vocal audio is empty: {AUDIO_FILE}"
    )

duration = len(audio) / sample_rate

print(f"Sample rate : {sample_rate} Hz")
print(f"Audio length: {duration:.3f} seconds")
print()


# ============================================================
# AUDIO ENERGY
# ============================================================

print("Analyzing vocal energy...")

rms = librosa.feature.rms(
    y=audio,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH
)[0]

rms_db = librosa.amplitude_to_db(
    rms,
    ref=np.max
)

frame_times = librosa.frames_to_time(
    np.arange(len(rms_db)),
    sr=sample_rate,
    hop_length=HOP_LENGTH
)


# ============================================================
# CREATE VOCAL MASK
# ============================================================

vocal_mask = rms_db >= -TOP_DB


# ============================================================
# CONVERT MASK TO TIME REGIONS
# ============================================================

regions = []
region_start = None

for index, active in enumerate(vocal_mask):
    time = float(frame_times[index])

    if active and region_start is None:
        region_start = time

    elif not active and region_start is not None:
        region_end = time

        if region_end - region_start >= MIN_VOCAL_DURATION:
            regions.append(
                (region_start, region_end)
            )

        region_start = None


# Handle final region.
if region_start is not None:
    region_end = duration

    if region_end - region_start >= MIN_VOCAL_DURATION:
        regions.append(
            (region_start, region_end)
        )


print(f"Detected audio regions: {len(regions)}")
print()


# ============================================================
# MERGE CLOSE REGIONS
# ============================================================

merged_regions = []

for start, end in regions:
    if not merged_regions:
        merged_regions.append([start, end])
        continue

    previous = merged_regions[-1]

    if start - previous[1] <= MERGE_GAP:
        previous[1] = end
    else:
        merged_regions.append([start, end])


regions = [
    tuple(region)
    for region in merged_regions
]


# ============================================================
# HELPER: VOCAL REGIONS INSIDE A WINDOW
# ============================================================

def get_regions_inside(start, end):
    result = []

    for region_start, region_end in regions:
        if region_end < start:
            continue

        if region_start > end:
            continue

        clipped_start = max(start, region_start)
        clipped_end = min(end, region_end)

        if clipped_end > clipped_start:
            result.append(
                (clipped_start, clipped_end)
            )

    return result


# ============================================================
# WORD SPLITTER
# ============================================================

def split_words(text):
    return re.findall(
        r"[\w\u0900-\u097F]+(?:-[\w\u0900-\u097F]+)*",
        text,
        flags=re.UNICODE
    )


# ============================================================
# WORD DISTRIBUTION
# ============================================================

def distribute_words(words, start, end):
    if not words:
        return []

    duration = max(0.001, end - start)

    weights = [
        max(1, len(word))
        for word in words
    ]

    total_weight = sum(weights)

    current = start
    result = []

    for word, weight in zip(words, weights):
        word_duration = (
            duration * weight / total_weight
        )

        word_start = current
        word_end = current + word_duration

        result.append({
            "word": word,
            "start": round(word_start, 3),
            "end": round(word_end, 3)
        })

        current = word_end

    return result


# ============================================================
# PROCESS LYRIC LINES
# ============================================================

aligned_lines = []

print("=" * 60)
print("ALIGNING LYRIC WINDOWS")
print("=" * 60)
print()

for index, line in enumerate(lines):
    line_number = index + 1

    text = line.get("text", "").strip()

    start = float(line.get("start", 0))

    if index + 1 < len(lines):
        next_start = float(
            lines[index + 1].get("start", start)
        )
    else:
        next_start = duration

    # Clamp the search start to the audio duration.
    start = max(0.0, min(start, duration))
    next_start = max(start, min(next_start, duration))

    gap = next_start - start

    extended_gap = gap > MAX_NORMAL_GAP

    if extended_gap:
        search_end = min(
            next_start,
            start + 12.0
        )
    else:
        search_end = next_start

    vocal_regions = get_regions_inside(
        start,
        search_end
    )

    if vocal_regions:
        acoustic_start = min(
            region[0] for region in vocal_regions
        )

        acoustic_end = max(
            region[1] for region in vocal_regions
        )

        acoustic_start = max(
            start,
            acoustic_start - PADDING
        )

        acoustic_end = min(
            search_end,
            acoustic_end + PADDING
        )

    else:
        # No clear vocal activity was detected.
        acoustic_start = start

        if extended_gap:
            acoustic_end = min(
                start + 5.0,
                next_start
            )
        else:
            acoustic_end = next_start

    words = split_words(text)

    word_data = distribute_words(
        words,
        acoustic_start,
        acoustic_end
    )

    aligned_lines.append({
        "line_number": line_number,
        "text": text,
        "lrclib_start": round(start, 3),
        "lrclib_next_start": round(next_start, 3),
        "lrclib_gap": round(gap, 3),
        "extended_gap": extended_gap,
        "acoustic_start": round(acoustic_start, 3),
        "acoustic_end": round(acoustic_end, 3),
        "words": word_data
    })

    gap_label = " [EXTENDED GAP]" if extended_gap else ""

    print(
        f"{line_number:02d}/{len(lines):02d} "
        f"{start:8.2f} -> {next_start:8.2f} "
        f"{acoustic_start:8.2f} -> {acoustic_end:8.2f}"
        f"{gap_label}"
    )


# ============================================================
# SAVE RESULT
# ============================================================

output = {
    "artist": lyrics_data.get("artist"),
    "title": lyrics_data.get("title"),
    "album": lyrics_data.get("album"),
    "duration_seconds": lyrics_data.get(
        "duration_seconds",
        duration
    ),
    "language": lyrics_data.get("language", "hi"),
    "source": "LRCLIB + vocal stem",
    "alignment_method": "vocal-energy constrained alignment",
    "production_ready": False,
    "audio_file": str(AUDIO_FILE),
    "lyrics_file": str(LYRICS_FILE),
    "lines": aligned_lines
}

with OUTPUT_FILE.open(
    "w",
    encoding="utf-8"
) as file:
    json.dump(
        output,
        file,
        indent=4,
        ensure_ascii=False
    )


# ============================================================
# SUMMARY
# ============================================================

total_words = sum(
    len(line["words"])
    for line in aligned_lines
)

extended_count = sum(
    1
    for line in aligned_lines
    if line["extended_gap"]
)

print()
print("=" * 60)
print("PHASE 7 COMPLETE")
print("=" * 60)
print()

print(f"Lyrics file       : {LYRICS_FILE}")
print(f"Vocal file        : {AUDIO_FILE}")
print(f"Lyric lines       : {len(aligned_lines)}")
print(f"Word candidates   : {total_words}")
print(f"Extended gaps     : {extended_count}")
print(f"Output            : {OUTPUT_FILE}")
print()

print("IMPORTANT:")
print(
    "These are preliminary word boundaries estimated "
    "from vocal-energy regions."
)
print(
    "Words are distributed across each detected region; "
    "their boundaries are not yet phonetic alignments."
)
print(
    "The next stage should verify them against the actual "
    "vocal signal."
)
print()
print("=" * 60)