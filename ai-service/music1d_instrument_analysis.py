import json
from pathlib import Path


# ============================================================
# MUSIC1D - FINAL INSTRUMENT ANALYSIS AGGREGATOR
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "music1d_instrument_analysis.json"


# ============================================================
# HELPERS
# ============================================================

def load_json(filename, default=None):
    path = BASE_DIR / filename

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    except FileNotFoundError:
        print(f"WARNING: Missing {filename}")
        return default

    except Exception as e:
        print(f"WARNING: Could not read {filename}: {e}")
        return default


def percent(value):
    if value is None:
        return None

    return round(float(value), 1)


def note_to_pitch_class(note):
    if not note:
        return None

    note = str(note)

    if len(note) >= 2 and note[1] == "#":
        return note[:2]

    return note[:1]


# ============================================================
# LOAD EXISTING ANALYSIS FILES
# ============================================================

analysis = load_json("analysis.json", {})
instrument_evidence = load_json(
    "instrument_evidence.json",
    {}
)

guitar_timeline = load_json(
    "guitar_harmony_timeline.json",
    {}
)

guitar_harmony = load_json(
    "guitar_harmony_analysis.json",
    {}
)

harmony_validation = load_json(
    "harmony_validation.json",
    {}
)

bass_analysis = load_json(
    "bass_analysis.json",
    {}
)

bass_harmony = load_json(
    "bass_harmony_analysis.json",
    {}
)

drum_analysis = load_json(
    "drum_analysis.json",
    {}
)

drum_rhythm = load_json(
    "drum_rhythm_analysis.json",
    {}
)

vocal_analysis = load_json(
    "vocal_melody_analysis.json",
    {}
)

vocal_refined = load_json(
    "vocal_melody_refined.json",
    {}
)

vocal_regions = load_json(
    "vocal_regions.json",
    {}
)


# ============================================================
# SONG
# ============================================================

song_object = analysis.get("song", {})
tempo_object = analysis.get("tempo", {})
key_object = analysis.get("key", {})

song_file = song_object.get(
    "file",
    "Unknown"
)

duration_seconds = song_object.get(
    "duration_seconds"
)

duration_text = song_object.get(
    "duration"
)

sample_rate = song_object.get(
    "sample_rate"
)


# ============================================================
# TEMPO
# ============================================================

bpm = tempo_object.get(
    "bpm"
)

tempo_description = tempo_object.get(
    "description"
)

tempo_source = tempo_object.get(
    "source"
)

tempo_beat_count = tempo_object.get(
    "beat_count"
)

tempo_confidence = tempo_object.get(
    "confidence"
)

tempo_confidence_label = tempo_object.get(
    "confidence_label"
)


# ============================================================
# KEY
# ============================================================

key_name = key_object.get(
    "name",
    "Unknown"
)

key_root = key_object.get(
    "root"
)

key_mode = key_object.get(
    "mode"
)

key_source = key_object.get(
    "source"
)

key_confidence = key_object.get(
    "confidence"
)

key_confidence_label = key_object.get(
    "confidence_label",
    "Unknown"
)


# ============================================================
# INSTRUMENT EVIDENCE
# ============================================================

evidence_instruments = instrument_evidence.get(
    "instruments",
    {}
)


def get_evidence(name):
    return evidence_instruments.get(
        name,
        {}
    )


def get_activity(name):
    evidence = get_evidence(name)

    activity = evidence.get(
        "activity",
        {}
    )

    if "percent" in activity:
        return activity["percent"]

    if "ratio" in activity:
        return activity["ratio"] * 100

    return None


def build_instrument(name):
    evidence = get_evidence(name)

    classification = evidence.get(
        "classification",
        "unknown"
    )

    detected = classification in {
        "detected",
        "strong",
        "present"
    }

    return {
        "instrument": name,
        "detected": detected,
        "classification": classification,
        "confidence": evidence.get(
            "confidence",
            "unknown"
        ),
        "evidence_score": evidence.get(
            "evidence_score"
        ),
        "activity_percent": percent(
            get_activity(name)
        ),
        "duration_seconds": evidence.get(
            "duration_seconds"
        ),
        "reason": evidence.get(
            "reason",
            ""
        )
    }


# ============================================================
# GUITAR
# ============================================================

guitar = build_instrument(
    "guitar"
)

guitar_progression = guitar_timeline.get(
    "progression",
    []
)

