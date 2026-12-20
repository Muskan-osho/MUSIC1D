import json
from pathlib import Path


# ============================================================
# MUSIC1D - GUITAR HARMONY TIMELINE CLEANER
# ============================================================
#
# Input:
#   guitar_harmony_analysis.json
#
# Purpose:
#   Convert overlapping harmonic analysis windows into one
#   clean, non-overlapping timeline.
#
# IMPORTANT:
#   This does NOT invent new chords.
#   It only resolves timeline overlaps using the confidence
#   and similarity already calculated by the analyzer.
# ============================================================


INPUT_FILE = Path(
    "guitar_harmony_analysis.json"
)

OUTPUT_FILE = Path(
    "guitar_harmony_timeline.json"
)


# ============================================================
# SETTINGS
# ============================================================

MIN_SECTION_SECONDS = 2.0

# Small gaps between sections can be filled.
MAX_GAP_SECONDS = 1.0


# ============================================================
# LOAD
# ============================================================

print()
print("=" * 72)
print("MUSIC1D - GUITAR HARMONY TIMELINE CLEANER")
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


raw_sections = data.get(
    "sections",
    []
)


print(
    f"Input harmonic sections: "
    f"{len(raw_sections)}"
)


if not raw_sections:

    raise RuntimeError(
        "No harmonic sections found."
    )


# ============================================================
# SORT
# ============================================================

sections = sorted(
    raw_sections,
    key=lambda x: (
        float(x["start"]),
        float(x["end"]),
    ),
)


# ============================================================
# BUILD BOUNDARIES
# ============================================================
#
# Every original section represents a region of evidence.
#
# When two sections overlap, we divide their overlap at the
# midpoint and give each chord its strongest available region.
#
# Example:
#
# A       12 ---- 22
# F#m             20 ---- 24
#
# becomes:
#
# A       12 -------- 21
# F#m              21 ---- 24
#
# The exact boundary is determined from the relative evidence.
# ============================================================


cleaned = []


for section in sections:

    chord = section["chord"]

    start = float(
        section["start"]
    )

    end = float(
        section["end"]
    )

    similarity = float(
        section.get(
            "similarity",
            0.0,
        )
    )

    margin = float(
        section.get(
            "margin",
            0.0,
        )
    )

    confidence = section.get(
        "confidence",
        "low",
    )


    if end <= start:

        continue


    current = {

        "chord":
            chord,

        "start":
            start,

        "end":
            end,

        "similarity":
            similarity,

        "margin":
            margin,

        "confidence":
            confidence,

    }


    if not cleaned:

        cleaned.append(
            current
        )

        continue


    previous = cleaned[-1]


    # --------------------------------------------------------
    # Case 1:
    # Same chord and overlapping/adjacent.
    # --------------------------------------------------------

    if (
        previous["chord"]
        == current["chord"]
        and current["start"]
        <= previous["end"]
        + MAX_GAP_SECONDS
    ):

        previous["end"] = max(
            previous["end"],
            current["end"],
        )

        # Keep the strongest evidence.
        if (
            current["similarity"]
            > previous["similarity"]
        ):

            previous["similarity"] = (
                current["similarity"]
            )

        if (
            current["margin"]
            > previous["margin"]
        ):

            previous["margin"] = (
                current["margin"]
            )

        continue


    # --------------------------------------------------------
    # Case 2:
    # No overlap.
    # --------------------------------------------------------

    if current["start"] >= previous["end"]:

        cleaned.append(
            current
        )

        continue


    # --------------------------------------------------------
    # Case 3:
    # OVERLAPPING DIFFERENT CHORDS.
    # --------------------------------------------------------
    #
    # Example:
    #
    # A    12 ---------------- 22
    # F#m                20 -------- 24
    #
    # Determine which chord has stronger evidence.
    #
    # If one is clearly stronger, its region gets more of the
    # overlap.
    #
    # Otherwise use the midpoint.
    # --------------------------------------------------------

    overlap_start = current["start"]

    overlap_end = previous["end"]

    overlap_duration = (
        overlap_end
        - overlap_start
    )


    if overlap_duration <= 0:

        cleaned.append(
            current
        )

        continue


    score_difference = (
        current["similarity"]
        - previous["similarity"]
    )


    # Stronger current chord.
    if score_difference > 0.04:

        boundary = (
            overlap_start
            + overlap_duration * 0.35
        )

    # Stronger previous chord.
    elif score_difference < -0.04:

        boundary = (
            overlap_start
            + overlap_duration * 0.65
        )

    # Similar evidence: midpoint.
    else:

        boundary = (
            overlap_start
            + overlap_duration * 0.50
        )


    # Previous section ends at boundary.
    previous["end"] = boundary


    # Current section begins at boundary.
    current["start"] = boundary


    # Only keep valid current section.
    if current["end"] > current["start"]:

        cleaned.append(
            current
        )


