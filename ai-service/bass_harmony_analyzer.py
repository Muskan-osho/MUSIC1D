import json
from pathlib import Path
from collections import Counter


# ============================================================
# MUSIC1D - BASS HARMONY ANALYZER
# ============================================================
#
# Uses the already generated bass_analysis.json.
#
# Goal:
#   Interpret bass notes musically without pretending that
#   every bass note is a chord root.
#
# ============================================================


BASS_FILE = Path("bass_analysis.json")
GUITAR_FILE = Path("guitar_harmony_timeline.json")
OUTPUT_FILE = Path("bass_harmony_analysis.json")


# ============================================================
# SETTINGS
# ============================================================

# A note this long is considered sustained.
SUSTAINED_NOTE_SECONDS = 1.0

# Very short notes are more likely to be passing/connecting notes.
PASSING_NOTE_SECONDS = 0.55

# Minimum confidence for strong evidence.
HIGH_CONFIDENCE = 0.78

MEDIUM_CONFIDENCE = 0.68


# ============================================================
# LOAD BASS DATA
# ============================================================

with open(
    BASS_FILE,
    "r",
    encoding="utf-8"
) as f:

    bass_data = json.load(f)


regions = bass_data["regions"]

activity = float(
    bass_data["activity"]
)

root_progression = bass_data[
    "root_progression"
]

unique_pitch_classes = bass_data[
    "unique_pitch_classes"
]


# ============================================================
# BASIC INFORMATION
# ============================================================

print()
print("=" * 72)
print("MUSIC1D - BASS HARMONY ANALYZER")
print("=" * 72)
print()

print(
    f"Bass activity: {activity:.1%}"
)

print(
    f"Stable note regions: {len(regions)}"
)

print(
    f"Unique pitch classes: "
    f"{', '.join(unique_pitch_classes)}"
)

print()


# ============================================================
# CLASSIFY NOTE REGIONS
# ============================================================

classified_regions = []


for region in regions:

    duration = float(
        region["duration"]
    )

    confidence = float(
        region["pitch_confidence"]
    )


    if duration >= SUSTAINED_NOTE_SECONDS:

        role = "sustained"

    elif duration <= PASSING_NOTE_SECONDS:

        role = "short/passing"

    else:

        role = "structural"


    if confidence >= HIGH_CONFIDENCE:

        confidence_level = "high"

    elif confidence >= MEDIUM_CONFIDENCE:

        confidence_level = "medium"

    else:

        confidence_level = "low"


    classified_regions.append({

        "note":
            region["note"],

        "pitch_class":
            region["pitch_class"],

        "start":
            region["start"],

        "end":
            region["end"],

        "duration":
            region["duration"],

        "median_frequency":
            region["median_frequency"],

        "pitch_confidence":
            region["pitch_confidence"],

        "role":
            role,

        "confidence":
            confidence_level,

    })


# ============================================================
# PITCH-CLASS STATISTICS
# ============================================================

pitch_duration = Counter()

pitch_count = Counter()


for region in classified_regions:

    pitch = region[
        "pitch_class"
    ]

    duration = float(
        region["duration"]
    )

    pitch_duration[pitch] += duration

    pitch_count[pitch] += 1


total_duration = sum(
    pitch_duration.values()
)


pitch_statistics = []


for pitch, duration in sorted(
    pitch_duration.items(),
    key=lambda x: x[1],
    reverse=True
):

    pitch_statistics.append({

        "pitch_class":
            pitch,

        "duration":
            round(
                duration,
                2
            ),

        "duration_share":
            round(
                duration
                / max(
                    total_duration,
                    0.001
                ),
                3
            ),

        "region_count":
            pitch_count[pitch],

    })


# ============================================================
# SUSTAINED BASS NOTES
# ============================================================

sustained_notes = [

    region

    for region
    in classified_regions

    if region["role"]
    == "sustained"

]