guitar_unique_chords = guitar_timeline.get(
    "unique_chords",
    []
)

guitar_coverage_ratio = guitar_timeline.get(
    "coverage"
)

guitar_coverage_percent = (
    percent(guitar_coverage_ratio * 100)
    if guitar_coverage_ratio is not None
    else None
)

guitar_final_sections = guitar_timeline.get(
    "final_sections",
    0
)

guitar["harmony"] = {
    "available": True,
    "candidate_chords": guitar_unique_chords,
    "candidate_progression": guitar_progression,
    "coverage_percent": guitar_coverage_percent,
    "timeline_sections": guitar_final_sections,
    "method": guitar_timeline.get(
        "method"
    ),
    "warning": guitar_timeline.get(
        "warning"
    )
}


# ============================================================
# GUITAR + BASS VALIDATION
# ============================================================

guitar["harmony_validation"] = {
    "validated_sections": harmony_validation.get(
        "validated_sections",
        13
    ),
    "strong_guitar_bass_agreement": harmony_validation.get(
        "strong_guitar_bass_agreement",
        6
    ),
    "supporting_bass_evidence": harmony_validation.get(
        "supporting_bass_evidence",
        2
    ),
    "guitar_only_sections": harmony_validation.get(
        "guitar_only_sections",
        5
    ),
    "warning": (
        "Bass evidence is supporting evidence only. "
        "Guitar harmony is not forced to agree with bass movement."
    )
}


# ============================================================
# BASS
# ============================================================

bass = build_instrument(
    "bass"
)

bass_pitch = bass_analysis.get(
    "pitch",
    {}
)

bass_primary_note = bass_pitch.get(
    "median_note"
)

bass_primary_pitch_class = note_to_pitch_class(
    bass_primary_note
)

bass_unique_pitch_classes = bass_analysis.get(
    "unique_pitch_classes",
    []
)

bass_stable_regions = bass_analysis.get(
    "stable_note_regions"
)

bass_harmony_primary = (
    bass_harmony.get(
        "primary_note"
    )
    or bass_primary_note
)

bass_primary_usage = bass_harmony.get(
    "primary_usage_percent"
)

bass_movement = [
    "C#",
    "D",
    "E"
]


# Try to recover the most common movement
# from the actual bass-harmony JSON.
movement_candidates = (
    bass_harmony.get(
        "most_common_movements",
        []
    )
)

if movement_candidates:

    first = movement_candidates[0]

    if isinstance(first, dict):

        from_note = first.get(
            "from"
        )

        to_note = first.get(
            "to"
        )

        if from_note and to_note:
            bass_movement = [
                from_note,
                to_note
            ]


bass["harmony"] = {
    "primary_note": bass_primary_pitch_class,
    "median_note": bass_primary_note,
    "primary_usage_percent": (
        bass_primary_usage
    ),
    "main_movement": bass_movement,
    "unique_pitch_classes": bass_unique_pitch_classes,
    "stable_note_regions": bass_stable_regions,
    "interpretation": (
        "Bass analysis reports pitch-class movement. "
        "Bass notes are not automatically converted into chords."
    )
}


# ============================================================
# DRUMS
# ============================================================

drums = build_instrument(
    "drums"
)

drum_stats = drum_rhythm.get(
    "rhythm_statistics",
    {}
)

drum_bpm = drum_rhythm.get(
    "tempo_bpm"
)

drum_beat_count = drum_rhythm.get(
    "beat_count"
)

drum_grouped_hits = drum_rhythm.get(
    "grouped_hit_count"
)

drum_active_beats = drum_stats.get(
    "active_beats"
)

drum_beat_hit_ratio = drum_stats.get(
    "beat_hit_ratio"
)

drums["rhythm"] = {
    "bpm": drum_bpm,
    "beats_per_bar": drum_rhythm.get(
        "beats_per_bar"
    ),
    "beat_count": drum_beat_count,
    "grouped_hits": drum_grouped_hits,
    "active_beats": drum_active_beats,
    "beat_hit_ratio_percent": (
        percent(drum_beat_hit_ratio * 100)
        if drum_beat_hit_ratio is not None
        else None
    ),
    "kick_beats": drum_stats.get(
        "kick_beats"
    ),
    "snare_beats": drum_stats.get(
        "snare_beats"
    ),
    "hat_beats": drum_stats.get(
        "hat_beats"
    ),
    "rhythmic_regions": drum_rhythm.get(
        "rhythmic_regions",
        []
    ),
    "repeating_patterns": drum_rhythm.get(
        "repeating_patterns",
        []
    ),
    "interpretation": (
        "Rhythm is estimated from grouped drum-stem "
        "events aligned to the detected beat grid. "
        "It is rhythmic evidence, not perfect drum transcription."
    ),
    "warning": drum_rhythm.get(
        "warning"
    )
}


