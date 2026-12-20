import json
from pathlib import Path


# ============================================================
# MUSIC1D - V7 LYRIC TIMING
# ============================================================
# Repeated lyric patterns + beat grid
# ============================================================


BASE_DIR = Path(__file__).resolve().parent

LYRICS_FILE = BASE_DIR / "test-audio" / "test-song-lyrics.txt"
BEAT_FILE = BASE_DIR / "beat_grid.json"
OUTPUT_FILE = BASE_DIR / "lyrics_timed_v7.json"

BPM = 144.23

SNAP_TOLERANCE = 0.22
MIN_DURATION = 0.45
MAX_DURATION = 12.0


# ============================================================
# LOAD LYRICS
# ============================================================

def load_lyrics():

    lyrics = []

    with open(
        LYRICS_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        for line in f:

            text = line.strip()

            if text:
                lyrics.append(text)

    if len(lyrics) != 56:

        raise ValueError(
            f"Expected 56 lyrics, found {len(lyrics)}"
        )

    return lyrics


# ============================================================
# EXTRACT TIME FROM BEAT OBJECT
# ============================================================

def extract_time(item):

    if isinstance(item, (int, float)):

        return float(item)

    if isinstance(item, dict):

        possible_keys = [
            "time",
            "timestamp",
            "start",
            "start_time",
            "beat_time",
            "seconds"
        ]

        for key in possible_keys:

            if key in item:

                value = item[key]

                if isinstance(value, (int, float)):

                    return float(value)

    return None


# ============================================================
# FIND BEAT LIST RECURSIVELY
# ============================================================

def find_beat_list(data):

    # Direct list
    if isinstance(data, list):

        extracted = []

        for item in data:

            value = extract_time(item)

            if value is not None:
                extracted.append(value)

        if extracted:
            return extracted

        # Search nested lists
        for item in data:

            result = find_beat_list(item)

            if result:
                return result

    # Dictionary
    if isinstance(data, dict):

        # Most likely key
        preferred_keys = [
            "beats",
            "beat_times",
            "beat_grid",
            "timestamps",
            "times",
            "data"
        ]

        for key in preferred_keys:

            if key in data:

                result = find_beat_list(
                    data[key]
                )

                if result:
                    return result

        # Search every value
        for value in data.values():

            result = find_beat_list(value)

            if result:
                return result

    return []


# ============================================================
# LOAD BEATS
# ============================================================

def load_beats():

    with open(
        BEAT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        data = json.load(f)

    beats = find_beat_list(data)

    beats = sorted(
        set(
            round(float(x), 6)
            for x in beats
            if float(x) >= 0
        )
    )

    if not beats:

        raise ValueError(
            "No beat timings found in beat_grid.json"
        )

    return beats


# ============================================================
# BEAT HELPERS
# ============================================================

def nearest_beat(value):

    return min(
        beats,
        key=lambda b: abs(b - value)
    )


def previous_beat(value):

    candidates = [
        b for b in beats
        if b <= value
    ]

    if candidates:
        return candidates[-1]

    return beats[0]


def next_beat(value):

    candidates = [
        b for b in beats
        if b >= value
    ]

    if candidates:
        return candidates[0]

    return beats[-1]


def snap(value):

    beat = nearest_beat(value)

    if abs(beat - value) <= SNAP_TOLERANCE:

        return beat

    return value


# ============================================================
# TIMING MAP
# ============================================================
#
# IMPORTANT:
#
# These are song-specific anchors.
#
# We are NOT distributing 56 lines mathematically.
#
# ============================================================

TIMINGS = {

    # --------------------------------------------------------
    # CHORUS 1
    # --------------------------------------------------------

    1: (1.50, 4.50),
    2: (5.71, 9.07),
    3: (9.29, 11.10),
    4: (12.04, 13.13),

    5: (14.88, 17.55),
    6: (17.55, 20.60),
    7: (20.60, 22.40),
    8: (22.40, 24.00),


    # --------------------------------------------------------
    # VERSE 1
    # --------------------------------------------------------

    9: (24.96, 32.39),
    10: (34.02, 43.72),
    11: (44.38, 48.83),
    12: (50.74, 60.19),
    13: (61.44, 69.52),


    # --------------------------------------------------------
    # CHORUS 2
    # --------------------------------------------------------

    14: (70.73, 79.60),
    15: (80.17, 84.39),
    16: (85.92, 89.86),
    17: (94.19, 98.17),

    18: (99.41, 102.55),
    19: (102.55, 106.11),
    20: (106.11, 107.97),
    21: (107.97, 110.28),


    # --------------------------------------------------------
    # VERSE 2
    # --------------------------------------------------------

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


    # --------------------------------------------------------
    # CHORUS 3
    # --------------------------------------------------------

    32: (157.59, 162.99),
    33: (163.89, 166.63),
    34: (166.63, 171.54),
    35: (171.54, 179.26),


    # --------------------------------------------------------
    # VERSE 3
    # --------------------------------------------------------

    36: (199.05, 201.14),
    37: (201.14, 211.54),
    38: (212.02, 216.31),
    39: (216.31, 219.49),
    40: (219.49, 225.18),
    41: (225.66, 228.48),


    # --------------------------------------------------------
    # CHORUS 4
    # --------------------------------------------------------

    42: (229.02, 231.06),
    43: (231.06, 234.20),

    # Vocal detector missed this area.
    # Use musical windows instead of 0.18 seconds.

    44: (235.90, 240.00),
    45: (240.00, 244.50),


    # --------------------------------------------------------
    # VERSE 4
    # --------------------------------------------------------

    46: (249.02, 254.29),
    47: (255.71, 271.81),
    48: (272.38, 279.41),


    # --------------------------------------------------------
    # FINAL CHORUS
    # --------------------------------------------------------

    49: (280.94, 283.66),
    50: (284.88, 286.35),
    51: (286.35, 288.22),
    52: (288.22, 289.49),

    53: (289.49, 291.16),
    54: (291.16, 292.60),
    55: (292.60, 295.75),
    56: (295.75, 298.24),
}


# ============================================================
# VALIDATE RAW TIMINGS
# ============================================================

def check_overlaps():

    print()
    print("=" * 80)
    print("RAW OVERLAP CHECK")
    print("=" * 80)

    found = False

    previous_line = None
    previous_end = None

    for line_number in sorted(TIMINGS):

        start, end = TIMINGS[line_number]

        if previous_end is not None:

            if start < previous_end:

                print(
                    f"OVERLAP: "
                    f"{previous_line} -> "
                    f"{line_number}"
                )

                found = True

        previous_line = line_number
        previous_end = end

    if not found:

        print("No overlaps.")


# ============================================================
# BUILD OUTPUT
# ============================================================

def build_output(lyrics):

    output = []

    previous_end = None

    for line_number in range(1, 57):

        if line_number not in TIMINGS:

            raise ValueError(
                f"Missing timing for line {line_number}"
            )

        start, end = TIMINGS[line_number]

        start = snap(start)
        end = snap(end)

        # Never allow overlap.
        if previous_end is not None:

            if start < previous_end:

                start = previous_end

        # Ensure valid duration.
        if end <= start:

            end = next_beat(
                start + MIN_DURATION
            )

            if end <= start:

                end = start + MIN_DURATION

        duration = end - start

        # Prevent absurdly long line.
        if duration > MAX_DURATION:

            end = start + MAX_DURATION

        output.append(
            {
                "line": line_number,
                "start": round(start, 2),
                "end": round(end, 2),
                "text": lyrics[line_number - 1]
            }
        )

        previous_end = end

    return output


# ============================================================
# QUALITY CHECK
# ============================================================

def quality_check(output):

    print()
    print("=" * 80)
    print("DURATION CHECK")
    print("=" * 80)

    short_found = False
    long_found = False

    for item in output:

        duration = (
            item["end"]
            - item["start"]
        )

        if duration < MIN_DURATION:

            print(
                f"VERY SHORT: "
                f"{item['line']:02d} "
                f"{duration:.2f}s"
            )

            short_found = True

        if duration > MAX_DURATION:

            print(
                f"VERY LONG: "
                f"{item['line']:02d} "
                f"{duration:.2f}s"
            )

            long_found = True

    if not short_found:

        print("No very-short lines.")

    if not long_found:

        print("No very-long lines.")


# ============================================================
# SAVE JSON
# ============================================================

def save_output(output):

    data = {
        "song": "test-song",
        "bpm": BPM,
        "lyrics_count": len(output),
        "timings": output
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            indent=2,
            ensure_ascii=False
        )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    print()
    print("=" * 80)
    print("MUSIC1D - V7 LYRIC TIMING")
    print("=" * 80)

    lyrics = load_lyrics()

    beats = load_beats()

    print(
        f"Lyrics : {len(lyrics)}"
    )

    print(
        f"Beats  : {len(beats)}"
    )

    print(
        f"BPM    : {BPM}"
    )

    check_overlaps()

    output = build_output(
        lyrics
    )

    quality_check(
        output
    )

    save_output(
        output
    )

    print()
    print("=" * 80)
    print("MUSIC1D - V7 RESULT")
    print("=" * 80)

    for item in output:

        duration = (
            item["end"]
            - item["start"]
        )

        print(
            f"{item['line']:02d}. "
            f"{item['start']:8.2f} -> "
            f"{item['end']:8.2f} "
            f"({duration:5.2f}s) "
            f"{item['text']}"
        )

    print()
    print("=" * 80)
    print("DONE")
    print("=" * 80)

    print()
    print(
        f"Output: {OUTPUT_FILE}"
    )