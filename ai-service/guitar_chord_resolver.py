import json
from pathlib import Path


# ============================================================
# MUSIC1D - GUITAR CHORD RESOLVER
# ============================================================
#
# Purpose:
# Turn noisy guitar chord candidates into conservative
# candidate chord sections using Music1D's existing
# song-level chord analysis as validation.
#
# IMPORTANT:
# These are ESTIMATED guitar chords, not ground truth.
# ============================================================


INPUT_FILE = Path("guitar_analysis.json")
OUTPUT_FILE = Path("guitar_chords_resolved.json")


# ============================================================
# MUSIC1D SONG-LEVEL CHORD SET
# ============================================================

VALID_CHORDS = [
    "A",
    "Bm",
    "C#m",
    "D",
    "E",
    "F#m",
]


# ============================================================
# RAW -> VALIDATED CHORD MAPPING
# ============================================================
#
# The previous detector only produced major-style labels.
#
# We can safely reinterpret:
#
# B   -> Bm
# C#  -> C#m
#
# because those minor chords already exist in the independent
# song-level analysis.
#
# C and G are NOT automatically converted.
# That would be guessing.
# ============================================================

SAFE_MAPPING = {
    "A": "A",
    "B": "Bm",
    "C#": "C#m",
    "D": "D",
    "E": "E",
}


# ============================================================
# SETTINGS
# ============================================================

# Ignore very weak raw candidates.
MIN_EVIDENCE = 0.42

# Ignore extremely short candidates.
MIN_DURATION = 1.5

# After resolving, merge sections when the same chord is found
# close together.
MERGE_GAP = 1.0

# If a chord section is shorter than this after processing,
# remove it.
FINAL_MIN_DURATION = 2.0


# ============================================================
# LOAD
# ============================================================

print()
print("=" * 72)
print("MUSIC1D - GUITAR CHORD RESOLVER")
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

    data = json.load(f)


raw = data.get(
    "candidate_chords",
    [],
)


print(
    f"Raw guitar chord windows: {len(raw)}"
)


# ============================================================
# RESOLVE RAW CANDIDATES
# ============================================================

resolved = []

rejected = []


for item in raw:

    raw_chord = str(
        item.get("chord", "")
    ).strip()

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


    # --------------------------------------------------------
    # Evidence filter
    # --------------------------------------------------------

    if evidence < MIN_EVIDENCE:

        rejected.append({
            "reason": "weak_evidence",
            "chord": raw_chord,
            "start": start,
            "end": end,
        })

        continue


    # --------------------------------------------------------
    # Duration filter
    # --------------------------------------------------------

    if duration < MIN_DURATION:

        rejected.append({
            "reason": "short_duration",
            "chord": raw_chord,
            "start": start,
            "end": end,
        })

        continue


    # --------------------------------------------------------
    # Safe chord resolution
    # --------------------------------------------------------

    if raw_chord not in SAFE_MAPPING:

        rejected.append({
            "reason": "unsupported_chord",
            "chord": raw_chord,
            "start": start,
            "end": end,
        })

        continue


    resolved_chord = SAFE_MAPPING[
        raw_chord
    ]


    # Safety check
    if resolved_chord not in VALID_CHORDS:

        rejected.append({
            "reason": "invalid_resolved_chord",
            "chord": raw_chord,
            "start": start,
            "end": end,
        })

        continue


    resolved.append({

        "chord": resolved_chord,

        "raw_chord": raw_chord,

        "start": start,

        "end": end,

        "duration": duration,

        "evidence": evidence,

    })


print(
    f"Accepted candidates: {len(resolved)}"
)

print(
    f"Rejected candidates: {len(rejected)}"
)


# ============================================================
# SORT BY TIME
# ============================================================

resolved.sort(
    key=lambda x: x["start"]
)


# ============================================================
# MERGE SAME CHORD
# ============================================================

merged = []


for item in resolved:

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


    gap = (
        item["start"]
        - previous["end"]
    )


    if same_chord and gap <= MERGE_GAP:

        previous["end"] = max(
            previous["end"],
            item["end"],
        )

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
    f"After same-chord merging: {len(merged)}"
)


# ============================================================
# REMOVE SHORT FINAL SECTIONS
# ============================================================

final_sections = []


for item in merged:

    if item["duration"] < FINAL_MIN_DURATION:

        continue


    final_sections.append({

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

        "raw_sources": [
            item["raw_chord"]
        ],

    })


# ============================================================
# BUILD PROGRESSION
# ============================================================

progression = []


for section in final_sections:

    chord = section["chord"]


    if not progression:

        progression.append(chord)

        continue


    if progression[-1] != chord:

        progression.append(chord)


# ============================================================
# UNIQUE CHORDS
# ============================================================

unique_chords = sorted(
    set(progression)
)


# ============================================================
# COVERAGE
# ============================================================

total_duration = float(
    data.get(
        "duration",
        0
    )
)


if total_duration <= 0:

    # Fall back to the last section.
    if final_sections:

        total_duration = max(
            section["end"]
            for section in final_sections
        )


covered_duration = sum(
    section["duration"]
    for section in final_sections
)


if total_duration > 0:

    coverage = (
        covered_duration
        / total_duration
    )

else:

    coverage = 0.0


# ============================================================
# OUTPUT
# ============================================================

result = {

    "instrument": "guitar",

    "method": (
        "Demucs 6-stem guitar separation + "
        "chord candidate analysis + "
        "conservative song-level validation"
    ),

    "raw_candidate_count":
        len(raw),

    "accepted_candidate_count":
        len(resolved),

    "rejected_candidate_count":
        len(rejected),

    "final_section_count":
        len(final_sections),

    "progression":
        progression,

    "unique_chords":
        unique_chords,

    "validated_chords":
        VALID_CHORDS,

    "coverage_ratio":
        round(
            coverage,
            3,
        ),

    "sections":
        final_sections,

    "rejection_summary": {

        "unsupported_chords": sorted(
            set(
                x["chord"]
                for x in rejected
                if x["reason"]
                == "unsupported_chord"
            )
        ),

    },

    "warning": (
        "These are conservative candidate guitar chords "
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
# DISPLAY RESULT
# ============================================================

print()
print("=" * 72)
print("RESOLVED GUITAR CHORD RESULT")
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
        "No sufficiently reliable chord progression."
    )


print()

print(
    "Unique validated chords:"
)

if unique_chords:

    print(
        ", ".join(unique_chords)
    )

else:

    print("None")


print()

print(
    f"Final sections: "
    f"{len(final_sections)}"
)

print(
    f"Estimated coverage: "
    f"{coverage:.1%}"
)


print()

print(
    "First chord sections:"
)

for section in final_sections[:30]:

    start = section["start"]
    end = section["end"]
    chord = section["chord"]
    evidence = section["evidence"]

    print(
        f"{start:7.2f}s - "
        f"{end:7.2f}s   "
        f"{chord:4s}   "
        f"evidence={evidence:.3f}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()