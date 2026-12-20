import json
from pathlib import Path


PHRASE_FILE = Path("vocal_phrases_v4_final.json")
LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")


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
    data = json.load(f)

phrases = data["phrases"]


# ============================================================
# SONG SECTIONS
# ============================================================

SECTIONS = [
    (1, 8, "CHORUS 1"),
    (9, 13, "VERSE 1"),
    (14, 21, "CHORUS 2"),
    (22, 31, "VERSE 2"),
    (32, 35, "CHORUS 3"),
    (36, 41, "VERSE 3"),
    (42, 45, "CHORUS 4"),
    (46, 48, "VERSE 4"),
    (49, 56, "CHORUS 5"),
]


# ============================================================
# DISPLAY PHRASES BY MUSICAL SECTION
# ============================================================

print("=" * 80)
print("MUSIC1D - LYRIC CANDIDATE INSPECTOR V4")
print("=" * 80)

print()
print(f"Lyrics loaded : {len(lyrics)}")
print(f"Candidates    : {len(phrases)}")


# Approximate section boundaries based on the detected vocal
# activity we already established.

SECTION_WINDOWS = [
    ("CHORUS 1", 0.0, 20.0),
    ("VERSE 1", 20.0, 70.0),
    ("CHORUS 2", 70.0, 110.0),
    ("VERSE 2", 110.0, 158.0),
    ("CHORUS 3", 158.0, 198.0),
    ("VERSE 3", 198.0, 229.0),
    ("CHORUS 4", 229.0, 249.0),
    ("VERSE 4", 249.0, 280.0),
    ("CHORUS 5", 280.0, 305.0),
]


for section_name, section_start, section_end in SECTION_WINDOWS:

    print()
    print("=" * 80)
    print(
        f"{section_name} "
        f"[{section_start:.2f} -> {section_end:.2f}]"
    )
    print("=" * 80)

    section_phrases = []

    for index, phrase in enumerate(phrases, start=1):

        start = phrase["start"]
        end = phrase["end"]

        if end <= section_start:
            continue

        if start >= section_end:
            continue

        section_phrases.append(
            (index, phrase)
        )

    for index, phrase in section_phrases:

        print(
            f"{index:03d} "
            f"{phrase['start']:8.2f} -> "
            f"{phrase['end']:8.2f} "
            f"({phrase['duration']:5.2f}s)"
        )


# ============================================================
# SHOW LYRIC LINES
# ============================================================

print()
print("=" * 80)
print("THE 56 LYRIC LINES")
print("=" * 80)

for index, lyric in enumerate(lyrics, start=1):

    print(
        f"{index:02d}. {lyric}"
    )


# ============================================================
# BASIC STATISTICS
# ============================================================

durations = [
    phrase["duration"]
    for phrase in phrases
]

durations_sorted = sorted(durations)

print()
print("=" * 80)
print("PHRASE STATISTICS")
print("=" * 80)

print(
    f"Shortest : {min(durations):.2f}s"
)

print(
    f"Longest  : {max(durations):.2f}s"
)

print(
    f"Average  : "
    f"{sum(durations) / len(durations):.2f}s"
)

print(
    f"Total detected vocal time: "
    f"{sum(durations):.2f}s"
)

print()
print("=" * 80)
print("INSPECTION COMPLETE")
print("=" * 80)