import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - MELODIC PHRASE ANALYZER V2
# ============================================================

AUDIO_FILE = Path(
    "separated/htdemucs_6s/test-song/guitar.wav"
)

START_TIME = 192.03
END_TIME = 198.54

SAMPLE_RATE = 16000
HOP_LENGTH = 256
FRAME_LENGTH = 2048

MIN_FREQUENCY = librosa.note_to_hz("C4")
MAX_FREQUENCY = librosa.note_to_hz("C7")

MIN_NOTE_DURATION = 0.18


# ============================================================
# NOTE NAMES
# ============================================================

NOTE_NAMES = [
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


# ============================================================
# FREQUENCY → NOTE
# ============================================================

def frequency_to_note(frequency):

    if frequency <= 0:
        return None, None

    midi = 69 + 12 * np.log2(frequency / 440.0)

    midi_note = int(round(midi))

    note_name = NOTE_NAMES[midi_note % 12]

    octave = (midi_note // 12) - 1

    return f"{note_name}{octave}", midi


# ============================================================
# LOAD AUDIO
# ============================================================

def load_audio():

    print("=" * 80)
    print("MUSIC1D - MELODIC PHRASE ANALYZER V2")
    print("=" * 80)

    print()
    print("Audio:")
    print(AUDIO_FILE)

    print()
    print("Phrase:")
    print(
        f"{START_TIME:.2f}s -> "
        f"{END_TIME:.2f}s"
    )

    print()
    print("Loading audio...")

    y, sr = librosa.load(
        AUDIO_FILE,
        sr=SAMPLE_RATE,
        mono=True,
        offset=START_TIME,
        duration=END_TIME - START_TIME,
    )

    print(f"Sample rate: {sr}")
    print(f"Duration: {len(y) / sr:.2f}s")

    return y, sr


# ============================================================
# PITCH TRACKING
# ============================================================

def track_pitch(y, sr):

    print()
    print("Running pitch tracking...")

    f0, voiced_flag, voiced_prob = librosa.pyin(
        y,
        fmin=MIN_FREQUENCY,
        fmax=MAX_FREQUENCY,
        sr=sr,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )

    # Explicit safety filter.
    f0[
        (f0 < MIN_FREQUENCY)
        | (f0 > MAX_FREQUENCY)
    ] = np.nan

    return f0


# ============================================================
# CONVERT TO NOTE SEQUENCE
# ============================================================

def convert_to_notes(f0):

    notes = []

    for frequency in f0:

        if np.isnan(frequency):

            notes.append(None)

        else:

            note, midi = frequency_to_note(
                float(frequency)
            )

            notes.append(note)

    return notes


# ============================================================
# REMOVE VERY SHORT EVENTS
# ============================================================

def build_note_segments(notes, sr):

    segments = []

    current_note = None
    start_frame = None

    for index, note in enumerate(notes):

        if note != current_note:

            if current_note is not None:

                start_time = (
                    start_frame
                    * HOP_LENGTH
                    / sr
                    + START_TIME
                )

                end_time = (
                    index
                    * HOP_LENGTH
                    / sr
                    + START_TIME
                )

                duration = end_time - start_time

                if duration >= MIN_NOTE_DURATION:

                    segments.append(
                        {
                            "note": current_note,
                            "start": start_time,
                            "end": end_time,
                            "duration": duration,
                        }
                    )

            current_note = note
            start_frame = index

    return segments


# ============================================================
# MERGE NEARBY SAME NOTES
# ============================================================

def merge_same_notes(segments):

    if not segments:

        return []

    merged = [segments[0].copy()]

    for segment in segments[1:]:

        previous = merged[-1]

        gap = segment["start"] - previous["end"]

        if (
            segment["note"]
            == previous["note"]
            and gap <= 0.12
        ):

            previous["end"] = segment["end"]

            previous["duration"] = (
                previous["end"]
                - previous["start"]
            )

        else:

            merged.append(
                segment.copy()
            )

    return merged


# ============================================================
# FILTER VERY SHORT NOTES AGAIN
# ============================================================

def filter_segments(segments):

    return [
        segment
        for segment in segments
        if segment["duration"]
        >= MIN_NOTE_DURATION
    ]


# ============================================================
# MAIN
# ============================================================

def main():

    y, sr = load_audio()

    f0 = track_pitch(
        y,
        sr
    )

    notes = convert_to_notes(
        f0
    )

    segments = build_note_segments(
        notes,
        sr
    )

    segments = merge_same_notes(
        segments
    )

    segments = filter_segments(
        segments
    )

    valid_f0 = f0[
        ~np.isnan(f0)
    ]

    print()
    print("=" * 80)
    print("MELODIC PHRASE RESULTS")
    print("=" * 80)

    if len(valid_f0) == 0:

        print(
            "No reliable pitched material found."
        )

        return

    voiced_ratio = (
        len(valid_f0)
        / len(f0)
    )

    median_f0 = float(
        np.median(valid_f0)
    )

    min_f0 = float(
        np.min(valid_f0)
    )

    max_f0 = float(
        np.max(valid_f0)
    )

    median_note, _ = frequency_to_note(
        median_f0
    )

    print(
        f"Voiced ratio: "
        f"{voiced_ratio * 100:.1f}%"
    )

    print(
        f"Median F0: "
        f"{median_f0:.2f} Hz"
    )

    print(
        f"Frequency range: "
        f"{min_f0:.2f} - "
        f"{max_f0:.2f} Hz"
    )

    print(
        f"Median note: "
        f"{median_note}"
    )

    print()
    print("-" * 80)
    print("NOTE SEQUENCE")
    print("-" * 80)

    for segment in segments:

        print(
            f"{segment['start']:8.2f}s -> "
            f"{segment['end']:8.2f}s   "
            f"{segment['note']:5s}   "
            f"{segment['duration']:5.2f}s"
        )

    unique_notes = []

    for segment in segments:

        note = segment["note"]

        if note not in unique_notes:

            unique_notes.append(note)

    print()
    print("=" * 80)
    print("MELODY SUMMARY")
    print("=" * 80)

    print(
        "Notes:",
        " -> ".join(unique_notes)
    )

    print(
        f"Note events: "
        f"{len(segments)}"
    )

    if len(valid_f0) > 1:

        pitch_variation = float(
            np.std(
                12
                * np.log2(
                    valid_f0
                    / median_f0
                )
            )
        )

        print(
            f"Pitch variation: "
            f"{pitch_variation:.2f} semitones"
        )

    print()
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()