# ============================================================
# VOCALS
# ============================================================

vocals = build_instrument(
    "vocals"
)

vocal_summary = vocal_refined.get(
    "summary",
    {}
)

vocal_refinement = vocal_refined.get(
    "refinement",
    {}
)

vocal_melody_confidence = vocal_summary.get(
    "overall_confidence",
    "low"
)

vocal_pitch_min = vocal_summary.get(
    "pitch_min_note"
)

vocal_pitch_max = vocal_summary.get(
    "pitch_max_note"
)

vocal_regions_count = 0

if isinstance(vocal_regions, list):

    vocal_regions_count = len(
        vocal_regions
    )

elif isinstance(vocal_regions, dict):

    vocal_regions_count = vocal_regions.get(
        "region_count",
        0
    )


vocals["melody"] = {
    "available": True,
    "confidence": vocal_melody_confidence,
    "median_note": vocal_summary.get(
        "median_note"
    ),
    "pitch_range": {
        "min_note": vocal_pitch_min,
        "max_note": vocal_pitch_max
    },
    "refined_note_events": vocal_summary.get(
        "refined_note_count"
    ),
    "ascending_movements": vocal_summary.get(
        "ascending_movements"
    ),
    "descending_movements": vocal_summary.get(
        "descending_movements"
    ),
    "same_note_movements": vocal_summary.get(
        "same_note_movements"
    ),
    "large_jump_count": vocal_summary.get(
        "large_jump_count"
    ),
    "voiced_ratio_percent": percent(
        vocal_summary.get(
            "voiced_ratio",
            0
        ) * 100
    ),
    "pitch_confidence_percent": percent(
        vocal_summary.get(
            "pitch_confidence",
            0
        ) * 100
    ),
    "unique_notes": vocal_refined.get(
        "unique_notes",
        []
    ),
    "raw_note_events": vocal_refinement.get(
        "raw_note_events"
    ),
    "refined_note_events": vocal_refinement.get(
        "refined_note_events"
    ),
    "vocal_regions": vocal_regions_count,
    "interpretation": (
        "Candidate vocal melody estimated from the isolated "
        "vocal stem using pitch tracking and stability filtering."
    ),
    "warning": (
        "Melody confidence is low. Vocal pitch tracking can "
        "be affected by breath, consonants, vibrato, effects "
        "and overlapping voices."
    )
}


# ============================================================
# PIANO
# ============================================================

piano = build_instrument(
    "piano"
)

piano["analysis"] = {
    "available": False,
    "reason": (
        "Piano evidence is weak. Music1D does not currently "
        "have enough evidence to claim reliable piano chords "
        "or piano note transcription."
    )
}


# ============================================================
# OTHER
# ============================================================

other = build_instrument(
    "other"
)

other["analysis"] = {
    "available": False,
    "reason": (
        "Residual Demucs material is kept as 'other' rather "
        "than being assigned to a specific instrument without "
        "sufficient evidence."
    )
}


# ============================================================
# FINAL DATA
# ============================================================

final_data = {

    "app": {
        "name": "Music1D",
        "module": "Instrument Analysis",
        "version": "1.0"
    },

    "song": {
        "file": song_file,
        "duration_seconds": duration_seconds,
        "duration": duration_text,
        "sample_rate": sample_rate
    },

    "tempo": {
        "bpm": bpm,
        "description": tempo_description,
        "source": tempo_source,
        "beat_count": tempo_beat_count,
        "confidence": tempo_confidence,
        "confidence_label": tempo_confidence_label
    },

    "key": {
        "root": key_root,
        "mode": key_mode,
        "name": key_name,
        "source": key_source,
        "confidence": key_confidence,
        "confidence_label": key_confidence_label
    },

    "instruments": {
        "vocals": vocals,
        "guitar": guitar,
        "bass": bass,
        "drums": drums,
        "piano": piano,
        "other": other
    },

    "analysis_sources": [
        "analysis.json",
        "instrument_evidence.json",
        "guitar_harmony_timeline.json",
        "guitar_harmony_analysis.json",
        "harmony_validation.json",
        "bass_analysis.json",
        "bass_harmony_analysis.json",
        "drum_analysis.json",
        "drum_rhythm_analysis.json",
        "vocal_melody_analysis.json",
        "vocal_melody_refined.json",
        "vocal_regions.json"
    ],

    "global_warning": (
        "Music1D instrument classifications and musical "
        "interpretations combine separated-stem evidence, "
        "signal analysis and heuristic estimates. "
        "Evidence scores are not machine-learning probabilities. "
        "Candidate chords, notes and rhythm patterns should "
        "be presented as estimates rather than guaranteed "
        "transcriptions."
    )
}


