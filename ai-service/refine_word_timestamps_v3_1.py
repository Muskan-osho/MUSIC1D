import json
from pathlib import Path


# ============================================================
# MUSIC1D - FINAL WORD TIMESTAMP CLEANUP V3.1
# ============================================================
#
# Purpose:
#   Final safety cleanup after V3.
#
# Fixes:
#   - Any remaining zero-duration words
#   - Any word shorter than 0.05 seconds
#
# Important:
#   This does NOT rerun MMS.
#   This does NOT rerun Whisper.
#   This does NOT change the overall lyric timing.
#   This only repairs impossible karaoke word durations.
#
# Input:
#   final_word_timestamps_v3.json
#
# Output:
#   final_word_timestamps.json
# ============================================================


INPUT_FILE = Path("final_word_timestamps_v3.json")
OUTPUT_FILE = Path("final_word_timestamps.json")

MIN_WORD_DURATION = 0.05


# ============================================================
# LOAD
# ============================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found: {INPUT_FILE}"
    )

with INPUT_FILE.open("r", encoding="utf-8") as f:
    data = json.load(f)


lines = data.get("lines", [])


print("=" * 60)
print("MUSIC1D - FINAL WORD TIMESTAMP CLEANUP V3.1")
print("=" * 60)
print(f"Lines: {len(lines)}")
print(f"Minimum word duration: {MIN_WORD_DURATION:.2f}s")
print()


# ============================================================
# HELPERS
# ============================================================

def rtime(value):
    return round(float(value), 3)


def word_duration(word):
    return float(word["end"]) - float(word["start"])


# ============================================================
# PROCESS
# ============================================================

repaired = 0
valid_before = 0
invalid_before = 0
invalid_after = 0


for line in lines:

    words = line.get("words", [])

    if not words:
        continue

    vocal_start = float(
        line.get("vocal_start", line.get("start", 0))
    )

    vocal_end = float(
        line.get("vocal_end", line.get("end", 0))
    )

    # --------------------------------------------------------
    # Count and repair
    # --------------------------------------------------------

    for i, word in enumerate(words):

        start = float(word["start"])
        end = float(word["end"])

        if end - start >= MIN_WORD_DURATION:
            valid_before += 1
            continue

        invalid_before += 1
        repaired += 1

        # ----------------------------------------------------
        # Find previous boundary
        # ----------------------------------------------------

        if i > 0:
            previous_end = float(words[i - 1]["end"])
        else:
            previous_end = vocal_start

        # ----------------------------------------------------
        # Find next boundary
        # ----------------------------------------------------

        if i < len(words) - 1:
            next_start = float(words[i + 1]["start"])
        else:
            next_start = vocal_end

        # ----------------------------------------------------
        # Try to create a 0.05 sec duration
        #
        # Prefer keeping the original start.
        # ----------------------------------------------------

        desired_end = start + MIN_WORD_DURATION

        if desired_end <= next_start and desired_end <= vocal_end:

            word["end"] = rtime(desired_end)

        else:

            # ------------------------------------------------
            # Try moving start backwards.
            # ------------------------------------------------

            desired_start = end - MIN_WORD_DURATION

            if (
                desired_start >= previous_end
                and desired_start >= vocal_start
            ):
                word["start"] = rtime(desired_start)

            else:

                # ------------------------------------------------
                # Last safe option:
                # split the available interval.
                # ------------------------------------------------

                available_start = max(
                    previous_end,
                    vocal_start
                )

                available_end = min(
                    next_start,
                    vocal_end
                )

                available_duration = (
                    available_end - available_start
                )

                if available_duration >= MIN_WORD_DURATION:

                    word["start"] = rtime(
                        available_start
                    )

                    word["end"] = rtime(
                        available_start +
                        MIN_WORD_DURATION
                    )

        # ----------------------------------------------------
        # Round
        # ----------------------------------------------------

        word["start"] = rtime(word["start"])
        word["end"] = rtime(word["end"])


# ============================================================
# FINAL VALIDATION
# ============================================================

bad_words = []

for line in lines:

    for word in line.get("words", []):

        start = float(word["start"])
        end = float(word["end"])

        if end <= start:
            bad_words.append(
                (
                    line["line_number"],
                    word["word"],
                    start,
                    end,
                    "zero/negative duration"
                )
            )

        elif end - start < MIN_WORD_DURATION:
            bad_words.append(
                (
                    line["line_number"],
                    word["word"],
                    start,
                    end,
                    "too short"
                )
            )


invalid_after = len(bad_words)


# ============================================================
# UPDATE METADATA
# ============================================================

data["refinement_version"] = "V3.1"

data["refinement_notes"] = (
    "Final timestamp cleanup after V3. "
    "Remaining zero-duration or extremely short karaoke "
    "words were repaired without rerunning AI alignment."
)

data["production_ready"] = (
    invalid_after == 0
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
# REPORT
# ============================================================

print("=" * 60)
print("V3.1 CLEANUP COMPLETE")
print("=" * 60)

print(f"Valid before:       {valid_before}")
print(f"Invalid before:     {invalid_before}")
print(f"Words repaired:     {repaired}")
print(f"Invalid after:      {invalid_after}")

if bad_words:
    print()
    print("Remaining problems:")
    for item in bad_words:
        print("  ", item)

print()
print(f"Output: {OUTPUT_FILE}")

if invalid_after == 0:
    print("Production ready: YES")
else:
    print("Production ready: NO")

print("=" * 60)