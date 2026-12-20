import json
from pathlib import Path


# ============================================================
# MUSIC1D - CONTROLLED VOCAL PHRASE BUILDER V4
# ============================================================

INPUT_FILE = Path("vocal_phrases_v4_split.json")
OUTPUT_FILE = Path("vocal_phrases_v4_final.json")

# A lyric line normally needs at least this much time.
MIN_PHRASE_DURATION = 1.00

# We do not want excessively long lyric candidates.
MAX_PHRASE_DURATION = 6.50

# If a candidate is shorter than this, it should normally
# be merged with the following candidate.
SHORT_PHRASE = 1.35

# Gap smaller than this usually belongs to the same phrase.
MERGE_GAP = 0.45

# Never allow one phrase to grow beyond this unless
# there is no other choice.
HARD_MAX_DURATION = 8.0


print("=" * 60)
print("MUSIC1D - CONTROLLED VOCAL PHRASE BUILDER V4")
print("=" * 60)


# ============================================================
# LOAD
# ============================================================

with open(INPUT_FILE, "r", encoding="utf-8") as f:
    data = json.load(f)

source = data["phrases"]

print(f"Input split phrases : {len(source)}")


# ============================================================
# BASIC CLEANUP
# ============================================================

phrases = []

for item in source:

    start = float(item["start"])
    end = float(item["end"])

    if end <= start:
        continue

    duration = end - start

    phrases.append(
        {
            "start": start,
            "end": end,
            "duration": duration
        }
    )


# ============================================================
# PASS 1
# MERGE VERY SHORT FRAGMENTS
# ============================================================

merged = []

i = 0

while i < len(phrases):

    current = phrases[i]

    # --------------------------------------------------------
    # If this is a normal-sized phrase, keep it.
    # --------------------------------------------------------

    if current["duration"] >= SHORT_PHRASE:

        merged.append(current)
        i += 1
        continue

    # --------------------------------------------------------
    # Short phrase -> try to merge with next phrase.
    # --------------------------------------------------------

    if i + 1 < len(phrases):

        next_phrase = phrases[i + 1]

        combined_start = current["start"]
        combined_end = next_phrase["end"]

        combined_duration = (
            combined_end - combined_start
        )

        gap = (
            next_phrase["start"]
            -
            current["end"]
        )

        if (
            gap <= MERGE_GAP
            and
            combined_duration <= MAX_PHRASE_DURATION
        ):

            merged.append(
                {
                    "start": combined_start,
                    "end": combined_end,
                    "duration": combined_duration
                }
            )

            i += 2
            continue

    # --------------------------------------------------------
    # Try merging short phrase into previous phrase.
    # --------------------------------------------------------

    if merged:

        previous = merged[-1]

        combined_duration = (
            current["end"]
            -
            previous["start"]
        )

        gap = (
            current["start"]
            -
            previous["end"]
        )

        if (
            gap <= MERGE_GAP
            and
            combined_duration <= MAX_PHRASE_DURATION
        ):

            previous["end"] = current["end"]

            previous["duration"] = (
                previous["end"]
                -
                previous["start"]
            )

            i += 1
            continue

    # --------------------------------------------------------
    # Keep it if no safe merge exists.
    # --------------------------------------------------------

    merged.append(current)

    i += 1


# ============================================================
# PASS 2
# MERGE PHRASES THAT ARE TOO SHORT
# ============================================================

changed = True

while changed:

    changed = False

    result = []

    i = 0

    while i < len(merged):

        current = merged[i]

        if (
            current["duration"] >= MIN_PHRASE_DURATION
            or
            i == len(merged) - 1
        ):

            result.append(current)
            i += 1
            continue

        # ----------------------------------------------------
        # Merge with next when possible.
        # ----------------------------------------------------

        next_phrase = merged[i + 1]

        gap = (
            next_phrase["start"]
            -
            current["end"]
        )

        combined_duration = (
            next_phrase["end"]
            -
            current["start"]
        )

        if (
            gap <= MERGE_GAP
            and
            combined_duration <= MAX_PHRASE_DURATION
        ):

            result.append(
                {
                    "start": current["start"],
                    "end": next_phrase["end"],
                    "duration": combined_duration
                }
            )

            i += 2
            changed = True
            continue

        # ----------------------------------------------------
        # Otherwise keep.
        # ----------------------------------------------------

        result.append(current)
        i += 1

    merged = result


# ============================================================
# PASS 3
# MERGE ADJACENT SMALL PHRASES
# ============================================================

final_phrases = []

for phrase in merged:

    if not final_phrases:

        final_phrases.append(phrase)
        continue

    previous = final_phrases[-1]

    gap = (
        phrase["start"]
        -
        previous["end"]
    )

    combined_duration = (
        phrase["end"]
        -
        previous["start"]
    )

    # --------------------------------------------------------
    # If both are short, combine them.
    # --------------------------------------------------------

    if (
        previous["duration"] < SHORT_PHRASE
        and
        phrase["duration"] < SHORT_PHRASE
        and
        gap <= MERGE_GAP
        and
        combined_duration <= MAX_PHRASE_DURATION
    ):

        previous["end"] = phrase["end"]

        previous["duration"] = (
            previous["end"]
            -
            previous["start"]
        )

    else:

        final_phrases.append(phrase)


# ============================================================
# PASS 4
# PREVENT EXCESSIVELY LONG PHRASES
# ============================================================

cleaned = []

for phrase in final_phrases:

    start = phrase["start"]
    end = phrase["end"]
    duration = end - start

    # --------------------------------------------------------
    # If phrase is reasonable, keep.
    # --------------------------------------------------------

    if duration <= HARD_MAX_DURATION:

        cleaned.append(
            {
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(duration, 3)
            }
        )

        continue

    # --------------------------------------------------------
    # Long phrase: split into approximately 2-second chunks.
    # This is only a safety mechanism.
    # --------------------------------------------------------

    target = 2.5

    cursor = start

    while cursor < end:

        next_end = min(
            cursor + target,
            end
        )

        part_duration = next_end - cursor

        if part_duration < MIN_PHRASE_DURATION:
            break

        cleaned.append(
            {
                "start": round(cursor, 3),
                "end": round(next_end, 3),
                "duration": round(part_duration, 3)
            }
        )

        cursor = next_end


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
        max(0.0, gap),
        3
    )


# ============================================================
# SAVE
# ============================================================

output = {
    "source_file": str(INPUT_FILE),
    "phrase_count": len(cleaned),
    "phrases": cleaned
}

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        output,
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# DISPLAY
# ============================================================

print()
print("=" * 60)
print("CONTROLLED V4 VOCAL PHRASES")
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
print("CONTROLLED V4 COMPLETE")
print("=" * 60)

print(f"Input phrases  : {len(source)}")
print(f"Final phrases  : {len(cleaned)}")
print(f"Output file    : {OUTPUT_FILE}")
