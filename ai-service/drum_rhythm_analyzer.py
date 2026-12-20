import json
from pathlib import Path


# ============================================================
# MUSIC1D - DRUM RHYTHM ANALYZER
# ============================================================

INPUT_FILE = Path("drum_analysis.json")
OUTPUT_FILE = Path("drum_rhythm_analysis.json")

BEATS_PER_BAR = 4

# Events this close together are considered one physical hit.
HIT_GROUP_WINDOW = 0.055

# Maximum distance from a beat for assigning a hit to it.
BEAT_ASSIGNMENT_WINDOW = 0.18

MIN_BAR_EVENTS = 2


# ============================================================
# LOAD
# ============================================================

with open(
    INPUT_FILE,
    "r",
    encoding="utf-8"
) as f:

    data = json.load(f)


print()
print("=" * 72)
print("MUSIC1D - DRUM RHYTHM ANALYZER")
print("=" * 72)
print()


# ============================================================
# BPM / BEATS
# ============================================================

tempo = float(
    data["tempo"]["estimated_bpm"]
)

beat_times = [
    float(x)
    for x in data["beat_times"]
]


print(
    f"Detected BPM: {tempo:.2f}"
)

print(
    f"Beat positions: {len(beat_times)}"
)


# ============================================================
# READ EVENTS
# ============================================================

EVENT_TYPE_MAP = {

    "kick_like":
        "kick-like",

    "snare_like":
        "snare-like",

    "hi_hat_cymbal_like":
        "hi-hat/cymbal-like",

}


raw_events = []


for json_key, event_type in EVENT_TYPE_MAP.items():

    for event in data["events"].get(
        json_key,
        []
    ):

        raw_events.append({

            "time":
                float(event["time"]),

            "type":
                event_type,

            "strength":
                float(
                    event.get(
                        "signal_strength",
                        0
                    )
                ),

        })


raw_events.sort(
    key=lambda x: x["time"]
)


print(
    f"Raw event candidates: {len(raw_events)}"
)


# ============================================================
# GROUP NEAR-SIMULTANEOUS EVENTS
# ============================================================

hit_groups = []


for event in raw_events:

    if not hit_groups:

        hit_groups.append({

            "start":
                event["time"],

            "end":
                event["time"],

            "events":
                [event],

        })

        continue


    previous = hit_groups[-1]


    if (
        event["time"]
        - previous["end"]
        <= HIT_GROUP_WINDOW
    ):

        previous["end"] = event["time"]

        previous["events"].append(
            event
        )

    else:

        hit_groups.append({

            "start":
                event["time"],

            "end":
                event["time"],

            "events":
                [event],

        })


# ============================================================
# CLEAN HIT GROUPS
# ============================================================

hits = []


for group in hit_groups:

    center_time = (
        group["start"]
        + group["end"]
    ) / 2


    types = set()

    strengths = {}


    for event in group["events"]:

        event_type = event["type"]

        types.add(
            event_type
        )

        strengths[event_type] = max(

            strengths.get(
                event_type,
                0
            ),

            event["strength"]

        )


    hits.append({

        "time":
            round(
                center_time,
                3
            ),

        "types":
            sorted(
                types
            ),

        "strengths":
            {
                key:
                    round(
                        value,
                        3
                    )

                for key, value
                in strengths.items()
            },

        "event_count":
            len(
                group["events"]
            ),

    })


print(
    f"Grouped drum hits: {len(hits)}"
)


# ============================================================
# ASSIGN HITS TO BEATS
# ============================================================

beat_records = []


for beat_index, beat_time in enumerate(
    beat_times
):

    nearby_hits = []


    for hit in hits:

        distance = abs(
            hit["time"]
            - beat_time
        )


        if (
            distance
            <= BEAT_ASSIGNMENT_WINDOW
        ):

            nearby_hits.append(
                (
                    distance,
                    hit
                )
            )


    # Keep the closest physical hit to this beat.
    nearby_hits.sort(
        key=lambda x: x[0]
    )


    record = {

        "beat":
            beat_index + 1,

        "time":
            round(
                beat_time,
                3
            ),

        "position":
            (
                beat_index
                % BEATS_PER_BAR
            ) + 1,

        "has_hit":
            bool(
                nearby_hits
            ),

        "kick":
            False,

        "snare":
            False,

        "hat":
            False,

        "hit_time":
            None,

        "offset":
            None,

    }


    if nearby_hits:

        distance, hit = nearby_hits[0]


        record["hit_time"] = (
            hit["time"]
        )

        record["offset"] = round(
            hit["time"]
            - beat_time,
            3
        )


        record["kick"] = (
            "kick-like"
            in hit["types"]
        )

        record["snare"] = (
            "snare-like"
            in hit["types"]
        )

        record["hat"] = (
            "hi-hat/cymbal-like"
            in hit["types"]
        )


    beat_records.append(
        record
    )


# ============================================================
# CREATE BARS
# ============================================================

bars = []


for start_index in range(
    0,
    len(beat_records),
    BEATS_PER_BAR
):

    bar_beats = beat_records[
        start_index:
        start_index
        + BEATS_PER_BAR
    ]


    if not bar_beats:

        continue


    event_count = sum(
        beat["has_hit"]
        for beat in bar_beats
    )

    kick_count = sum(
        beat["kick"]
        for beat in bar_beats
    )

    snare_count = sum(
        beat["snare"]
        for beat in bar_beats
    )

    hat_count = sum(
        beat["hat"]
        for beat in bar_beats
    )


    bars.append({

        "bar":
            len(bars) + 1,

        "start":
            bar_beats[0]["time"],

        "end":
            bar_beats[-1]["time"],

        "events":
            event_count,

        "kick_count":
            kick_count,

        "snare_count":
            snare_count,

        "hat_count":
            hat_count,

        "beat_pattern":
            [
                {

                    "beat":
                        beat["position"],

                    "kick":
                        beat["kick"],

                    "snare":
                        beat["snare"],

                    "hat":
                        beat["hat"],

                    "hit":
                        beat["has_hit"],

                }

                for beat in bar_beats
            ],

    })