# ============================================================
# STRUCTURAL BASS NOTES
# ============================================================

structural_notes = [

    region

    for region
    in classified_regions

    if region["role"]
    in (
        "sustained",
        "structural"
    )

]


# ============================================================
# BASS MOVEMENT
# ============================================================
#
# Consecutive pitch classes are represented as:
#
# A -> B
# B -> D
# D -> A
#
# Repeated transitions are counted.
# ============================================================


transitions = Counter()


for index in range(
    len(root_progression) - 1
):

    current = root_progression[
        index
    ]

    next_note = root_progression[
        index + 1
    ]


    if current == next_note:

        continue


    transitions[
        f"{current}->{next_note}"
    ] += 1


transition_list = [

    {

        "movement":
            movement,

        "count":
            count,

    }

    for movement, count

    in transitions.most_common()

]


# ============================================================
# REPEATED SEQUENCES
# ============================================================

sequence_counts = Counter()


for index in range(
    len(root_progression) - 2
):

    sequence = tuple(
        root_progression[
            index:
            index + 3
        ]
    )


    sequence_counts[
        sequence
    ] += 1


repeated_sequences = []


for sequence, count in (
    sequence_counts
    .most_common()
):

    if count < 2:

        continue


    repeated_sequences.append({

        "sequence":
            list(sequence),

        "count":
            count,

    })


# ============================================================
# LOAD GUITAR HARMONY
# ============================================================

guitar_sections = []

guitar_available = False


