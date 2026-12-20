import json
from pathlib import Path


# ============================================================
# MUSIC1D - LYRIC TIMING V6
# SONG-SPECIFIC STRUCTURE
# ============================================================

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
BEAT_FILE = Path("beat_grid.json")
OUTPUT_FILE = Path("lyrics_timed_v6.json")


# ============================================================
# LOAD LYRICS
# ============================================================

with open(LYRICS_FILE, "r", encoding="utf-8") as f:
    lyrics = [
        line.strip()
        for line in f
        if line.strip()
    ]


# ============================================================
# LOAD BEATS
# ============================================================

with open(BEAT_FILE, "r", encoding="utf-8") as f:
    beat_data = json.load(f)


def normalize_beat(item):
    if isinstance(item, (int, float)):
        return float(item)

    for key in (
        "time",
        "timestamp",
        "start",
        "start_time",
    ):
        if key in item:
            return float(item[key])

    raise ValueError(item)


beats = [
    normalize_beat(item)
    for item in beat_data["beats"]
]


# ============================================================
# BEAT HELPERS
# ============================================================

def nearest_beat(value):
    return min(
        beats,
        key=lambda x: abs(x - value)
    )


def snap(value, tolerance=0.18):

    beat = nearest_beat(value)

    if abs(beat - value) <= tolerance:
        return beat

    return value


# ============================================================
# CREATE LINE
# ============================================================

def make_line(number, start, end):

    start = snap(start)
    end = snap(end)

    if end <= start:
        end = start + 0.5

    return {
        "line": number,
        "text": lyrics[number - 1],
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(end - start, 3),
    }


# ============================================================
# TIMING MAP
#
# These boundaries are based on the actual song structure
# observed from the vocal analysis.
#
# The important difference from V5:
#
# We do NOT divide entire sections mathematically.
#
# ============================================================

TIMINGS = {

    # ========================================================
    # CHORUS 1
    # ========================================================

    1: (1.50, 6.21),
    2: (9.29, 11.10),
    3: (12.04, 13.13),
    4: (14.88, 17.55),

    # ========================================================
    # VERSE 1
    # ========================================================

    9: (22.65, 32.39),
    10: (34.02, 43.72),
    11: (44.38, 48.83),
    12: (50.74, 60.19),
    13: (61.44, 69.52),

    # ========================================================
    # CHORUS 2
    # ========================================================

    14: (70.73, 79.60),
    15: (80.17, 84.39),
    16: (85.92, 89.86),
    17: (94.19, 98.17),

    18: (99.41, 102.55),
    19: (102.55, 106.11),
    20: (106.11, 107.97),
    21: (107.97, 110.28),

    # ========================================================
    # VERSE 2
    # ========================================================

    22: (110.90, 115.07),
    23: (115.07, 118.70),
    24: (118.70, 122.46),
    25: (123.24, 124.32),
    26: (124.32, 129.80),
    27: (129.80, 134.65),
    28: (135.33, 140.05),
    29: (140.82, 143.80),
    30: (144.86, 150.36),
    31: (151.13, 155.62),

    # ========================================================
    # CHORUS 3
    # ========================================================

    32: (157.59, 162.99),
    33: (163.89, 166.63),
    34: (166.63, 171.54),
    35: (171.54, 179.26),

    # ========================================================
    # VERSE 3
    # ========================================================

    36: (199.05, 201.14),
    37: (201.14, 211.54),
    38: (212.02, 216.31),
    39: (216.31, 219.49),
    40: (219.49, 225.18),
    41: (225.66, 228.48),

    # ========================================================
    # CHORUS 4
    # ========================================================

    42: (229.02, 231.06),
    43: (231.06, 234.20),
    44: (237.63, 238.84),
    45: (244.31, 244.62),

    # ========================================================
    # VERSE 4
    # ========================================================

    46: (249.02, 254.29),
    47: (255.71, 271.81),
    48: (272.38, 279.41),

    # ========================================================
    # CHORUS 5
    # ========================================================

    49: (280.94, 283.66),
    50: (284.80, 286.35),
    51: (286.35, 288.19),
    52: (288.19, 289.46),

    53: (289.46, 291.23),
    54: (291.23, 292.60),
    55: (292.60, 295.71),
    56: (295.71, 298.13),
}


# ============================================================
# CHORUS 1 SPECIAL RECONSTRUCTION
#
# Lines 5-8 belong to the repeated chorus pattern.
# We don't have enough reliable candidate boundaries in the
# first detected region, so use the repeated musical spacing.
# ============================================================

TIMINGS[5] = (1.50, 4.50)
TIMINGS[6] = (5.71, 9.07)
TIMINGS[7] = (9.29, 11.10)
TIMINGS[8] = (12.04, 13.13)


# ============================================================
# BUILD OUTPUT
# ============================================================

lines = []

for number in range(1, 57):

    if number not in TIMINGS:
        print(
            f"WARNING: missing timing for line {number}"
        )
        continue

    start, end = TIMINGS[number]

    lines.append(
        make_line(
            number,
            start,
            end
        )
    )


# ============================================================
# OVERLAP CHECK
# ============================================================

print()
print("=" * 80)
print("OVERLAP CHECK")
print("=" * 80)

for i in range(len(lines) - 1):

    current = lines[i]
    next_line = lines[i + 1]

    if current["end"] > next_line["start"]:

        print(
            f"OVERLAP: "
            f"{current['line']} -> "
            f"{next_line['line']}"
        )


# ============================================================
# DURATION CHECK
# ============================================================

print()
print("=" * 80)
print("DURATION CHECK")
print("=" * 80)

for item in lines:

    if item["duration"] < 0.40:
        print(
            f"VERY SHORT: "
            f"{item['line']:02d} "
            f"{item['duration']:.2f}s"
        )

    if item["duration"] > 12.0:
        print(
            f"VERY LONG: "
            f"{item['line']:02d} "
            f"{item['duration']:.2f}s"
        )


# ============================================================
# OUTPUT
# ============================================================

output = {
    "song": "test-song",
    "lyrics_count": len(lines),
    "bpm": beat_data.get("bpm"),
    "method": "song_specific_v6",
    "lines": lines,
}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        output,
        f,
        indent=2,
        ensure_ascii=False
    )


# ============================================================
# PRINT RESULT
# ============================================================

print()
print("=" * 80)
print("MUSIC1D - V6 LYRIC TIMING")
print("=" * 80)

print(
    f"Lyrics : {len(lines)}"
)

print(
    f"BPM    : {beat_data.get('bpm')}"
)

print(
    f"Output : {OUTPUT_FILE}"
)

print()

for item in lines:

    print(
        f"{item['line']:02d}. "
        f"{item['start']:7.2f} -> "
        f"{item['end']:7.2f} "
        f"({item['duration']:5.2f}s) "
        f"{item['text']}"
    )

print()
print("=" * 80)
print("DONE")
print("=" * 80)