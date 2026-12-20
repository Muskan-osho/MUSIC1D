import json
from pathlib import Path


# ============================================================
# MUSIC1D - FINAL ZERO-DURATION WORD FIX
# ============================================================

INPUT_FILE = Path("final_word_timestamps.json")
OUTPUT_FILE = Path("final_word_timestamps.json")

MIN_DURATION = 0.05


print("=" * 60)
print("MUSIC1D - FINAL ZERO-DURATION WORD FIX")
print("=" * 60)


# ------------------------------------------------------------
# LOAD
# ------------------------------------------------------------

with INPUT_FILE.open("r", encoding="utf-8") as f:
    data = json.load(f)


repaired = []


# ------------------------------------------------------------
# FIX ONLY ZERO / NEGATIVE WORDS
# ------------------------------------------------------------

for line in data["lines"]:

    words = line["words"]

    for i, word in enumerate(words):

        start = float(word["start"])
        end = float(word["end"])

        if end > start:
            continue

        # ----------------------------------------------------
        # Find the next word start
        # ----------------------------------------------------

        next_start = None

        if i + 1 < len(words):
            candidate = float(words[i + 1]["start"])

            if candidate > start:
                next_start = candidate

        # ----------------------------------------------------
        # Find previous word end
        # ----------------------------------------------------

        previous_end = None

        if i > 0:
            candidate = float(words[i - 1]["end"])

            if candidate <= start:
                previous_end = candidate

        # ----------------------------------------------------
        # Choose a safe duration
        # ----------------------------------------------------

        if next_start is not None:

            available = next_start - start

            # Use a small duration, but never consume
            # more than half of the available gap.
            duration = min(
                MIN_DURATION,
                available / 2
            )

            # Safety fallback
            if duration <= 0:
                duration = MIN_DURATION

            new_end = start + duration

        else:

            # If this is the final word, extend forward.
            new_end = start + MIN_DURATION

        # ----------------------------------------------------
        # Apply
        # ----------------------------------------------------

        word["end"] = round(new_end, 3)

        repaired.append(
            (
                line["line_number"],
                word["word"],
                start,
                word["end"]
            )
        )


# ------------------------------------------------------------
# VALIDATE
# ------------------------------------------------------------

invalid = []

for line in data["lines"]:

    for word in line["words"]:

        start = float(word["start"])
        end = float(word["end"])

        if end <= start:
            invalid.append(
                (
                    line["line_number"],
                    word["word"],
                    start,
                    end
                )
            )


# ------------------------------------------------------------
# UPDATE METADATA
# ------------------------------------------------------------

data["refinement_version"] = "V3.1-final-zero-fix"
data["production_ready"] = len(invalid) == 0


# ------------------------------------------------------------
# SAVE
# ------------------------------------------------------------

with OUTPUT_FILE.open("w", encoding="utf-8") as f:
    json.dump(
        data,
        f,
        ensure_ascii=False,
        indent=2
    )


# ------------------------------------------------------------
# REPORT
# ------------------------------------------------------------

print()
print("=" * 60)
print("FINAL ZERO-DURATION FIX COMPLETE")
print("=" * 60)

print(f"Words repaired:     {len(repaired)}")
print(f"Invalid after:      {len(invalid)}")

if repaired:
    print()
    print("Repaired:")
    for item in repaired:
        print(
            f"   Line {item[0]}: "
            f"{item[1]} "
            f"{item[2]:.3f} -> {item[3]:.3f}"
        )

print()

if invalid:
    print("Remaining invalid words:")
    for item in invalid:
        print("  ", item)

else:
    print("All words now have positive duration.")

print()
print(f"Output: {OUTPUT_FILE}")
print(
    "Production ready:",
    "YES" if len(invalid) == 0 else "NO"
)
print("=" * 60)