import json
from pathlib import Path


# ============================================================
# MUSIC1D - LYRIC TIMING V3.2
# Vocal-region + beat-grid + repeated-chorus timing
# ============================================================

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
BEAT_FILE = Path("beat_grid.json")
VOCAL_FILE = Path("vocal_regions.json")
OUTPUT_FILE = Path("lyrics_timed_v3.json")

SONG_DURATION = 308.58


# ============================================================
# SETTINGS
# ============================================================

MIN_LINE_DURATION = 0.55
MAX_LINE_DURATION = 9.0

BEAT_TOLERANCE = 0.28

# Small padding around detected vocal activity
START_PADDING = 0.04
END_PADDING = 0.08

# Gap threshold.
# Larger gaps are treated as separate musical phrases.
PHRASE_GAP = 2.5


# ============================================================
# SONG STRUCTURE
# ============================================================
#
# The song contains several repeated chorus patterns.
#
# Chorus:
# 01-08
# 14-21
# 32-35
# 42-45
# 49-56
#
# Verses:
# 09-13
# 22-31
# 36-41
# 46-48
#
# These are timing regions, not mathematical equal splits.
# ============================================================

SECTIONS = [
    {
        "name": "chorus_1",
        "lines": (1, 8),
        "start": 0.30,
        "end": 35.60,
    },
    {
        "name": "verse_1",
        "lines": (9, 13),
        "start": 37.50,
        "end": 64.50,
    },
    {
        "name": "chorus_2",
        "lines": (14, 21),
        "start": 73.15,
        "end": 109.65,
    },
    {
        "name": "verse_2",
        "lines": (22, 31),
        "start": 111.30,
        "end": 155.98,
    },
    {
        "name": "chorus_3",
        "lines": (32, 35),
        "start": 158.60,
        "end": 179.60,
    },
    {
        "name": "verse_3",
        "lines": (36, 41),
        "start": 199.00,
        "end": 227.05,
    },
    {
        "name": "chorus_4",
        "lines": (42, 45),
        "start": 229.00,
        "end": 234.50,
    },
    {
        "name": "verse_4",
        "lines": (46, 48),
        "start": 249.00,
        "end": 277.00,
    },
    {
        "name": "chorus_5",
        "lines": (49, 56),
        "start": 280.65,
        "end": 298.25,
    },
]


# ============================================================
# KNOWN VOCAL PHRASE GROUPS
# ============================================================
#
# These groups are based on the detected vocal activity.
#
# A long vocal region can contain multiple lyric lines.
# Therefore we do NOT simply make one lyric line per region.
# ============================================================

PHRASE_GROUPS = [
    # Chorus 1
    {
        "section": "chorus_1",
        "lines": (1, 4),
        "start": 0.70,
        "end": 13.45,
    },
    {
        "section": "chorus_1",
        "lines": (5, 8),
        "start": 24.90,
        "end": 35.65,
    },

    # Verse 1
    {
        "section": "verse_1",
        "lines": (9, 13),
        "start": 37.50,
        "end": 64.50,
    },

    # Chorus 2
    {
        "section": "chorus_2",
        "lines": (14, 17),
        "start": 73.15,
        "end": 90.20,
    },
    {
        "section": "chorus_2",
        "lines": (18, 21),
        "start": 90.20,
        "end": 109.65,
    },

    # Verse 2
    {
        "section": "verse_2",
        "lines": (22, 26),
        "start": 111.30,
        "end": 150.45,
    },
    {
        "section": "verse_2",
        "lines": (27, 31),
        "start": 150.45,
        "end": 156.00,
    },

    # Chorus 3
    {
        "section": "chorus_3",
        "lines": (32, 35),
        "start": 158.60,
        "end": 179.60,
    },

    # Verse 3
    {
        "section": "verse_3",
        "lines": (36, 41),
        "start": 199.00,
        "end": 227.05,
    },

    # Chorus 4
    {
        "section": "chorus_4",
        "lines": (42, 45),
        "start": 229.00,
        "end": 234.50,
    },

    # Verse 4
    {
        "section": "verse_4",
        "lines": (46, 48),
        "start": 249.00,
        "end": 277.00,
    },

    # Final chorus
    {
        "section": "chorus_5",
        "lines": (49, 52),
        "start": 280.65,
        "end": 289.60,
    },
    {
        "section": "chorus_5",
        "lines": (53, 56),
        "start": 289.60,
        "end": 298.25,
    },
]


