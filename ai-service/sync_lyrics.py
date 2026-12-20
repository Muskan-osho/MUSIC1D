import json
from pathlib import Path


# ============================================================
# MUSIC1D - LYRIC SYNCHRONIZATION
# ============================================================

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
OUTPUT_FILE = Path("lyrics_timed.json")


# ============================================================
# WHISPER VOCAL TIMING ANCHORS
#
# IMPORTANT:
# We completely IGNORE Whisper's transcription.
# We only use its start/end timestamps.
# ============================================================

VOCAL_SEGMENTS = [
    (0.00, 9.14),
    (9.14, 12.80),
    (26.60, 31.10),
    (128.78, 143.44),
    (201.80, 203.20),
    (203.44, 214.14),
    (215.44, 221.44),
    (222.44, 233.70),
    (263.90, 269.78),
    (271.30, 280.08),
    (280.70, 284.06),
]


# ============================================================
# LYRIC DISTRIBUTION
#
# Total MUST equal 56.
#
# These are first-pass groups based on the structure
# of your correct lyrics.
# ============================================================

SECTION_LINE_COUNTS = [
    8,   # 01-08
    5,   # 09-13
    9,   # 14-22
    3,   # 23-25
    6,   # 26-31
    5,   # 32-36
    5,   # 37-41
    4,   # 42-45
    3,   # 46-48
    5,   # 49-53
    3,   # 54-56
]


# ============================================================
# CHECK TOTAL
# ============================================================

TOTAL_LYRICS = sum(SECTION_LINE_COUNTS)

if TOTAL_LYRICS != 56:

    print()
    print("=" * 60)
    print("ERROR")
    print("=" * 60)

    print(
        f"Section mapping contains {TOTAL_LYRICS} lines."
    )

    print(
        "It must contain exactly 56 lines."
    )

    raise SystemExit


if len(VOCAL_SEGMENTS) != len(SECTION_LINE_COUNTS):

    print()
    print("ERROR:")
    print(
        "Number of vocal segments and lyric sections "
        "must be the same."
    )

    raise SystemExit


# ============================================================
# LOAD CORRECT LYRICS
# ============================================================

print()
print("=" * 60)
print("MUSIC1D - LYRIC SYNCHRONIZER")
print("=" * 60)

lyrics = []


with open(
    LYRICS_FILE,
    "r",
    encoding="utf-8"
) as file:

    for line in file:

        line = line.strip()

        if not line:
            continue

        # Remove numbering such as:
        #
        # 01. Dum Dara...
        # 02. Dara Dum...
        #
        if "." in line[:4]:

            number, text = line.split(
                ".",
                1
            )

            if number.strip().isdigit():

                line = text.strip()

        if line:

            lyrics.append(line)


print()
print(
    f"Correct lyric lines: {len(lyrics)}"
)


# ============================================================
# VERIFY LYRICS
# ============================================================

if len(lyrics) != 56:

    print()
    print("ERROR:")
    print(
        f"Expected 56 lyrics, "
        f"but found {len(lyrics)}."
    )

    raise SystemExit


# ============================================================
# CREATE TIMED LYRICS
# ============================================================

timed_lyrics = []

lyric_index = 0


for section_number in range(
    len(VOCAL_SEGMENTS)
):

    section_start, section_end = (
        VOCAL_SEGMENTS[section_number]
    )

    line_count = (
        SECTION_LINE_COUNTS[section_number]
    )

    section_duration = (
        section_end - section_start
    )

    # Divide the detected vocal region
    # between its lyric lines.
    line_duration = (
        section_duration / line_count
    )


    for line_number in range(
        line_count
    ):

        start = (
            section_start
            +
            line_number * line_duration
        )

        end = (
            section_start
            +
            (line_number + 1)
            * line_duration
        )


        timed_lyrics.append({

            "line": lyric_index + 1,

            "text": lyrics[lyric_index],

            "start": round(
                start,
                2
            ),

            "end": round(
                end,
                2
            ),

            "duration": round(
                end - start,
                2
            ),

            "section": section_number + 1

        })


        lyric_index += 1


# ============================================================
# FINAL VALIDATION
# ============================================================

if len(timed_lyrics) != 56:

    print()
    print("ERROR:")
    print(
        f"Generated {len(timed_lyrics)} "
        f"timed lyrics instead of 56."
    )

    raise SystemExit


# ============================================================
# SAVE JSON
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        timed_lyrics,
        file,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# DISPLAY RESULT
# ============================================================

print()
print("=" * 60)
print("TIMED LYRICS")
print("=" * 60)

print()


for item in timed_lyrics:

    print(
        f"{item['line']:02d}. "
        f"{item['start']:7.2f}s -> "
        f"{item['end']:7.2f}s  "
        f"{item['text']}"
    )


# ============================================================
# FINISHED
# ============================================================

print()
print("=" * 60)
print("DONE")
print("=" * 60)

print()

print(
    f"Saved to: {OUTPUT_FILE}"
)

print(
    f"Total synchronized lines: "
    f"{len(timed_lyrics)}"
)

print()