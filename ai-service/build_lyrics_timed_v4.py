import json
from pathlib import Path


# ============================================================
# MUSIC1D - LYRIC TIMING BUILDER V4
# ============================================================

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
PHRASE_FILE = Path("vocal_phrases_v4_final.json")
BEAT_FILE = Path("beat_grid.json")
OUTPUT_FILE = Path("lyrics_timed_v4.json")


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
# LOAD VOCAL PHRASES
# ============================================================

with open(PHRASE_FILE, "r", encoding="utf-8") as f:
    phrase_data = json.load(f)

phrases = phrase_data["phrases"]


# ============================================================
# LOAD BEAT GRID
# ============================================================

with open(BEAT_FILE, "r", encoding="utf-8") as f:
    beat_data = json.load(f)

raw_beats = beat_data["beats"]


def normalize_beat(item):
    if isinstance(item, (int, float)):
        return float(item)

    if isinstance(item, dict):
        for key in (
            "time",
            "timestamp",
            "start",
            "start_time",
        ):
            if key in item:
                return float(item[key])

    raise ValueError(f"Unsupported beat format: {item}")


beats = [
    normalize_beat(item)
    for item in raw_beats
]


# ============================================================
# LYRIC SECTIONS
# ============================================================

SECTIONS = [
    {
        "name": "CHORUS 1",
        "lyrics": list(range(1, 9)),
        "start": 0.0,
        "end": 20.0,
    },
    {
        "name": "VERSE 1",
        "lyrics": list(range(9, 14)),
        "start": 20.0,
        "end": 70.0,
    },
    {
        "name": "CHORUS 2",
        "lyrics": list(range(14, 22)),
        "start": 70.0,
        "end": 110.0,
    },
    {
        "name": "VERSE 2",
        "lyrics": list(range(22, 32)),
        "start": 110.0,
        "end": 158.0,
    },
    {
        "name": "CHORUS 3",
        "lyrics": list(range(32, 36)),
        "start": 158.0,
        "end": 198.0,
    },
    {
        "name": "VERSE 3",
        "lyrics": list(range(36, 42)),
        "start": 198.0,
        "end": 229.0,
    },
    {
        "name": "CHORUS 4",
        "lyrics": list(range(42, 46)),
        "start": 229.0,
        "end": 249.0,
    },
    {
        "name": "VERSE 4",
        "lyrics": list(range(46, 49)),
        "start": 249.0,
        "end": 280.0,
    },
    {
        "name": "CHORUS 5",
        "lyrics": list(range(49, 57)),
        "start": 280.0,
        "end": 305.0,
    },
]


# ============================================================
# HELPERS
# ============================================================

def lyric_weight(text):
    """
    Estimate how much musical time a lyric line needs.

    Word count is the main factor.
    Character count provides a small additional correction.
    """

    words = text.split()

    word_score = len(words)

    char_score = len(text) / 12.0

    return max(
        1.0,
        word_score * 1.0 + char_score * 0.15
    )


def nearest_beat(time_value):
    if not beats:
        return time_value

    return min(
        beats,
        key=lambda beat: abs(beat - time_value)
    )


def snap_start(time_value):
    """
    Snap starts gently to the nearest beat.
    Only accept a nearby beat.
    """

    beat = nearest_beat(time_value)

    if abs(beat - time_value) <= 0.22:
        return beat

    return time_value


def snap_end(time_value):
    """
    Snap ends gently to the nearest beat.
    """

    beat = nearest_beat(time_value)

    if abs(beat - time_value) <= 0.22:
        return beat

    return time_value


def get_section_phrases(section):
    result = []

    for index, phrase in enumerate(phrases):
        start = float(phrase["start"])
        end = float(phrase["end"])

        if end <= section["start"]:
            continue

        if start >= section["end"]:
            continue

        result.append(
            {
                "index": index,
                "start": start,
                "end": end,
                "duration": end - start,
            }
        )

    return result


# ============================================================
# GROUP PHRASES INTO LYRIC LINES
# ============================================================

