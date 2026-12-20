import json
from pathlib import Path


# ============================================================
# MUSIC1D - VOCAL MELODY REFINER
# ============================================================
#
# Purpose:
# Clean the raw F0-derived vocal note events.
#
# Input:
#   vocal_melody_analysis.json
#
# Output:
#   vocal_melody_refined.json
#
# Important:
# This is an estimated vocal melody, not a perfect
# musical transcription.
#
# ============================================================


INPUT_FILE = Path("vocal_melody_analysis.json")
OUTPUT_FILE = Path("vocal_melody_refined.json")


# ============================================================
# REFINEMENT SETTINGS
# ============================================================

# Notes shorter than this are considered unstable candidates.
MIN_NOTE_DURATION = 0.22

# Short middle notes in A -> B -> A patterns can be
# pitch-tracking fluctuations.
MAX_BRIDGE_DURATION = 0.30

# Large jumps are flagged, not automatically deleted.
MAX_REASONABLE_JUMP = 12


# ============================================================
# NOTE / MIDI HELPERS
# ============================================================

def note_to_midi(note):
    """
    Convert note such as C#4 or D4 into MIDI number.
    """

    names = {
        "C": 0,
        "C#": 1,
        "D": 2,
        "D#": 3,
        "E": 4,
        "F": 5,
        "F#": 6,
        "G": 7,
        "G#": 8,
        "A": 9,
        "A#": 10,
        "B": 11,
    }

    if not note or len(note) < 2:
        return None

    try:

        if len(note) >= 2 and note[1] == "#":
            pitch = note[:2]
            octave = int(note[2:])
        else:
            pitch = note[0]
            octave = int(note[1:])

        if pitch not in names:
            return None

        return (octave + 1) * 12 + names[pitch]

    except (ValueError, TypeError):
        return None