# ============================================================
# HELPERS
# ============================================================

def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_lyrics():
    with open(LYRICS_FILE, "r", encoding="utf-8") as f:
        lyrics = [
            line.strip()
            for line in f
            if line.strip()
        ]

    if len(lyrics) != 56:
        raise ValueError(
            f"Expected exactly 56 lyric lines, found {len(lyrics)}"
        )

    return lyrics


def normalize_beats(data):
    """
    Convert different possible beat_grid formats into:

        [float, float, float, ...]
    """

    if isinstance(data, dict):

        if "beats" in data:
            data = data["beats"]

        elif "beat_times" in data:
            data = data["beat_times"]

        elif "timestamps" in data:
            data = data["timestamps"]

    beats = []

    for item in data:

        if isinstance(item, (int, float)):
            beats.append(float(item))
            continue

        if isinstance(item, dict):

            for key in (
                "time",
                "timestamp",
                "start",
                "start_time",
            ):
                if key in item:
                    beats.append(float(item[key]))
                    break

    beats = sorted(set(beats))

    if not beats:
        raise ValueError("No usable beat times found.")

    return beats


def normalize_vocal_regions(data):
    """
    Convert possible formats into:

        [(start, end), ...]
    """

    if isinstance(data, dict):

        if "regions" in data:
            data = data["regions"]

        elif "vocal_regions" in data:
            data = data["vocal_regions"]

    regions = []

    for item in data:

        start = None
        end = None

        if isinstance(item, (list, tuple)) and len(item) >= 2:
            start = float(item[0])
            end = float(item[1])

        elif isinstance(item, dict):

            if "start" in item and "end" in item:
                start = float(item["start"])
                end = float(item["end"])

            elif (
                "start_time" in item
                and "end_time" in item
            ):
                start = float(item["start_time"])
                end = float(item["end_time"])

        if start is not None and end is not None:
            if end > start:
                regions.append((start, end))

    regions.sort()

    if not regions:
        raise ValueError("No usable vocal regions found.")

    return regions


def nearest_beat(time_value, beats):
    """
    Snap a timestamp to the nearest beat.
    """

    if not beats:
        return time_value

    best = min(
        beats,
        key=lambda beat: abs(beat - time_value)
    )

    if abs(best - time_value) <= BEAT_TOLERANCE:
        return best

    return time_value


def next_beat(time_value, beats):
    for beat in beats:
        if beat >= time_value:
            return beat

    return beats[-1]


def previous_beat(time_value, beats):
    previous = beats[0]

    for beat in beats:
        if beat > time_value:
            break
        previous = beat

    return previous


def snap_start(time_value, beats):
    """
    Start slightly before the nearest beat when appropriate.
    """

    return previous_beat(
        nearest_beat(time_value, beats),
        beats
    )


def snap_end(time_value, beats):
    """
    End on the nearest or next beat.
    """

    nearest = nearest_beat(time_value, beats)

    if nearest < time_value:
        return next_beat(time_value, beats)

    return nearest


def word_count(text):
    return max(1, len(text.split()))


def character_count(text):
    return max(1, len(text))


def lyric_weight(text):
    """
    Estimate how much musical time a lyric line needs.

    Character count is more useful here than only word count
    because many Hindi transliterations contain long words.
    """

    chars = character_count(text)
    words = word_count(text)

    return (
        chars * 0.70
        + words * 1.80
    )


def overlap(a_start, a_end, b_start, b_end):
    return max(
        0.0,
        min(a_end, b_end)
        - max(a_start, b_start)
    )


def vocal_regions_inside(
    regions,
    start,
    end
):
    result = []

    for region_start, region_end in regions:

        if region_end < start:
            continue

        if region_start > end:
            break

        overlap_amount = overlap(
            start,
            end,
            region_start,
            region_end
        )

        if overlap_amount > 0:
            result.append(
                (
                    max(start, region_start),
                    min(end, region_end)
                )
            )

    return result


def merge_close_regions(
    regions,
    max_gap=PHRASE_GAP
):
    """
    Merge nearby vocal regions when they belong to
    the same musical phrase.
    """

    if not regions:
        return []

    merged = [
        [regions[0][0], regions[0][1]]
    ]

    for start, end in regions[1:]:

        previous_end = merged[-1][1]

        if start - previous_end <= max_gap:
            merged[-1][1] = end

        else:
            merged.append([start, end])

    return [
        (start, end)
        for start, end in merged
    ]


