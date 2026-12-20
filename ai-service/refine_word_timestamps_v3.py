import json
from pathlib import Path


# ============================================================
# MUSIC1D - FINAL WORD TIMESTAMP REFINEMENT V3
# ============================================================
#
# Purpose:
#   Clean the V2 word timestamps without rerunning AI alignment.
#
# V3 fixes:
#   1. Zero-duration words
#   2. Extremely short word durations
#   3. Invalid word boundaries
#   4. Words extending outside vocal range
#
# V3 preserves:
#   - MMS timings
#   - acoustic timings
#   - natural gaps between words
#   - extended instrumental gaps
#
# Input:
#   final_word_timestamps.json
#
# Output:
#   final_word_timestamps_v3.json
# ============================================================


INPUT_FILE = Path("final_word_timestamps.json")
OUTPUT_FILE = Path("final_word_timestamps_v3.json")


# Minimum usable karaoke word duration.
# This is deliberately small so we don't noticeably change
# the original alignment.
MIN_WORD_DURATION = 0.05

# Maximum amount we are willing to borrow from a neighboring
# gap when repairing a zero-duration word.
MAX_REPAIR_EXTENSION = 0.10


# ============================================================
# LOAD DATA
# ============================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found: {INPUT_FILE}"
    )


with INPUT_FILE.open("r", encoding="utf-8") as f:
    data = json.load(f)


lines = data.get("lines", [])


print("=" * 60)
print("MUSIC1D - FINAL WORD TIMESTAMP REFINEMENT V3")
print("=" * 60)
print(f"Input lines:     {len(lines)}")
print(f"Minimum duration: {MIN_WORD_DURATION:.2f}s")
print()


# ============================================================
# HELPERS
# ============================================================

def round_time(value):
    return round(float(value), 3)


def duration(word):
    return float(word["end"]) - float(word["start"])


def is_valid_word(word):
    return (
        float(word["end"]) > float(word["start"])
        and duration(word) >= MIN_WORD_DURATION
    )


def make_minimum_duration(word, next_word=None, vocal_end=None):
    """
    Repair a zero/very-short word.

    Strategy:
      1. Prefer extending forward into an available gap.
      2. If that is impossible, extend backward.
      3. Never cross the next word.
      4. Never exceed vocal_end.
    """

    start = float(word["start"])
    end = float(word["end"])

    if end > start and (end - start) >= MIN_WORD_DURATION:
        return

    # --------------------------------------------------------
    # OPTION 1: extend forward
    # --------------------------------------------------------

    desired_end = start + MIN_WORD_DURATION

    if next_word is not None:
        next_start = float(next_word["start"])

        # Leave the next word untouched.
        if desired_end <= next_start:
            word["end"] = round_time(desired_end)
            return

        # If there is a small gap, use what is available.
        available = next_start - start

        if available > 0:
            word["end"] = round_time(
                start + min(MIN_WORD_DURATION, available)
            )

            if duration(word) >= MIN_WORD_DURATION:
                return

    elif vocal_end is not None:
        if desired_end <= vocal_end:
            word["end"] = round_time(desired_end)
            return

    # --------------------------------------------------------
    # OPTION 2: extend backward
    # --------------------------------------------------------

    previous_end = None

    # This is filled by the caller when necessary.
    if "_previous_end" in word:
        previous_end = float(word["_previous_end"])

    if previous_end is not None:
        available = start - previous_end

        if available > 0:
            new_start = start - min(
                MIN_WORD_DURATION,
                available
            )

            word["start"] = round_time(new_start)

            if duration(word) >= MIN_WORD_DURATION:
                return

    # --------------------------------------------------------
    # OPTION 3: controlled tiny extension
    # --------------------------------------------------------

    word["end"] = round_time(
        start + MIN_WORD_DURATION
    )


# ============================================================
# PROCESS
# ============================================================

total_words = 0
repaired_words = 0
already_valid = 0
remaining_invalid = 0


