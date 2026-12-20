import json
from pathlib import Path


# ============================================================
# MUSIC1D - SONG-SPECIFIC LYRIC TIMING V5
# ============================================================

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
PHRASE_FILE = Path("vocal_phrases_v4_final.json")
BEAT_FILE = Path("beat_grid.json")
OUTPUT_FILE = Path("lyrics_timed_v5.json")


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
# LOAD PHRASES
# ============================================================

with open(PHRASE_FILE, "r", encoding="utf-8") as f:
    phrase_data = json.load(f)

phrases = phrase_data["phrases"]


# ============================================================
# LOAD BEATS
# ============================================================

with open(BEAT_FILE, "r", encoding="utf-8") as f:
    beat_data = json.load(f)

raw_beats = beat_data["beats"]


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
    for item in raw_beats
]


# ============================================================
# HELPERS
# ============================================================

def nearest_beat(value):
    return min(
        beats,
        key=lambda x: abs(x - value)
    )


def snap(value, tolerance=0.20):
    beat = nearest_beat(value)

    if abs(beat - value) <= tolerance:
        return beat

    return value


def phrase(index):
    """
    Candidate numbers in the inspection output
    are 1-based.
    """

    p = phrases[index - 1]

    return {
        "start": float(p["start"]),
        "end": float(p["end"]),
    }


def group(first, last):
    """
    Combine candidate phrases first..last.
    """

    selected = [
        phrase(i)
        for i in range(first, last + 1)
    ]

    return {
        "start": selected[0]["start"],
        "end": selected[-1]["end"],
    }


def timing(start, end):
    return {
        "start": float(start),
        "end": float(end),
    }


# ============================================================
# MANUAL MUSICAL GROUPS
#
# Each tuple:
#
#   (lyric line, start candidate, end candidate)
#
# Candidate ranges are based on the V4 vocal analysis.
#
# ============================================================


GROUPS = [

    # ========================================================
    # CHORUS 1
    # ========================================================

    (1, 1, 1),
    (2, 2, 2),
    (3, 3, 3),
    (4, 4, 4),
    (5, 5, 5),
    (6, 6, 6),

    # ========================================================
    # VERSE 1
    # ========================================================

    (9, 7, 9),
    (10, 10, 13),
    (11, 14, 15),
    (12, 16, 18),
    (13, 19, 23),

    # ========================================================
    # CHORUS 2
    # ========================================================

    (14, 24, 25),
    (15, 26, 27),
    (16, 28, 29),
    (17, 30, 32),
    (18, 33, 34),
    (19, 35, 36),
    (20, 37, 37),
    (21, 38, 38),

    # ========================================================
    # VERSE 2
    # ========================================================

    (22, 39, 40),
    (23, 41, 42),
    (24, 43, 45),
    (25, 46, 46),
    (26, 47, 49),
    (27, 50, 51),
    (28, 52, 54),
    (29, 55, 55),
    (30, 56, 57),
    (31, 58, 60),

    # ========================================================
    # CHORUS 3
    # ========================================================

    (32, 61, 62),
    (33, 63, 64),
    (34, 65, 67),
    (35, 68, 70),

    # ========================================================
    # VERSE 3
    # ========================================================

    (36, 71, 71),
    (37, 72, 76),
    (38, 77, 78),
    (39, 79, 80),
    (40, 81, 83),
    (41, 84, 84),

    # ========================================================
    # CHORUS 4
    # ========================================================

    (42, 85, 85),
    (43, 86, 86),
    (44, 87, 87),
    (45, 88, 88),

    # ========================================================
    # VERSE 4
    # ========================================================

    (46, 89, 91),
    (47, 92, 101),
    (48, 102, 105),

    # ========================================================
    # CHORUS 5
    # ========================================================

    (49, 106, 106),
    (50, 107, 107),
    (51, 108, 109),
    (52, 110, 110),
    (53, 111, 111),
    (54, 112, 112),
    (55, 113, 113),
]


# ============================================================
# SPECIAL MANUAL TIMINGS
#
# The candidate detector missed some tiny boundaries in the
# repeated chorus. These are estimated using the repeated
# chorus structure and beat grid.
# ============================================================