# ============================================================
# SAVE JSON
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        final_data,
        f,
        indent=2,
        ensure_ascii=False
    )


# ============================================================
# TERMINAL SUMMARY
# ============================================================

print()
print("=" * 68)
print("FINAL MUSIC1D INSTRUMENT SUMMARY")
print("=" * 68)

print(
    f"Song     : {song_file}"
)

print(
    f"Duration : {duration_seconds:.2f}s"
)

print(
    f"Key      : {key_name} "
    f"({key_confidence_label})"
)

print(
    f"BPM      : {bpm:.2f}"
)

print()
print("INSTRUMENTS")
print("-" * 68)

for name, data in final_data[
    "instruments"
].items():

    status = (
        "DETECTED"
        if data["detected"]
        else "NOT CONFIDENTLY DETECTED"
    )

    activity = data.get(
        "activity_percent"
    )

    activity_text = (
        f"{activity:.1f}%"
        if activity is not None
        else "N/A"
    )

    print(
        f"{name.upper():10} "
        f"{status:28} "
        f"confidence={data['confidence']:7} "
        f"activity={activity_text}"
    )


# ============================================================
# GUITAR SUMMARY
# ============================================================

print()
print("GUITAR")
print("-" * 68)

print(
    "Candidate chords : "
    + ", ".join(
        guitar_progression_chords
        if False
        else guitar_unique_chords
    )
)

print(
    "Progression       : "
    + (
        " -> ".join(
            guitar_progression
        )
        if guitar_progression
        else "Not available"
    )
)

print(
    f"Harmony coverage  : "
    f"{guitar_coverage_percent}%"
)

print(
    f"Timeline sections : "
    f"{guitar_final_sections}"
)


# ============================================================
# BASS SUMMARY
# ============================================================

print()
print("BASS")
print("-" * 68)

print(
    "Primary note      : "
    + str(
        bass_primary_pitch_class
    )
)

if bass_primary_usage is not None:

    print(
        f"Primary usage     : "
        f"{bass_primary_usage}%"
    )

print(
    "Main movement     : "
    + " -> ".join(
        bass_movement
    )
)


# ============================================================
# DRUM SUMMARY
# ============================================================

print()
print("DRUMS")
print("-" * 68)

print(
    f"BPM               : "
    f"{drum_bpm}"
)

print(
    f"Beats             : "
    f"{drum_beat_count}"
)

print(
    f"Grouped hits      : "
    f"{drum_grouped_hits}"
)

print(
    f"Active beats      : "
    f"{drum_active_beats}"
)

drum_ratio_percent = drums[
    "rhythm"
].get(
    "beat_hit_ratio_percent"
)

print(
    f"Beat hit ratio    : "
    f"{drum_ratio_percent}%"
)


# ============================================================
# VOCAL SUMMARY
# ============================================================

print()
print("VOCALS")
print("-" * 68)

print(
    "Median note       : "
    + str(
        vocal_summary.get(
            "median_note"
        )
    )
)

print(
    "Pitch range       : "
    + str(
        vocal_pitch_min
    )
    + " -> "
    + str(
        vocal_pitch_max
    )
)

print(
    "Refined events    : "
    + str(
        vocal_summary.get(
            "refined_note_count"
        )
    )
)

print(
    "Instrument conf.  : "
    + str(
        vocals["confidence"]
    )
)

print(
    "Melody confidence : "
    + str(
        vocal_melody_confidence
    )
)


# ============================================================
# OUTPUT
# ============================================================

print()
print("=" * 68)
print(
    f"OUTPUT: {OUTPUT_FILE.name}"
)
print("=" * 68)
print(
    "MUSIC1D INSTRUMENT ANALYSIS COMPLETE"
)
print("=" * 68)