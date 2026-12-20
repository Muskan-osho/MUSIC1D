import json
from pathlib import Path


# ============================================================
# MUSIC1D - GUITAR CHORD STABILIZER
# ============================================================
#
# Input:
#   guitar_analysis.json
#
# Process:
#   1. Remove weak chord candidates
#   2. Normalize chord names
#   3. Merge consecutive identical chords
#   4. Remove very short chord changes
#   5. Compare against the existing song-level chord analysis
#
# Output:
#   guitar_chords.json
# ============================================================


INPUT_FILE = Path("guitar_analysis.json")
OUTPUT_FILE = Path("guitar_chords.json")


# ============================================================
# SETTINGS
# ============================================================

# Candidate chord evidence below this value is ignored.
MIN_EVIDENCE = 0.42

# Very short chord sections are usually unstable estimates.
MIN_SECTION_DURATION = 1.5

# After merging, extremely short sections can still remain.
MIN_FINAL_DURATION = 1.0


# ============================================================
# EXISTING SONG-LEVEL CHORDS
# ============================================================
#
# These came from Music1D's existing song analysis.
#
# They are used only as supporting validation.
# They are NOT forced onto the guitar analysis.
# ============================================================

SONG_LEVEL_CHORDS = {
    "A",
    "Bm",
    "D",
    "C#m",
    "F#m",
    "E",
}


# ============================================================
# LOAD GUITAR ANALYSIS
# ============================================================


print()
print("=" * 72)
print("MUSIC1D - GUITAR CHORD STABILIZER")
print("=" * 72)
print()

if not INPUT_FILE.exists():

    raise FileNotFoundError(
        f"Missing file: {INPUT_FILE}"
    )


with open(
    INPUT_FILE,
    "r",
    encoding="utf-8",
) as f:

    guitar_data = json.load(f)


raw_chords = guitar_data.get(
    "candidate_chords",
    [],
)


print(
    f"Raw chord windows: {len(raw_chords)}"
)


# ============================================================
# NORMALIZE CHORD NAME
# ============================================================


def normalize_chord(chord):

    if not chord:
        return None

    chord = str(chord).strip()

    # The current detector only produces major-root names.
    # Keep this function ready for future minor/seventh chords.

    aliases = {
        "Db": "C#",
        "Eb": "D#",
        "Gb": "F#",
        "Ab": "G#",
        "Bb": "A#",
    }

    return aliases.get(
        chord,
        chord,
    )


# ============================================================
# STEP 1 - FILTER WEAK WINDOWS
# ============================================================


filtered = []

for item in raw_chords:

    chord = normalize_chord(
        item.get("chord")
    )

    start = float(
        item.get("start", 0)
    )

    end = float(
        item.get("end", 0)
    )

    evidence = float(
        item.get("evidence", 0)
    )

    duration = end - start

    if chord is None:
        continue

    if evidence < MIN_EVIDENCE:
        continue

    if duration < MIN_SECTION_DURATION:
        continue

    filtered.append({
        "chord": chord,
        "start": start,
        "end": end,
        "duration": duration,
        "evidence": evidence,
    })


print(
    f"After evidence filtering: {len(filtered)}"
)


# ============================================================
# STEP 2 - MERGE CONSECUTIVE IDENTICAL CHORDS
# ============================================================


merged = []


for item in filtered:

    if not merged:

        merged.append(
            item.copy()
        )

        continue

    previous = merged[-1]

    same_chord = (
        previous["chord"]
        == item["chord"]
    )

    close_enough = (
        item["start"]
        - previous["end"]
        <= 1.0
    )

    if same_chord and close_enough:

        previous["end"] = item["end"]

        previous["duration"] = (
            previous["end"]
            - previous["start"]
        )

        previous["evidence"] = max(
            previous["evidence"],
            item["evidence"],
        )

    else:

        merged.append(
            item.copy()
        )


print(
    f"After merging: {len(merged)}"
)


# ============================================================
# STEP 3 - REMOVE VERY SHORT FINAL SECTIONS
# ============================================================


stabilized = []

for item in merged:

    if item["duration"] < MIN_FINAL_DURATION:

        continue

    stabilized.append(item)


print(
    f"After duration filtering: "
    f"{len(stabilized)}"
)


# ============================================================
# STEP 4 - BUILD CHORD PROGRESSION
# ============================================================


progression = []

for item in stabilized:

    chord = item["chord"]

    if not progression:

        progression.append(chord)

        continue

    if progression[-1] != chord:

        progression.append(chord)


# ============================================================
# STEP 5 - VALIDATE AGAINST SONG-LEVEL CHORDS
# ============================================================


observed_chords = set(
    progression
)

known_chords = SONG_LEVEL_CHORDS

supported = sorted(
    observed_chords
    & known_chords
)

new_candidates = sorted(
    observed_chords
    - known_chords
)


if observed_chords:

    validation_ratio = (
        len(supported)
        / len(observed_chords)
    )

else:

    validation_ratio = 0.0


# ============================================================
# BUILD FINAL SECTIONS
# ============================================================


sections = []

for item in stabilized:

    sections.append({

        "chord": item["chord"],

        "start": round(
            item["start"],
            2,
        ),

        "end": round(
            item["end"],
            2,
        ),

        "duration": round(
            item["duration"],
            2,
        ),

        "evidence": round(
            item["evidence"],
            3,
        ),

        "supported_by_song_analysis":
            item["chord"]
            in known_chords,

    })


# ============================================================
# OUTPUT
# ============================================================


result = {

    "instrument": "guitar",

    "source": str(
        INPUT_FILE
    ),

    "raw_window_count":
        len(raw_chords),

    "filtered_window_count":
        len(filtered),

    "stabilized_section_count":
        len(sections),

    "progression":
        progression,

    "unique_chords":
        sorted(observed_chords),

    "validation": {

        "song_level_chords":
            sorted(known_chords),

        "supported_chords":
            supported,

        "new_candidates":
            new_candidates,

        "support_ratio":
            round(
                validation_ratio,
                3,
            ),

    },

    "sections":
        sections,

    "warning": (
        "These are stabilized candidate chords "
        "estimated from the separated guitar stem. "
        "They are not guaranteed ground truth."
    ),

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        result,
        f,
        indent=2,
        ensure_ascii=False,
    )


# ============================================================
# TERMINAL SUMMARY
# ============================================================


print()
print("=" * 72)
print("STABILIZED GUITAR CHORD RESULT")
print("=" * 72)
print()

print(
    "Progression:"
)

if progression:

    print(
        " → ".join(progression)
    )

else:

    print(
        "No reliable chord progression found."
    )


print()

print(
    "Unique candidate chords:"
)

if observed_chords:

    print(
        ", ".join(
            sorted(observed_chords)
        )
    )

else:

    print("None")


print()

print(
    "Supported by existing song analysis:"
)

if supported:

    print(
        ", ".join(supported)
    )

else:

    print("None")


print()

print(
    "New candidate chords:"
)

if new_candidates:

    print(
        ", ".join(new_candidates)
    )

else:

    print("None")


print()

print(
    f"Validation support: "
    f"{validation_ratio:.1%}"
)

print()

print(
    f"Final chord sections: "
    f"{len(sections)}"
)

print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()