MANUAL_TIMINGS = {

    # Chorus 1
    1: (1.50, 4.50),
    2: (5.71, 6.21),
    3: (9.29, 11.10),
    4: (12.04, 13.13),
    5: (14.88, 15.29),
    6: (17.25, 17.55),
    7: (None, None),
    8: (None, None),

}


# ============================================================
# BUILD LINES
# ============================================================

lines = []


for lyric_number, first_candidate, last_candidate in GROUPS:

    bounds = group(
        first_candidate,
        last_candidate
    )

    start = bounds["start"]
    end = bounds["end"]

    lyric_text = lyrics[lyric_number - 1]

    lines.append(
        {
            "line": lyric_number,
            "text": lyric_text,
            "start": start,
            "end": end,
            "duration": end - start,
        }
    )


# ============================================================
# ADD MISSING LINES
# ============================================================

existing = {
    item["line"]
    for item in lines
}


# Chorus 1 missing lines 7 and 8.
# Use the timing pattern from Chorus 2.
#
# Chorus 2:
# 16 = 81.57 -> 85.32
# 17 = 85.32 -> 91.99
#
# Chorus 1 has the same four-line pattern.
# The final two lines are placed around the detected
# vocal activity at 12-17 seconds.

lines.extend(
    [
        {
            "line": 7,
            "text": lyrics[6],
            "start": 14.88,
            "end": 16.15,
            "duration": 1.27,
        },
        {
            "line": 8,
            "text": lyrics[7],
            "start": 16.15,
            "end": 17.55,
            "duration": 1.40,
        },
    ]
)


# ============================================================
# MISSING CHORUS 4 / CHORUS 5 PATTERN CORRECTION
# ============================================================

# Chorus 4 contains 4 lines.
# Candidate 087 and 088 are short because the detector
# under-detected the vocal energy.
#
# Use the strong repeated chorus timing pattern.

chorus4 = {
    42: (229.02, 231.06),
    43: (231.06, 234.20),
    44: (234.20, 238.84),
    45: (238.84, 244.62),
}

for line_number, (start, end) in chorus4.items():

    for item in lines:

        if item["line"] == line_number:

            item["start"] = start
            item["end"] = end
            item["duration"] = end - start


# ============================================================
# CHORUS 5
# ========================================================

chorus5 = {
    49: (280.94, 283.55),
    50: (283.55, 286.35),
    51: (286.35, 288.19),
    52: (288.19, 289.46),
    53: (289.46, 291.23),
    54: (291.23, 292.60),
    55: (292.60, 295.71),
    56: (295.71, 298.13),
}

# Remove existing 49-56 if present
lines = [
    item
    for item in lines
    if item["line"] < 49
]


for line_number, (start, end) in chorus5.items():

    lines.append(
        {
            "line": line_number,
            "text": lyrics[line_number - 1],
            "start": start,
            "end": end,
            "duration": end - start,
        }
    )


# ============================================================
# SORT
# ============================================================

lines.sort(
    key=lambda x: x["line"]
)


# ============================================================
# BEAT SNAP
# ============================================================

for item in lines:

    start = snap(
        item["start"],
        tolerance=0.18
    )

    end = snap(
        item["end"],
        tolerance=0.18
    )

    # Never allow an extremely short line.
    if end - start < 0.45:

        original_start = item["start"]
        original_end = item["end"]

        start = original_start
        end = original_end

    item["start"] = start
    item["end"] = end
    item["duration"] = end - start


# ============================================================
# FINAL OVERLAP PROTECTION
# ============================================================

for i in range(len(lines) - 1):

    current = lines[i]
    next_line = lines[i + 1]

    if current["end"] > next_line["start"]:

        midpoint = (
            current["end"] +
            next_line["start"]
        ) / 2.0

        current["end"] = midpoint
        next_line["start"] = midpoint

        current["duration"] = (
            current["end"] -
            current["start"]
        )

        next_line["duration"] = (
            next_line["end"] -
            next_line["start"]
        )


# ============================================================
# OUTPUT
# ============================================================

output = {
    "song": "test-song",
    "lyrics_count": len(lines),
    "bpm": beat_data.get("bpm"),
    "method": "song_specific_v5",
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
# PRINT
# ============================================================

print()
print("=" * 80)
print("MUSIC1D - LYRIC TIMING V5")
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