def split_interval_by_weights(
    start,
    end,
    texts
):
    """
    Split an interval according to lyric complexity.
    """

    if len(texts) == 1:
        return [(start, end)]

    weights = [
        lyric_weight(text)
        for text in texts
    ]

    total = sum(weights)

    if total <= 0:
        total = float(len(texts))
        weights = [1.0] * len(texts)

    durations = [
        (end - start) * (w / total)
        for w in weights
    ]

    result = []

    cursor = start

    for duration in durations:

        next_cursor = cursor + duration

        result.append(
            (
                cursor,
                next_cursor
            )
        )

        cursor = next_cursor

    return result


def build_vocal_boundaries(
    start,
    end,
    regions
):
    """
    Find useful vocal boundaries inside a phrase.

    Instead of forcing each lyric line to begin at a
    vocal-region start, this function identifies actual
    regions and uses their starts/ends as musical anchors.
    """

    local = vocal_regions_inside(
        regions,
        start,
        end
    )

    if not local:
        return [start, end]

    boundaries = [start]

    for region_start, region_end in local:

        region_start = max(start, region_start)
        region_end = min(end, region_end)

        boundaries.append(region_start)
        boundaries.append(region_end)

    boundaries.append(end)

    boundaries = sorted(set(boundaries))

    cleaned = []

    for value in boundaries:

        if not cleaned:
            cleaned.append(value)
            continue

        if value - cleaned[-1] >= 0.20:
            cleaned.append(value)

    return cleaned


def allocate_lines_to_phrase(
    line_numbers,
    lyrics,
    phrase_start,
    phrase_end,
    vocal_regions,
    beats,
):
    """
    Allocate lyric lines inside one musical phrase.

    Strategy:

    1. Find vocal activity.
    2. Use actual vocal activity as anchors.
    3. If there are fewer vocal regions than lyric lines,
       split long vocal regions.
    4. Weight longer lyric lines slightly more.
    5. Snap starts/ends to beats.
    """

    texts = [
        lyrics[number - 1]
        for number in line_numbers
    ]

    local_regions = vocal_regions_inside(
        vocal_regions,
        phrase_start,
        phrase_end
    )

    # --------------------------------------------------------
    # CASE 1
    # No detected vocal regions.
    # --------------------------------------------------------

    if not local_regions:

        raw_ranges = split_interval_by_weights(
            phrase_start,
            phrase_end,
            texts
        )

        return [
            {
                "line": number,
                "text": lyrics[number - 1],
                "raw_start": start,
                "raw_end": end,
            }
            for number, (start, end)
            in zip(line_numbers, raw_ranges)
        ]

    # --------------------------------------------------------
    # Merge only very close regions.
    # --------------------------------------------------------

    merged_regions = merge_close_regions(
        local_regions,
        max_gap=1.15
    )

    # --------------------------------------------------------
    # We need enough chunks for all lyric lines.
    #
    # Long regions are split into multiple pieces.
    # --------------------------------------------------------

    chunks = []

    for start, end in merged_regions:

        duration = end - start

        if duration <= 0:
            continue

        chunks.append(
            {
                "start": start,
                "end": end,
                "duration": duration,
            }
        )

    # --------------------------------------------------------
    # If there are fewer chunks than lines, split the
    # longest chunks.
    # --------------------------------------------------------

    while len(chunks) < len(line_numbers):

        if not chunks:
            break

        longest_index = max(
            range(len(chunks)),
            key=lambda i: chunks[i]["duration"]
        )

        chunk = chunks[longest_index]

        start = chunk["start"]
        end = chunk["end"]
        duration = end - start

        if duration < MIN_LINE_DURATION * 2:
            break

        midpoint = start + duration * 0.50

        left = {
            "start": start,
            "end": midpoint,
            "duration": midpoint - start,
        }

        right = {
            "start": midpoint,
            "end": end,
            "duration": end - midpoint,
        }

        chunks.pop(longest_index)

        chunks.insert(
            longest_index,
            right
        )

        chunks.insert(
            longest_index,
            left
        )

    # --------------------------------------------------------
    # If there are more chunks than lines, merge the closest
    # ones until counts match.
    # --------------------------------------------------------

    while len(chunks) > len(line_numbers):

        best_index = None
        best_gap = float("inf")

        for i in range(len(chunks) - 1):

            gap = (
                chunks[i + 1]["start"]
                - chunks[i]["end"]
            )

            if gap < best_gap:
                best_gap = gap
                best_index = i

        if best_index is None:
            break

        first = chunks[best_index]
        second = chunks[best_index + 1]

        merged = {
            "start": first["start"],
            "end": second["end"],
            "duration": (
                second["end"]
                - first["start"]
            ),
        }

        chunks[
            best_index:
            best_index + 2
        ] = [merged]

    # --------------------------------------------------------
    # If chunk count still differs, fall back to weighted
    # allocation across the phrase.
    # --------------------------------------------------------

    if len(chunks) != len(line_numbers):

        raw_ranges = split_interval_by_weights(
            phrase_start,
            phrase_end,
            texts
        )

        return [
            {
                "line": number,
                "text": lyrics[number - 1],
                "raw_start": start,
                "raw_end": end,
            }
            for number, (start, end)
            in zip(line_numbers, raw_ranges)
        ]

    # --------------------------------------------------------
    # Adjust chunk lengths according to lyric length.
    #
    # We keep the overall phrase boundaries fixed.
    # --------------------------------------------------------

    total_duration = (
        phrase_end - phrase_start
    )

    weights = [
        lyric_weight(text)
        for text in texts
    ]

    total_weight = sum(weights)

    if total_weight <= 0:
        total_weight = len(weights)

    target_durations = [
        total_duration * (
            weight / total_weight
        )
        for weight in weights
    ]

    # Blend detected chunks with weighted targets.
    #
    # 0.65 = actual vocal structure
    # 0.35 = lyric length
    #

    actual_durations = [
        chunk["duration"]
        for chunk in chunks
    ]

    actual_total = sum(actual_durations)

    if actual_total <= 0:
        actual_total = total_duration

    final_durations = []

    for actual, target in zip(
        actual_durations,
        target_durations
    ):

        actual_normalized = (
            actual / actual_total
        ) * total_duration

        duration = (
            actual_normalized * 0.65
            + target * 0.35
        )

        final_durations.append(duration)

    # --------------------------------------------------------
    # Rebuild using phrase start/end.
    # --------------------------------------------------------

    ranges = []

    cursor = phrase_start

    for duration in final_durations:

        next_cursor = cursor + duration

        ranges.append(
            (
                cursor,
                next_cursor
            )
        )

        cursor = next_cursor

    # Force exact end.
    if ranges:
        ranges[-1] = (
            ranges[-1][0],
            phrase_end
        )

    result = []

    for number, (start, end) in zip(
        line_numbers,
        ranges
    ):

        result.append(
            {
                "line": number,
                "text": lyrics[number - 1],
                "raw_start": start,
                "raw_end": end,
            }
        )

    return result