# ============================================================
# PATTERN
# ============================================================

def make_pattern(bar):

    symbols = []


    for beat in bar["beat_pattern"]:

        kick = beat["kick"]
        snare = beat["snare"]
        hat = beat["hat"]


        if kick and snare and hat:

            symbol = "X"

        elif kick and snare:

            symbol = "B"

        elif kick and hat:

            symbol = "K"

        elif snare and hat:

            symbol = "S"

        elif kick:

            symbol = "K"

        elif snare:

            symbol = "S"

        elif hat:

            symbol = "H"

        else:

            symbol = "."


        symbols.append(
            symbol
        )


    return " ".join(
        symbols
    )


for bar in bars:

    bar["pattern"] = make_pattern(
        bar
    )


# ============================================================
# RHYTHMIC REGIONS
# ============================================================

rhythmic_regions = []

current = None


for bar in bars:

    if (
        bar["events"]
        >= MIN_BAR_EVENTS
    ):

        if current is None:

            current = {

                "start":
                    bar["start"],

                "end":
                    bar["end"],

                "bars":
                    [bar["bar"]],

            }

        else:

            current["end"] = (
                bar["end"]
            )

            current["bars"].append(
                bar["bar"]
            )

    else:

        if current is not None:

            rhythmic_regions.append(
                current
            )

            current = None


if current is not None:

    rhythmic_regions.append(
        current
    )


# ============================================================
# STATISTICS
# ============================================================

active_beats = sum(
    beat["has_hit"]
    for beat in beat_records
)

kick_beats = sum(
    beat["kick"]
    for beat in beat_records
)

snare_beats = sum(
    beat["snare"]
    for beat in beat_records
)

hat_beats = sum(
    beat["hat"]
    for beat in beat_records
)


beat_hit_ratio = (
    active_beats
    / max(
        len(beat_records),
        1
    )
)


# ============================================================
# PATTERN FREQUENCY
# ============================================================

pattern_counts = {}


for bar in bars:

    pattern = bar["pattern"]

    pattern_counts[pattern] = (
        pattern_counts.get(
            pattern,
            0
        )
        + 1
    )


sorted_patterns = sorted(
    pattern_counts.items(),
    key=lambda x: x[1],
    reverse=True
)


# ============================================================
# SAVE
# ============================================================

result = {

    "instrument":
        "drums",

    "source":
        str(INPUT_FILE),

    "tempo_bpm":
        round(
            tempo,
            2
        ),

    "beats_per_bar":
        BEATS_PER_BAR,

    "beat_count":
        len(
            beat_records
        ),

    "grouped_hit_count":
        len(hits),

    "rhythm_statistics": {

        "active_beats":
            active_beats,

        "beat_hit_ratio":
            round(
                beat_hit_ratio,
                3
            ),

        "kick_beats":
            kick_beats,

        "snare_beats":
            snare_beats,

        "hat_beats":
            hat_beats,

    },

    "bars":
        bars,

    "repeating_patterns":
        [
            {

                "pattern":
                    pattern,

                "bars":
                    count,

            }

            for pattern, count
            in sorted_patterns
        ],

    "rhythmic_regions":
        rhythmic_regions,

    "warning":
        (
            "Drum rhythm is estimated from frequency-band "
            "events aligned to the detected beat grid. "
            "It should be presented as rhythmic evidence, "
            "not as perfect drum transcription."
        ),

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        result,
        f,
        indent=2
    )


# ============================================================
# OUTPUT
# ============================================================

print()
print("=" * 72)
print("DRUM RHYTHM ANALYSIS RESULT")
print("=" * 72)
print()

print(
    f"BPM: {tempo:.2f}"
)

print(
    f"Beats: {len(beat_records)}"
)

print(
    f"Grouped hits: {len(hits)}"
)

print(
    f"Active beats: {active_beats}"
)

print(
    f"Beat hit ratio: {beat_hit_ratio:.2%}"
)

print()

print(
    "Beat-aligned candidates:"
)

print(
    f"Kick beats: {kick_beats}"
)

print(
    f"Snare beats: {snare_beats}"
)

print(
    f"Hat beats: {hat_beats}"
)

print()

print(
    f"Rhythmic regions: "
    f"{len(rhythmic_regions)}"
)

print()

print(
    "Most common 4-beat patterns:"
)

for pattern, count in sorted_patterns[:15]:

    print(
        f"{pattern:12s} "
        f"{count:4d} bars"
    )

print()

print(
    "First rhythmic bars:"
)

for bar in bars[:30]:

    print(

        f"Bar {bar['bar']:3d}  "
        f"{bar['start']:7.2f}s - "
        f"{bar['end']:7.2f}s  "
        f"{bar['pattern']}"

    )

print()

print(
    "First rhythmic regions:"
)

for region in rhythmic_regions[:20]:

    print(

        f"{region['start']:7.2f}s - "
        f"{region['end']:7.2f}s  "
        f"bars={len(region['bars'])}"

    )

print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()