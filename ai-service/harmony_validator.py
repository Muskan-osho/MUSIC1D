import json
from pathlib import Path


# ============================================================
# MUSIC1D - CROSS-INSTRUMENT HARMONY VALIDATOR
# ============================================================
#
# Combines:
#
#   Guitar harmony evidence
#   +
#   Bass root-note evidence
#
# The goal is NOT to force agreement.
#
# If guitar says A and bass says A:
#     stronger harmony evidence
#
# If guitar says F#m and bass says F#:
#     stronger harmony evidence
#
# If they disagree:
#     keep the disagreement visible
#
# ============================================================


GUITAR_FILE = Path(
    "guitar_harmony_timeline.json"
)

BASS_FILE = Path(
    "bass_analysis.json"
)

OUTPUT_FILE = Path(
    "harmony_validation.json"
)


# ============================================================
# LOAD JSON
# ============================================================


def load_json(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Missing file:\n{path}"
        )

    with open(
        path,
        "r",
        encoding="utf-8",
    ) as f:

        return json.load(f)


print()
print("=" * 72)
print("MUSIC1D - CROSS-INSTRUMENT HARMONY VALIDATOR")
print("=" * 72)
print()


guitar_data = load_json(
    GUITAR_FILE
)

bass_data = load_json(
    BASS_FILE
)


# ============================================================
# EXTRACT GUITAR SECTIONS
# ============================================================


guitar_sections = (
    guitar_data.get(
        "sections",
        []
    )
)


if not guitar_sections:

    # Compatibility with possible alternative key.
    guitar_sections = (
        guitar_data.get(
            "chord_sections",
            []
        )
    )


print(
    f"Guitar harmony sections: "
    f"{len(guitar_sections)}"
)


# ============================================================
# EXTRACT BASS REGIONS
# ============================================================


bass_regions = (
    bass_data.get(
        "regions",
        []
    )
)


print(
    f"Bass note regions: "
    f"{len(bass_regions)}"
)


# ============================================================
# CHORD ROOT EXTRACTION
# ============================================================


def chord_root(chord):

    if not chord:
        return None

    chord = str(
        chord
    ).strip()


    if len(chord) >= 2:

        if chord[1] == "#":

            return chord[:2]


    return chord[:1]


# ============================================================
# TIME OVERLAP
# ============================================================


def overlap_seconds(
    start_a,
    end_a,
    start_b,
    end_b,
):

    start = max(
        start_a,
        start_b
    )

    end = min(
        end_a,
        end_b
    )

    return max(
        0.0,
        end - start
    )


# ============================================================
# FIND BASS EVIDENCE FOR GUITAR CHORD
# ============================================================


def find_bass_evidence(
    guitar_start,
    guitar_end,
    expected_root,
):

    matches = []

    total_overlap = 0.0

    for bass in bass_regions:

        bass_start = float(
            bass.get(
                "start",
                0
            )
        )

        bass_end = float(
            bass.get(
                "end",
                bass_start
            )
        )

        bass_pitch = bass.get(
            "pitch_class"
        )

        if not bass_pitch:

            note = bass.get(
                "note"
            )

            bass_pitch = (
                note[:2]
                if note
                and len(note) >= 2
                and note[1] == "#"
                else (
                    note[:1]
                    if note
                    else None
                )
            )


        overlap = overlap_seconds(
            guitar_start,
            guitar_end,
            bass_start,
            bass_end,
        )


        if overlap <= 0:

            continue


        total_overlap += overlap


        matches.append({

            "note":
                bass_pitch,

            "start":
                bass_start,

            "end":
                bass_end,

            "overlap":
                round(
                    overlap,
                    2
                ),

            "matches_chord_root":
                (
                    bass_pitch
                    == expected_root
                ),

            "pitch_confidence":
                bass.get(
                    "pitch_confidence"
                ),

        })


    return matches, total_overlap


# ============================================================
# VALIDATE EACH GUITAR SECTION
# ============================================================


validated_sections = []