# ============================================================
# IMPROVE TIMING USING VOCAL ACTIVITY
# ============================================================

def move_toward_vocal_start(
    start,
    end,
    regions
):
    """
    Move a lyric start toward the nearest actual vocal
    beginning inside the line.
    """

    candidates = []

    for region_start, region_end in regions:

        if region_end < start:
            continue

        if region_start > end:
            break

        candidates.append(region_start)

    if not candidates:
        return start

    nearest = min(
        candidates,
        key=lambda value: abs(value - start)
    )

    # Only move if reasonably close.
    if abs(nearest - start) <= 2.0:
        return nearest

    return start


def move_toward_vocal_end(
    start,
    end,
    regions
):
    """
    Move line ending toward actual vocal ending.
    """

    candidates = []

    for region_start, region_end in regions:

        if region_end < start:
            continue

        if region_start > end:
            break

        candidates.append(region_end)

    if not candidates:
        return end

    nearest = min(
        candidates,
        key=lambda value: abs(value - end)
    )

    if abs(nearest - end) <= 2.0:
        return nearest

    return end


# ============================================================
# SPECIAL CHORUS ALIGNMENT
# ============================================================

def apply_chorus_pattern(
    timings,
    lyrics,
    beats,
    section_name
):
    """
    Chorus lines repeat throughout the song.

    Instead of changing the rhythm dramatically between
    repetitions, keep their relative rhythm consistent.

    This is especially important for:

        Dum Dara Dum Dara Mast Mast
        Dara Dum Dara Dum Dara Mast Mast
        Dara Dum Dara Dum Dum
        Oh Hum Dum Bin Tere Kyaa Jeenaa
    """

    chorus_groups = {
        "chorus_1": (1, 8),
        "chorus_2": (14, 21),
        "chorus_3": (32, 35),
        "chorus_4": (42, 45),
        "chorus_5": (49, 56),
    }

    if section_name not in chorus_groups:
        return timings

    first_line, last_line = chorus_groups[
        section_name
    ]

    section_items = [
        item
        for item in timings
        if first_line <= item["line"] <= last_line
    ]

    if not section_items:
        return timings

    # --------------------------------------------------------
    # Repeated 4-line chorus pattern
    # --------------------------------------------------------

    if len(section_items) >= 4:

        # Keep the relative duration ratio of the
        # first four chorus lines.
        base = section_items[:4]

        base_durations = [
            item["end"] - item["start"]
            for item in base
        ]

        total = sum(base_durations)

        if total > 0:

            ratios = [
                duration / total
                for duration in base_durations
            ]

            # For 8-line choruses, repeat the pattern.
            if len(section_items) >= 8:

                second = section_items[4:8]

                second_start = second[0]["start"]
                second_end = second[-1]["end"]

                second_total = (
                    second_end - second_start
                )

                cursor = second_start

                for index, item in enumerate(second):

                    duration = (
                        second_total
                        * ratios[index]
                    )

                    item["start"] = cursor
                    item["end"] = (
                        cursor + duration
                    )

                    cursor += duration

    return timings