def align_section(section):
    lyric_numbers = section["lyrics"]

    section_phrases = get_section_phrases(section)

    if not section_phrases:
        raise RuntimeError(
            f"No vocal phrases found for {section['name']}"
        )

    # --------------------------------------------------------
    # Remove phrases that clearly belong before the section
    # --------------------------------------------------------

    cleaned = []

    for phrase in section_phrases:
        midpoint = (
            phrase["start"] +
            phrase["end"]
        ) / 2.0

        if (
            midpoint >= section["start"] -
            0.5
            and
            midpoint <= section["end"] +
            0.5
        ):
            cleaned.append(phrase)

    section_phrases = cleaned

    # --------------------------------------------------------
    # Calculate lyric weights
    # --------------------------------------------------------

    weights = []

    for lyric_number in lyric_numbers:
        text = lyrics[lyric_number - 1]

        weights.append(
            lyric_weight(text)
        )

    total_weight = sum(weights)

    # --------------------------------------------------------
    # Total available vocal span
    # --------------------------------------------------------

    vocal_start = section_phrases[0]["start"]
    vocal_end = section_phrases[-1]["end"]

    total_duration = vocal_end - vocal_start

    # --------------------------------------------------------
    # Build target durations
    # --------------------------------------------------------

    target_durations = [
        total_duration *
        (weight / total_weight)
        for weight in weights
    ]

    # --------------------------------------------------------
    # Build cumulative boundaries
    # --------------------------------------------------------

    boundaries = [vocal_start]

    current = vocal_start

    for duration in target_durations[:-1]:
        current += duration
        boundaries.append(current)

    boundaries.append(vocal_end)

    # --------------------------------------------------------
    # Move boundaries toward actual vocal gaps
    # --------------------------------------------------------

    actual_gap_times = []

    for i in range(len(section_phrases) - 1):

        gap_start = section_phrases[i]["end"]
        gap_end = section_phrases[i + 1]["start"]

        gap = gap_end - gap_start

        if gap >= 0.25:
            actual_gap_times.append(
                (
                    (gap_start + gap_end) / 2.0,
                    gap
                )
            )

    # For each internal lyric boundary,
    # find the nearest useful vocal gap.
    for i in range(1, len(boundaries) - 1):

        boundary = boundaries[i]

        if not actual_gap_times:
            continue

        best_gap = min(
            actual_gap_times,
            key=lambda item: abs(item[0] - boundary)
        )

        gap_time = best_gap[0]
        gap_size = best_gap[1]

        # Only move when the gap is reasonably close.
        if abs(gap_time - boundary) <= 3.0:
            boundaries[i] = gap_time

    # --------------------------------------------------------
    # Ensure boundaries stay ordered
    # --------------------------------------------------------

    for i in range(1, len(boundaries)):
        if boundaries[i] <= boundaries[i - 1]:
            boundaries[i] = (
                boundaries[i - 1] +
                0.10
            )

    # --------------------------------------------------------
    # Convert boundaries to lyric objects
    # --------------------------------------------------------

    aligned = []

    for i, lyric_number in enumerate(lyric_numbers):

        start = boundaries[i]
        end = boundaries[i + 1]

        lyric_text = lyrics[lyric_number - 1]

        aligned.append(
            {
                "line": lyric_number,
                "text": lyric_text,
                "start": start,
                "end": end,
                "duration": end - start,
                "section": section["name"],
            }
        )

    return aligned


# ============================================================
# BUILD ALL SECTIONS
# ============================================================

all_lines = []

for section in SECTIONS:

    print()
    print("=" * 80)
    print(section["name"])
    print("=" * 80)

    aligned = align_section(section)

    for item in aligned:
        print(
            f"{item['line']:02d} "
            f"{item['start']:8.2f} -> "
            f"{item['end']:8.2f} "
            f"({item['duration']:5.2f}s) "
            f"{item['text']}"
        )

    all_lines.extend(aligned)


# ============================================================
# BEAT SNAP
# ============================================================

print()
print("=" * 80)
print("APPLYING BEAT SNAP")
print("=" * 80)

for item in all_lines:

    original_start = item["start"]
    original_end = item["end"]

    snapped_start = snap_start(
        original_start
    )

    snapped_end = snap_end(
        original_end
    )

    # Do not allow snapping to collapse the line.
    if snapped_end - snapped_start >= 0.35:
        item["start"] = snapped_start
        item["end"] = snapped_end

    item["duration"] = (
        item["end"] -
        item["start"]
    )


# ============================================================
# FINAL CLEANUP
# ============================================================

for i in range(len(all_lines)):

    item = all_lines[i]

    # --------------------------------------------------------
    # First line cannot start below zero
    # --------------------------------------------------------

    item["start"] = max(
        0.0,
        item["start"]
    )

    # --------------------------------------------------------
    # Make sure end > start
    # --------------------------------------------------------

    if item["end"] <= item["start"]:
        item["end"] = (
            item["start"] +
            0.50
        )

    # --------------------------------------------------------
    # Do not overlap next lyric
    # --------------------------------------------------------

    if i < len(all_lines) - 1:

        next_item = all_lines[i + 1]

        if item["end"] > next_item["start"]:

            midpoint = (
                item["end"] +
                next_item["start"]
            ) / 2.0

            item["end"] = midpoint
            next_item["start"] = midpoint

    item["duration"] = (
        item["end"] -
        item["start"]
    )


# ============================================================
# BUILD OUTPUT
# ============================================================

output = {
    "song": "test-song",
    "lyrics_count": len(all_lines),
    "source_phrase_count": len(phrases),
    "bpm": beat_data.get("bpm"),
    "lines": all_lines,
}


# ============================================================
# SAVE
# ============================================================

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
# FINAL REPORT
# ============================================================

print()
print("=" * 80)
print("MUSIC1D - V4 LYRIC TIMING COMPLETE")
print("=" * 80)

print(
    f"Lyrics       : {len(all_lines)}"
)

print(
    f"Candidates   : {len(phrases)}"
)

print(
    f"Output       : {OUTPUT_FILE}"
)

print()

for item in all_lines:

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