if GUITAR_FILE.exists():

    with open(
        GUITAR_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        guitar_data = json.load(f)


    guitar_sections = (
        guitar_data.get(
            "sections",
            []
        )
    )

    guitar_available = bool(
        guitar_sections
    )


# ============================================================
# CROSS-INSTRUMENT SUPPORT
# ============================================================
#
# We only report whether bass notes occur inside guitar
# harmony sections.
#
# We do NOT force a chord based on bass.
# ============================================================

cross_instrument = []


if guitar_available:

    for section in guitar_sections:

        guitar_chord = section.get(
            "chord",
            "Unknown"
        )

        start = float(
            section["start"]
        )

        end = float(
            section["end"]
        )


        overlapping = [

            region

            for region
            in classified_regions

            if (
                region["start"] < end
                and
                region["end"] > start
            )

        ]


        bass_pitches = []

        for region in overlapping:

            pitch = region[
                "pitch_class"
            ]

            if pitch not in bass_pitches:

                bass_pitches.append(
                    pitch
                )


        guitar_root = (
            guitar_chord
            .replace(
                "m",
                ""
            )
        )


        root_support = [

            pitch

            for pitch
            in bass_pitches

            if pitch == guitar_root

        ]


        if root_support:

            evidence = (
                "supports"
            )

        elif bass_pitches:

            evidence = (
                "different_bass_motion"
            )

        else:

            evidence = (
                "no_bass_overlap"
            )


        cross_instrument.append({

            "start":
                start,

            "end":
                end,

            "guitar_chord":
                guitar_chord,

            "bass_pitch_classes":
                bass_pitches,

            "guitar_root_matches":
                root_support,

            "evidence":
                evidence,

        })


# ============================================================
# TIMELINE SECTIONS
# ============================================================
#
# Merge consecutive regions with the same pitch class.
# This gives a cleaner musical timeline.
# ============================================================

timeline_sections = []


for region in classified_regions:

    if not timeline_sections:

        timeline_sections.append({

            "start":
                region["start"],

            "end":
                region["end"],

            "pitch_class":
                region["pitch_class"],

            "notes":
                [region["note"]],

            "confidence":
                region["confidence"],

        })

        continue


    previous = (
        timeline_sections[-1]
    )


    same_pitch = (
        previous[
            "pitch_class"
        ]
        ==
        region[
            "pitch_class"
        ]
    )


    close_enough = (
        region["start"]
        - previous["end"]
        <= 0.15
    )


    if same_pitch and close_enough:

        previous["end"] = (
            region["end"]
        )

        previous[
            "notes"
        ].append(
            region["note"]
        )

    else:

        timeline_sections.append({

            "start":
                region["start"],

            "end":
                region["end"],

            "pitch_class":
                region["pitch_class"],

            "notes":
                [region["note"]],

            "confidence":
                region["confidence"],

        })


# ============================================================
# OUTPUT DATA
# ============================================================

result = {

    "instrument":
        "bass",

    "source":
        str(BASS_FILE),

    "activity":
        activity,

    "stable_note_region_count":
        len(regions),

    "unique_pitch_classes":
        unique_pitch_classes,

    "pitch_statistics":
        pitch_statistics,

    "sustained_note_count":
        len(
            sustained_notes
        ),

    "structural_note_count":
        len(
            structural_notes
        ),

    "bass_root_progression":
        root_progression,

    "common_bass_movements":
        transition_list[:20],

    "repeated_three_note_sequences":
        repeated_sequences[:20],

    "timeline":
        timeline_sections,

    "guitar_comparison":
        cross_instrument,

    "interpretation": {

        "bass_detected":
            activity >= 0.30,

        "activity_level":
            (
                "high"
                if activity >= 0.55
                else
                "medium"
                if activity >= 0.30
                else
                "low"
            ),

        "primary_pitch":
            (
                pitch_statistics[0][
                    "pitch_class"
                ]
                if pitch_statistics
                else None
            ),

        "note_role_warning":
            (
                "Bass notes describe bass movement. "
                "They are not automatically chord names."
            ),

    },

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
        result,
        f,
        indent=2,
        ensure_ascii=False
    )


# ============================================================
# TERMINAL REPORT
# ============================================================

print(
    "=" * 72
)

print(
    "BASS INTERPRETATION RESULT"
)

print(
    "=" * 72
)

print()

print(
    f"Bass detected: "
    f"{'YES' if activity >= 0.30 else 'WEAK'}"
)

print(
    f"Activity: "
    f"{activity:.1%}"
)

print()

print(
    "Pitch-class usage:"
)

for item in pitch_statistics:

    print(

        f"  {item['pitch_class']:2s}  "
        f"{item['duration']:7.2f}s  "
        f"{item['duration_share']:6.1%}  "
        f"{item['region_count']:3d} regions"

    )


print()

print(
    "Most common bass movements:"
)

for item in transition_list[:15]:

    print(

        f"  {item['movement']:8s} "
        f"{item['count']:3d} times"

    )


print()

print(
    "Repeated 3-note sequences:"
)

for item in repeated_sequences[:15]:

    sequence = " -> ".join(
        item["sequence"]
    )

    print(
        f"  {sequence:15s} "
        f"{item['count']} times"
    )


print()

print(
    "Sustained notes:"
)

print(
    f"  {len(sustained_notes)}"
)


print()

print(
    "Timeline sections:"
)

print(
    f"  {len(timeline_sections)}"
)


if guitar_available:

    print()

    print(
        "Guitar comparison:"
    )

    support_count = sum(

        1

        for item
        in cross_instrument

        if item["evidence"]
        == "supports"

    )

    different_count = sum(

        1

        for item
        in cross_instrument

        if item["evidence"]
        == "different_bass_motion"

    )

    print(
        f"  Guitar sections: "
        f"{len(guitar_sections)}"
    )

    print(
        f"  Bass supports guitar root: "
        f"{support_count}"
    )

    print(
        f"  Different bass motion: "
        f"{different_count}"
    )


print()

print(
    "First 20 bass timeline sections:"
)

for section in timeline_sections[:20]:

    print(

        f"  "
        f"{section['start']:7.2f}s - "
        f"{section['end']:7.2f}s  "
        f"{section['pitch_class']:2s}  "
        f"{section['confidence']}"

    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()