def midi_to_note(midi):
    """
    Convert MIDI number back into note name.
    """

    names = [
        "C",
        "C#",
        "D",
        "D#",
        "E",
        "F",
        "F#",
        "G",
        "G#",
        "A",
        "A#",
        "B",
    ]

    midi = int(round(midi))

    octave = (midi // 12) - 1
    pitch = names[midi % 12]

    return f"{pitch}{octave}"


# ============================================================
# LOAD RAW VOCAL NOTE EVENTS
# ============================================================

def extract_raw_note_events(data):
    """
    Extract note events from phrase_melody.

    The original vocal_melody_analysis.json stores the
    note events inside:

        phrase_melody
            -> phrase
                -> note_events

    Returns one chronological list.
    """

    raw_events = []

    phrases = data.get("phrase_melody", [])

    if not isinstance(phrases, list):
        return raw_events

    for phrase in phrases:

        if not isinstance(phrase, dict):
            continue

        note_events = phrase.get("note_events", [])

        if not isinstance(note_events, list):
            continue

        for event in note_events:

            if not isinstance(event, dict):
                continue

            if "note" not in event:
                continue

            if "start" not in event:
                continue

            if "end" not in event:
                continue

            try:

                start = float(event["start"])
                end = float(event["end"])

            except (ValueError, TypeError):
                continue

            if end <= start:
                continue

            raw_events.append({
                "note": event["note"],
                "start": start,
                "end": end,
                "duration": float(
                    event.get(
                        "duration",
                        end - start
                    )
                ),
                "median_frequency": event.get(
                    "median_frequency"
                ),
                "pitch_confidence": event.get(
                    "pitch_confidence"
                ),
            })

    raw_events.sort(
        key=lambda x: float(x["start"])
    )

    return raw_events


# ============================================================
# PASS 1 - REMOVE VERY SHORT EVENTS
# ============================================================

def clean_note_events(events):
    """
    Remove very short unstable note events.
    """

    if not events:
        return []

    cleaned = []

    for event in events:

        start = float(event["start"])
        end = float(event["end"])
        duration = end - start

        if duration < MIN_NOTE_DURATION:
            continue

        cleaned.append({
            "note": event["note"],
            "start": start,
            "end": end,
            "duration": duration,
            "median_frequency": event.get(
                "median_frequency"
            ),
            "pitch_confidence": event.get(
                "pitch_confidence"
            ),
        })

    return cleaned


# ============================================================
# PASS 2 - MERGE ADJACENT SAME NOTES
# ============================================================

def merge_adjacent_same_notes(events):
    """
    Merge neighboring events containing the same note.
    """

    if not events:
        return []

    merged = [
        events[0].copy()
    ]

    for event in events[1:]:

        previous = merged[-1]

        same_note = (
            previous["note"] ==
            event["note"]
        )

        gap = (
            event["start"] -
            previous["end"]
        )

        if same_note and gap <= 0.08:

            previous["end"] = event["end"]

            previous["duration"] = (
                previous["end"] -
                previous["start"]
            )

        else:

            merged.append(
                event.copy()
            )

    return merged


# ============================================================
# PASS 3 - REMOVE TINY A-B-A FLUCTUATIONS
# ============================================================

def remove_tiny_bridge_notes(events):
    """
    Remove a short middle note when:

        A -> B -> A

    and B is very short.

    Example:

        C#4 -> B3 -> C#4

    If B3 lasts only a tiny amount of time,
    it may be pitch-tracking instability.
    """

    if len(events) < 3:
        return events

    events = [
        event.copy()
        for event in events
    ]

    i = 1

    while i < len(events) - 1:

        previous = events[i - 1]
        current = events[i]
        following = events[i + 1]

        current_duration = (
            current["duration"]
        )

        same_outer_note = (
            previous["note"] ==
            following["note"]
        )

        different_middle_note = (
            previous["note"] !=
            current["note"]
        )

        short_middle_note = (
            current_duration <=
            MAX_BRIDGE_DURATION
        )

        if (
            same_outer_note
            and different_middle_note
            and short_middle_note
        ):

            previous["end"] = (
                following["start"]
            )

            previous["duration"] = (
                previous["end"] -
                previous["start"]
            )

            del events[i]

            continue

        i += 1

    return events


# ============================================================
# PASS 4 - FLAG LARGE PITCH JUMPS
# ============================================================

def flag_extreme_jumps(events):
    """
    Flag unusually large melodic jumps.

    We do NOT remove them automatically because
    real singers can make large melodic jumps.
    """

    if not events:
        return events

    events[0]["jump_semitones"] = 0
    events[0]["jump_flag"] = False

    for i in range(1, len(events)):

        previous = events[i - 1]
        current = events[i]

        previous_midi = note_to_midi(
            previous["note"]
        )

        current_midi = note_to_midi(
            current["note"]
        )

        if (
            previous_midi is None
            or current_midi is None
        ):

            current["jump_semitones"] = None
            current["jump_flag"] = False

            continue

        interval = abs(
            current_midi -
            previous_midi
        )

        current["jump_semitones"] = interval

        current["jump_flag"] = (
            interval >
            MAX_REASONABLE_JUMP
        )

    return events


# ============================================================
# MELODY MOVEMENTS
# ============================================================

def calculate_melody_movements(events):
    """
    Build note-to-note melodic movement timeline.
    """

    movements = []

    if len(events) < 2:
        return movements

    for i in range(1, len(events)):

        previous = events[i - 1]
        current = events[i]

        previous_midi = note_to_midi(
            previous["note"]
        )

        current_midi = note_to_midi(
            current["note"]
        )

        if (
            previous_midi is None
            or current_midi is None
        ):
            continue

        semitones = (
            current_midi -
            previous_midi
        )

        if semitones > 0:
            direction = "ascending"

        elif semitones < 0:
            direction = "descending"

        else:
            direction = "same"

        movements.append({
            "from": previous["note"],
            "to": current["note"],
            "semitones": semitones,
            "direction": direction,
            "start": previous["end"],
            "end": current["start"],
        })

    return movements


# ============================================================
# SUMMARY
# ============================================================

def summarize(events, movements):

    if not events:

        return {
            "refined_note_count": 0,
            "median_note": None,
            "pitch_min_note": None,
            "pitch_max_note": None,
            "ascending_movements": 0,
            "descending_movements": 0,
            "same_note_movements": 0,
            "large_jump_count": 0,
        }

    midi_values = []

    for event in events:

        midi = note_to_midi(
            event["note"]
        )

        if midi is not None:
            midi_values.append(midi)

    if midi_values:

        sorted_midi = sorted(
            midi_values
        )

        median_midi = sorted_midi[
            len(sorted_midi) // 2
        ]

        min_midi = min(
            midi_values
        )

        max_midi = max(
            midi_values
        )

        median_note = midi_to_note(
            median_midi
        )

        min_note = midi_to_note(
            min_midi
        )

        max_note = midi_to_note(
            max_midi
        )

    else:

        median_note = None
        min_note = None
        max_note = None

    ascending = sum(
        1
        for movement in movements
        if movement["direction"]
        == "ascending"
    )

    descending = sum(
        1
        for movement in movements
        if movement["direction"]
        == "descending"
    )

    same = sum(
        1
        for movement in movements
        if movement["direction"]
        == "same"
    )

    large_jumps = sum(
        1
        for event in events
        if event.get(
            "jump_flag",
            False
        )
    )

    return {
        "refined_note_count": len(events),
        "median_note": median_note,
        "pitch_min_note": min_note,
        "pitch_max_note": max_note,
        "ascending_movements": ascending,
        "descending_movements": descending,
        "same_note_movements": same,
        "large_jump_count": large_jumps,
    }


# ============================================================
# UNIQUE NOTES
# ============================================================

def get_unique_notes(events):

    unique_notes = []

    for event in events:

        note = event["note"]

        if note not in unique_notes:
            unique_notes.append(note)

    unique_notes.sort(
        key=lambda note: (
            note_to_midi(note)
            if note_to_midi(note)
            is not None
            else 999
        )
    )

    return unique_notes


# ============================================================
# CONFIDENCE
# ============================================================

def calculate_confidence(summary):

    voiced_ratio = float(
        summary.get(
            "voiced_ratio",
            0
        )
    )

    pitch_confidence = float(
        summary.get(
            "pitch_confidence",
            0
        )
    )

    if (
        voiced_ratio >= 0.40
        and pitch_confidence >= 0.80
    ):

        return "medium"

    if (
        voiced_ratio >= 0.20
        and pitch_confidence >= 0.75
    ):

        return "low"

    return "very_low"


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 60)
    print("MUSIC1D - VOCAL MELODY REFINER")
    print("=" * 60)

    # --------------------------------------------------------
    # Load original analysis
    # --------------------------------------------------------

    print()
    print("Loading:")
    print(INPUT_FILE)

    if not INPUT_FILE.exists():

        print()
        print("ERROR:")
        print(
            f"File not found: {INPUT_FILE}"
        )

        return

    with open(
        INPUT_FILE,
        "r",
        encoding="utf-8"
    ) as f:

        data = json.load(f)

    # --------------------------------------------------------
    # Extract note events
    # --------------------------------------------------------

    raw_events = extract_raw_note_events(
        data
    )

    print()
    print(
        "Raw note events :",
        len(raw_events)
    )

    if not raw_events:

        print()
        print(
            "ERROR: No note events were found."
        )

        print()
        print(
            "Expected note events inside:"
        )

        print(
            "phrase_melody -> note_events"
        )

        return

    # --------------------------------------------------------
    # PASS 1
    # --------------------------------------------------------

    events = clean_note_events(
        raw_events
    )

    print(
        "After duration filter :",
        len(events)
    )

    # --------------------------------------------------------
    # PASS 2
    # --------------------------------------------------------

    events = merge_adjacent_same_notes(
        events
    )

    print(
        "After same-note merge :",
        len(events)
    )

    # --------------------------------------------------------
    # PASS 3
    # --------------------------------------------------------

    events = remove_tiny_bridge_notes(
        events
    )

    events = merge_adjacent_same_notes(
        events
    )

    print(
        "After bridge cleanup  :",
        len(events)
    )

    # --------------------------------------------------------
    # PASS 4
    # --------------------------------------------------------

    events = flag_extreme_jumps(
        events
    )

    # --------------------------------------------------------
    # Melody movements
    # --------------------------------------------------------

    movements = calculate_melody_movements(
        events
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    original_summary = data.get(
        "summary",
        {}
    )

    summary = summarize(
        events,
        movements
    )

    confidence = calculate_confidence(
        original_summary
    )

    summary["voiced_ratio"] = float(
        original_summary.get(
            "voiced_ratio",
            0
        )
    )

    summary["pitch_confidence"] = float(
        original_summary.get(
            "pitch_confidence",
            0
        )
    )

    summary["overall_confidence"] = (
        confidence
    )

    # --------------------------------------------------------
    # Unique notes
    # --------------------------------------------------------

    unique_notes = get_unique_notes(
        events
    )

    # --------------------------------------------------------
    # Build final JSON
    # --------------------------------------------------------

    output = {

        "instrument": "vocals",

        "source": data.get(
            "source"
        ),

        "duration_seconds": data.get(
            "duration_seconds"
        ),

        "sample_rate": data.get(
            "sample_rate"
        ),

        "input_summary": original_summary,

        "refinement": {

            "min_note_duration":
                MIN_NOTE_DURATION,

            "max_bridge_duration":
                MAX_BRIDGE_DURATION,

            "max_reasonable_jump":
                MAX_REASONABLE_JUMP,

            "raw_note_events":
                len(raw_events),

            "refined_note_events":
                len(events),
        },

        "summary": summary,

        "unique_notes": unique_notes,

        "note_events": events,

        "melody": {

            "movement_count":
                len(movements),

            "movements":
                movements,
        },

        "warning": (
            "This is a refined F0-based vocal "
            "melody estimate. Short notes and "
            "unstable pitch detections are filtered, "
            "but vibrato, consonants, breath, effects, "
            "backing vocals, and overlapping voices "
            "can still affect note detection. "
            "Use the result as candidate melody "
            "evidence rather than a perfect musical "
            "transcription."
        ),
    }

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Console output
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("REFINED VOCAL MELODY SUMMARY")
    print("=" * 60)

    print(
        "Raw note events       :",
        len(raw_events)
    )

    print(
        "Refined note events   :",
        len(events)
    )

    print(
        "Median note           :",
        summary["median_note"]
    )

    print(
        "Pitch range           :",
        f"{summary['pitch_min_note']} "
        f"-> "
        f"{summary['pitch_max_note']}"
    )

    print(
        "Ascending movements   :",
        summary["ascending_movements"]
    )

    print(
        "Descending movements  :",
        summary["descending_movements"]
    )

    print(
        "Large jumps flagged   :",
        summary["large_jump_count"]
    )

    print(
        "Overall confidence    :",
        confidence
    )

    print()
    print("Unique refined notes:")

    if unique_notes:
        print(
            " -> ".join(
                unique_notes
            )
        )
    else:
        print("(none)")

    print()
    print("FIRST 30 REFINED NOTE EVENTS:")
    print()

    for i, event in enumerate(
        events[:30],
        start=1
    ):

        flag = ""

        if event.get(
            "jump_flag",
            False
        ):

            flag = (
                "  [LARGE JUMP]"
            )

        print(
            f"{i:03d} "
            f"{event['start']:7.2f} -> "
            f"{event['end']:7.2f} "
            f"{event['note']:4s} "
            f"duration="
            f"{event['duration']:.2f}s"
            f"{flag}"
        )

    print()
    print("Output:")
    print(OUTPUT_FILE)

    print()
    print("=" * 60)
    print(
        "VOCAL MELODY REFINEMENT COMPLETE"
    )
    print("=" * 60)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":
    main()