# ============================================================
# SECOND PASS
# ============================================================
#
# Ensure that no sections overlap after the first pass.
# ============================================================


non_overlapping = []


for section in cleaned:

    if not non_overlapping:

        non_overlapping.append(
            section
        )

        continue


    previous = non_overlapping[-1]


    if section["start"] < previous["end"]:

        section["start"] = (
            previous["end"]
        )


    if section["end"] <= section["start"]:

        continue


    non_overlapping.append(
        section
    )


# ============================================================
# MERGE ADJACENT SAME CHORDS
# ============================================================


merged = []


for section in non_overlapping:

    if not merged:

        merged.append(
            section.copy()
        )

        continue


    previous = merged[-1]


    gap = (
        section["start"]
        - previous["end"]
    )


    if (
        previous["chord"]
        == section["chord"]
        and gap <= MAX_GAP_SECONDS
    ):

        previous["end"] = max(
            previous["end"],
            section["end"],
        )

        previous["similarity"] = max(
            previous["similarity"],
            section["similarity"],
        )

        previous["margin"] = max(
            previous["margin"],
            section["margin"],
        )

    else:

        merged.append(
            section.copy()
        )


# ============================================================
# REMOVE VERY SHORT SECTIONS
# ============================================================


final_sections = []


for section in merged:

    duration = (
        section["end"]
        - section["start"]
    )


    if duration < MIN_SECTION_SECONDS:

        continue


    final_sections.append({

        "chord":
            section["chord"],

        "start":
            round(
                section["start"],
                2,
            ),

        "end":
            round(
                section["end"],
                2,
            ),

        "duration":
            round(
                duration,
                2,
            ),

        "similarity":
            round(
                section["similarity"],
                3,
            ),

        "margin":
            round(
                section["margin"],
                3,
            ),

        "confidence":
            section["confidence"],

    })


# ============================================================
# BUILD PROGRESSION
# ============================================================


progression = []


for section in final_sections:

    chord = section["chord"]


    if not progression:

        progression.append(chord)

    elif progression[-1] != chord:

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


duration_seconds = float(
    data.get(
        "duration_seconds",
        308.58,
    )
)


covered_duration = sum(
    section["duration"]
    for section in final_sections
)


coverage = (
    covered_duration
    / duration_seconds
    if duration_seconds > 0
    else 0.0
)


# ============================================================
# VALIDATION
# ============================================================

expected_song_chords = {
    "A",
    "Bm",
    "C#m",
    "D",
    "E",
    "F#m",
}


supported = sorted(
    set(unique_chords)
    & expected_song_chords
)


# ============================================================
# SAVE
# ============================================================


result = {

    "instrument":
        "guitar",

    "source":
        str(INPUT_FILE),

    "method":
        (
            "Overlap resolution and timeline "
            "cleanup of guitar harmony estimates"
        ),

    "input_sections":
        len(raw_sections),

    "final_sections":
        len(final_sections),

    "progression":
        progression,

    "unique_chords":
        unique_chords,

    "supported_song_chords":
        supported,

    "coverage":
        round(
            coverage,
            3,
        ),

    "sections":
        final_sections,

    "warning":
        (
            "Estimated guitar harmony timeline. "
            "Chord labels are candidates, not guaranteed "
            "ground truth."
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
# DISPLAY
# ============================================================


print()
print("=" * 72)
print("CLEAN GUITAR HARMONY TIMELINE")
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

    print("None")


print()

print(
    "Unique chords:"
)

print(
    ", ".join(unique_chords)
    if unique_chords
    else "None"
)


print()

print(
    f"Final sections: "
    f"{len(final_sections)}"
)

print(
    f"Coverage: "
    f"{coverage:.1%}"
)

print()

print(
    "Non-overlapping chord timeline:"
)

for section in final_sections:

    print(
        f"{section['start']:7.2f}s - "
        f"{section['end']:7.2f}s   "
        f"{section['chord']:4s}   "
        f"{section['confidence']:6s}   "
        f"similarity="
        f"{section['similarity']:.3f}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()