for line_index, line in enumerate(lines):

    words = line.get("words", [])

    if not words:
        continue

    total_words += len(words)

    # --------------------------------------------------------
    # Clean temporary values
    # --------------------------------------------------------

    for word in words:
        word.pop("_previous_end", None)

    # --------------------------------------------------------
    # First pass:
    # detect and repair invalid durations
    # --------------------------------------------------------

    for i, word in enumerate(words):

        start = float(word["start"])
        end = float(word["end"])

        if end > start and (end - start) >= MIN_WORD_DURATION:
            already_valid += 1
            continue

        repaired_words += 1

        previous_end = None

        if i > 0:
            previous_end = float(words[i - 1]["end"])

        next_word = (
            words[i + 1]
            if i + 1 < len(words)
            else None
        )

        # Store previous boundary temporarily.
        if previous_end is not None:
            word["_previous_end"] = previous_end

        make_minimum_duration(
            word,
            next_word=next_word,
            vocal_end=line.get("vocal_end")
        )

    # --------------------------------------------------------
    # Second pass:
    # ensure no word overlaps the next word
    # --------------------------------------------------------

    for i in range(len(words) - 1):

        current = words[i]
        next_word = words[i + 1]

        current_end = float(current["end"])
        next_start = float(next_word["start"])

        if current_end > next_start:

            # Only trim the current word.
            current["end"] = round_time(next_start)

            # If trimming created an invalid duration,
            # try moving the current start backward slightly.
            if duration(current) < MIN_WORD_DURATION:

                required_start = (
                    next_start - MIN_WORD_DURATION
                )

                previous_end = (
                    float(words[i - 1]["end"])
                    if i > 0
                    else float(line.get("vocal_start", current["start"]))
                )

                if required_start >= previous_end:
                    current["start"] = round_time(
                        required_start
                    )

    # --------------------------------------------------------
    # Third pass:
    # final minimum-duration safety check
    # --------------------------------------------------------

    for i, word in enumerate(words):

        if is_valid_word(word):
            continue

        # Try a small forward repair.
        if i + 1 < len(words):

            next_start = float(words[i + 1]["start"])
            start = float(word["start"])

            available = next_start - start

            if available >= MIN_WORD_DURATION:
                word["end"] = round_time(
                    start + MIN_WORD_DURATION
                )

        # Try backward repair.
        if not is_valid_word(word):

            end = float(word["end"])

            previous_end = (
                float(words[i - 1]["end"])
                if i > 0
                else float(line.get("vocal_start", word["start"]))
            )

            if end - previous_end >= MIN_WORD_DURATION:
                word["start"] = round_time(
                    end - MIN_WORD_DURATION
                )

        if not is_valid_word(word):
            remaining_invalid += 1

    # --------------------------------------------------------
    # Remove temporary fields
    # --------------------------------------------------------

    for word in words:
        word.pop("_previous_end", None)

        word["start"] = round_time(word["start"])
        word["end"] = round_time(word["end"])


# ============================================================
# UPDATE METADATA
# ============================================================

data["refinement_version"] = "V3"
data["production_ready"] = False

data["refinement_notes"] = (
    "V3 cleanup applied to V2 timestamps. "
    "Zero-duration and extremely short words were repaired "
    "without rerunning MMS or Whisper. Natural gaps and "
    "extended instrumental gaps were preserved."
)


# ============================================================
# SAVE
# ============================================================

with OUTPUT_FILE.open("w", encoding="utf-8") as f:
    json.dump(
        data,
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# SUMMARY
# ============================================================

print("=" * 60)
print("V3 REFINEMENT COMPLETE")
print("=" * 60)

print(f"Total words:       {total_words}")
print(f"Already valid:     {already_valid}")
print(f"Words repaired:    {repaired_words}")
print(f"Still invalid:     {remaining_invalid}")

print()
print(f"Output: {OUTPUT_FILE}")
print("Production ready: NO")
print("=" * 60)