# ============================================================
# FINAL CLEANUP
# ============================================================

def clean_timings(
    timings,
    beats,
    vocal_regions
):
    """
    Final timing cleanup.

    Ensures:

    - no negative times
    - no backwards times
    - minimum duration
    - maximum duration
    - beat snapping
    - chronological ordering
    """

    cleaned = []

    for item in timings:

        start = float(item["start"])
        end = float(item["end"])

        start = max(
            0.0,
            min(start, SONG_DURATION)
        )

        end = max(
            0.0,
            min(end, SONG_DURATION)
        )

        # Ensure order.
        if end <= start:
            end = start + MIN_LINE_DURATION

        # ----------------------------------------------------
        # Vocal adjustment
        # ----------------------------------------------------

        adjusted_start = move_toward_vocal_start(
            start,
            end,
            vocal_regions
        )

        adjusted_end = move_toward_vocal_end(
            adjusted_start,
            end,
            vocal_regions
        )

        if adjusted_end > adjusted_start:
            start = adjusted_start
            end = adjusted_end

        # ----------------------------------------------------
        # Beat snapping
        # ----------------------------------------------------

        start = snap_start(
            start,
            beats
        )

        end = snap_end(
            end,
            beats
        )

        # ----------------------------------------------------
        # Duration limits
        # ----------------------------------------------------

        duration = end - start

        if duration < MIN_LINE_DURATION:

            possible_end = next_beat(
                start + MIN_LINE_DURATION,
                beats
            )

            if possible_end > start:
                end = possible_end

        duration = end - start

        if duration > MAX_LINE_DURATION:
            end = start + MAX_LINE_DURATION
            end = snap_end(
                end,
                beats
            )

        cleaned.append(
            {
                **item,
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(
                    end - start,
                    3
                ),
            }
        )

    # --------------------------------------------------------
    # Ensure lines never overlap.
    # --------------------------------------------------------

    cleaned.sort(
        key=lambda item: item["line"]
    )

    for index in range(
        len(cleaned) - 1
    ):

        current = cleaned[index]
        next_item = cleaned[index + 1]

        if current["end"] > next_item["start"]:

            midpoint = (
                current["end"]
                + next_item["start"]
            ) / 2.0

            current["end"] = round(
                midpoint,
                3
            )

            next_item["start"] = round(
                midpoint,
                3
            )

            current["duration"] = round(
                current["end"]
                - current["start"],
                3
            )

            next_item["duration"] = round(
                next_item["end"]
                - next_item["start"],
                3
            )

    return cleaned


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)
    print("MUSIC1D - LYRIC TIMING V3.2")
    print("=" * 60)

    # --------------------------------------------------------
    # LOAD
    # --------------------------------------------------------

    lyrics = load_lyrics()

    beat_data = load_json(
        BEAT_FILE
    )

    vocal_data = load_json(
        VOCAL_FILE
    )

    beats = normalize_beats(
        beat_data
    )

    vocal_regions = normalize_vocal_regions(
        vocal_data
    )

    print(
        f"Lyric lines   : {len(lyrics)}"
    )

    print(
        f"Beat count    : {len(beats)}"
    )

    print(
        f"Vocal regions : {len(vocal_regions)}"
    )

    # --------------------------------------------------------
    # LYRIC VERIFICATION
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("LYRIC VERIFICATION")
    print("=" * 60)

    for index, text in enumerate(
        lyrics,
        start=1
    ):
        print(
            f"{index:02d}: {text}"
        )

    # --------------------------------------------------------
    # VOCAL REGIONS
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("VOCAL REGIONS")
    print("=" * 60)

    for index, (
        start,
        end
    ) in enumerate(
        vocal_regions,
        start=1
    ):

        print(
            f"{index:02d} "
            f"{start:8.2f} -> "
            f"{end:8.2f} "
            f"({end - start:5.2f}s)"
        )

    # --------------------------------------------------------
    # PHRASE GROUPS
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("V3.2 PHRASE GROUPS")
    print("=" * 60)

    for group in PHRASE_GROUPS:

        start_line, end_line = group[
            "lines"
        ]

        print(
            f"Lines "
            f"{start_line:02d}-{end_line:02d} "
            f"{group['start']:8.2f} -> "
            f"{group['end']:8.2f} "
            f"[{group['section']}]"
        )

    # --------------------------------------------------------
    # BUILD RAW TIMINGS
    # --------------------------------------------------------

    raw_timings = []

    for group in PHRASE_GROUPS:

        start_line, end_line = group[
            "lines"
        ]

        line_numbers = list(
            range(
                start_line,
                end_line + 1
            )
        )

        phrase_timings = (
            allocate_lines_to_phrase(
                line_numbers=line_numbers,
                lyrics=lyrics,
                phrase_start=group["start"],
                phrase_end=group["end"],
                vocal_regions=vocal_regions,
                beats=beats,
            )
        )

        for item in phrase_timings:

            raw_timings.append(
                {
                    "line": item["line"],
                    "text": item["text"],
                    "section": group["section"],
                    "raw_start": item[
                        "raw_start"
                    ],
                    "raw_end": item[
                        "raw_end"
                    ],
                }
            )

    # --------------------------------------------------------
    # INITIAL CONVERSION
    # --------------------------------------------------------

    timings = []

    for item in raw_timings:

        timings.append(
            {
                "line": item["line"],
                "text": item["text"],
                "section": item["section"],
                "start": item["raw_start"],
                "end": item["raw_end"],
            }
        )

    # --------------------------------------------------------
    # CHORUS PATTERN PASS
    # --------------------------------------------------------

    for section in (
        "chorus_1",
        "chorus_2",
        "chorus_3",
        "chorus_4",
        "chorus_5",
    ):

        timings = apply_chorus_pattern(
            timings,
            lyrics,
            beats,
            section
        )

    # --------------------------------------------------------
    # FINAL CLEANUP
    # --------------------------------------------------------

    timings = clean_timings(
        timings,
        beats,
        vocal_regions
    )

    # --------------------------------------------------------
    # ADD INDEX
    # --------------------------------------------------------

    final_output = []

    for item in timings:

        final_output.append(
            {
                "line": item["line"],
                "text": item["text"],
                "start": item["start"],
                "end": item["end"],
                "duration": item["duration"],
                "section": item["section"],
            }
        )

    # --------------------------------------------------------
    # SAFETY CHECK
    # --------------------------------------------------------

    if len(final_output) != 56:
        raise RuntimeError(
            "Timing generation failed: "
            f"expected 56 lines, got "
            f"{len(final_output)}"
        )

    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            final_output,
            f,
            ensure_ascii=False,
            indent=2
        )

    # --------------------------------------------------------
    # PRINT RESULT
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("V3.2 FINAL TIMINGS")
    print("=" * 60)

    for item in final_output:

        print(
            f"{item['line']:02d} "
            f"{item['start']:8.2f} -> "
            f"{item['end']:8.2f} "
            f"({item['duration']:5.2f}s) "
            f"[{item['section']}] "
            f"{item['text']}"
        )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("V3.2 COMPLETE")
    print("=" * 60)

    print(
        f"Output file : {OUTPUT_FILE}"
    )

    print(
        f"Total lines : {len(final_output)}"
    )

    print(
        f"Last lyric  : "
        f"{final_output[-1]['end']:.2f}s"
    )

    print()
    print(
        "Timing is based on vocal activity, "
        "beat grid and repeated chorus structure."
    )


if __name__ == "__main__":
    main()