for guitar in guitar_sections:

    chord = (
        guitar.get(
            "chord"
        )
        or guitar.get(
            "label"
        )
        or guitar.get(
            "name"
        )
    )


    if not chord:

        continue


    start = float(
        guitar.get(
            "start",
            0
        )
    )

    end = float(
        guitar.get(
            "end",
            start
        )
    )


    if end <= start:

        continue


    root = chord_root(
        chord
    )


    bass_matches, overlap = (
        find_bass_evidence(
            start,
            end,
            root
        )
    )


    matching_bass = [
        item
        for item in bass_matches
        if item[
            "matches_chord_root"
        ]
    ]


    matching_overlap = sum(
        item["overlap"]
        for item in matching_bass
    )


    # --------------------------------------------------------
    # EVIDENCE SCORE
    # --------------------------------------------------------
    #
    # This is an evidence score,
    # NOT a probability.
    #
    # Guitar itself is already evidence.
    #
    # Bass agreement increases it.
    # --------------------------------------------------------


    guitar_similarity = guitar.get(
        "similarity"
    )


    if guitar_similarity is None:

        guitar_similarity = 0.0


    guitar_similarity = float(
        guitar_similarity
    )


    if matching_overlap > 0:

        agreement_ratio = (
            matching_overlap
            / max(
                end - start,
                0.01
            )
        )

    else:

        agreement_ratio = 0.0


    # Cap agreement contribution.
    agreement_ratio = min(
        agreement_ratio,
        1.0
    )


    evidence_score = (
        0.5
        + (
            guitar_similarity
            * 0.25
        )
        + (
            agreement_ratio
            * 0.25
        )
    )


    evidence_score = min(
        evidence_score,
        1.0
    )


    # --------------------------------------------------------
    # CLASSIFICATION
    # --------------------------------------------------------


    if matching_overlap >= 1.0:

        evidence = "strong"

    elif matching_overlap > 0:

        evidence = "supporting"

    elif bass_matches:

        evidence = "guitar_only"

    else:

        evidence = "guitar_only"


    # --------------------------------------------------------
    # BASS NOTES DURING THIS SECTION
    # --------------------------------------------------------


    bass_notes = []


    for item in bass_matches:

        note = item[
            "note"
        ]

        if (
            note
            and note not in bass_notes
        ):

            bass_notes.append(
                note
            )


    validated_sections.append({

        "start":
            round(
                start,
                2
            ),

        "end":
            round(
                end,
                2
            ),

        "guitar_chord":
            chord,

        "guitar_root":
            root,

        "guitar_similarity":
            round(
                guitar_similarity,
                3
            ),

        "bass_notes":
            bass_notes,

        "bass_root_agreements":
            [
                item["note"]
                for item in matching_bass
            ],

        "bass_overlap_seconds":
            round(
                overlap,
                2
            ),

        "matching_bass_overlap_seconds":
            round(
                matching_overlap,
                2
            ),

        "evidence":
            evidence,

        "evidence_score":
            round(
                evidence_score,
                3
            ),

    })


# ============================================================
# SUMMARY
# ============================================================


strong_sections = [
    section
    for section in validated_sections
    if section[
        "evidence"
    ] == "strong"
]


supporting_sections = [
    section
    for section in validated_sections
    if section[
        "evidence"
    ] == "supporting"
]


guitar_only_sections = [
    section
    for section in validated_sections
    if section[
        "evidence"
    ] == "guitar_only"
]


# ============================================================
# PROGRESSION
# ============================================================


progression = []


for section in validated_sections:

    chord = section[
        "guitar_chord"
    ]

    if (
        not progression
        or progression[-1] != chord
    ):

        progression.append(
            chord
        )


# ============================================================
# SAVE RESULT
# ============================================================


result = {

    "source": {

        "guitar":
            str(GUITAR_FILE),

        "bass":
            str(BASS_FILE),

    },

    "summary": {

        "guitar_sections":
            len(guitar_sections),

        "validated_sections":
            len(validated_sections),

        "strong_sections":
            len(strong_sections),

        "supporting_sections":
            len(supporting_sections),

        "guitar_only_sections":
            len(guitar_only_sections),

    },

    "candidate_progression":
        progression,

    "sections":
        validated_sections,

    "interpretation": {

        "strong":
            (
                "Guitar harmony is supported by "
                "bass root evidence in the same time region."
            ),

        "supporting":
            (
                "Bass evidence overlaps the guitar "
                "harmony but provides limited root support."
            ),

        "guitar_only":
            (
                "Guitar harmony is present, but the "
                "bass stem does not independently confirm "
                "the chord root in this region."
            ),

    },

    "warning":
        (
            "Cross-instrument evidence strengthens "
            "harmony estimates but does not establish "
            "ground truth. Bass notes may include passing "
            "tones, inversions, or melodic movement."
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
# TERMINAL OUTPUT
# ============================================================


print()
print("=" * 72)
print("HARMONY VALIDATION RESULT")
print("=" * 72)
print()

print(
    f"Validated sections: "
    f"{len(validated_sections)}"
)

print(
    f"Strong guitar + bass agreement: "
    f"{len(strong_sections)}"
)

print(
    f"Supporting bass evidence: "
    f"{len(supporting_sections)}"
)

print(
    f"Guitar-only sections: "
    f"{len(guitar_only_sections)}"
)

print()

print(
    "Candidate harmony progression:"
)

if progression:

    print(
        " → ".join(
            progression
        )
    )

else:

    print(
        "No progression found."
    )


print()

print(
    "Cross-instrument sections:"
)

for section in validated_sections:

    bass_text = (
        ", ".join(
            section[
                "bass_notes"
            ]
        )
        if section[
            "bass_notes"
        ]
        else "none"
    )


    agreement_text = (
        ", ".join(
            section[
                "bass_root_agreements"
            ]
        )
        if section[
            "bass_root_agreements"
        ]
        else "none"
    )


    print(
        f"{section['start']:7.2f}s - "
        f"{section['end']:7.2f}s   "
        f"{section['guitar_chord']:5s}   "
        f"bass=[{bass_text}]   "
        f"root_match=[{agreement_text}]   "
        f"{section['evidence']}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()