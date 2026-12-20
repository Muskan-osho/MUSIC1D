import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - MELODIC INSTRUMENT CANDIDATE ANALYZER
# ============================================================

AUDIO_FILE = Path(
    "separated/htdemucs_6s/test-song/guitar.wav"
)

START_TIME = 192.03
END_TIME = 205.64

SAMPLE_RATE = 16000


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
# FREQUENCY → MUSICAL NOTE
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
# MAIN ANALYSIS
# ============================================================

def main():

    print("=" * 80)
    print("MUSIC1D - MELODIC INSTRUMENT CANDIDATE ANALYZER")
    print("=" * 80)

    print()
    print("Audio:")
    print(AUDIO_FILE)

    print()
    print("Candidate region:")
    print(f"{START_TIME:.2f}s -> {END_TIME:.2f}s")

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
    print(f"Samples: {len(y)}")
    print(f"Duration: {len(y) / sr:.2f}s")

    # --------------------------------------------------------
    # Pitch tracking
    # --------------------------------------------------------

    print()
    print("Running pitch tracking...")

    f0, voiced_flag, voiced_prob = librosa.pyin(
        y,
        fmin=librosa.note_to_hz("C4"),
        fmax=librosa.note_to_hz("C7"),
        sr=sr,
        frame_length=2048,
        hop_length=256,
    )

    valid_f0 = f0[
        (~np.isnan(f0)) &
        (f0 >= librosa.note_to_hz("C4"))
    ]

    if len(valid_f0) == 0:
        print()
        print("No reliable pitched material detected.")
        return

    # --------------------------------------------------------
    # Basic pitch statistics
    # --------------------------------------------------------

    median_f0 = float(np.median(valid_f0))
    min_f0 = float(np.min(valid_f0))
    max_f0 = float(np.max(valid_f0))

    voiced_ratio = float(
        np.sum(~np.isnan(f0)) / len(f0)
    )

    print()
    print("=" * 80)
    print("PITCH ANALYSIS")
    print("=" * 80)

    print(f"Voiced ratio: {voiced_ratio * 100:.1f}%")
    print(f"Median F0:    {median_f0:.2f} Hz")
    print(f"Minimum F0:   {min_f0:.2f} Hz")
    print(f"Maximum F0:   {max_f0:.2f} Hz")

    median_note, _ = frequency_to_note(median_f0)

    print(f"Median note:  {median_note}")

    # --------------------------------------------------------
    # Convert pitch frames to notes
    # --------------------------------------------------------

    print()
    print("=" * 80)
    print("DETECTED NOTE MOVEMENT")
    print("=" * 80)

    notes = []

    MIN_MELODY_FREQUENCY = librosa.note_to_hz("C4")

    for frequency in f0:

        if np.isnan(frequency) or frequency < MIN_MELODY_FREQUENCY:
          notes.append(None)
          continue

        note_name, _ = frequency_to_note(float(frequency))
        notes.append(note_name)

    # --------------------------------------------------------
    # Compress consecutive identical notes
    # --------------------------------------------------------

    note_segments = []

    current_note = None
    start_frame = None

    for index, note in enumerate(notes):

        if note != current_note:

            if current_note is not None:

                start_time = (
                    start_frame * 256 / sr
                ) + START_TIME

                end_time = (
                    index * 256 / sr
                ) + START_TIME

                duration = end_time - start_time

                if duration >= 0.12:
                    note_segments.append(
                        (
                            current_note,
                            start_time,
                            end_time,
                            duration,
                        )
                    )

            current_note = note
            start_frame = index

    # --------------------------------------------------------
    # Print note segments
    # --------------------------------------------------------

    for note, start, end, duration in note_segments:

        print(
            f"{start:8.2f}s -> "
            f"{end:8.2f}s   "
            f"{note:5s}   "
            f"{duration:5.2f}s"
        )

    # --------------------------------------------------------
    # Unique notes
    # --------------------------------------------------------

    unique_notes = []

    for note, _, _, _ in note_segments:

        if note not in unique_notes:
            unique_notes.append(note)

    print()
    print("=" * 80)
    print("MELODY SUMMARY")
    print("=" * 80)

    print(
        "Unique notes:",
        ", ".join(unique_notes)
    )

    print(
        f"Note segments: {len(note_segments)}"
    )

    print(
        f"Voiced frames: {np.sum(~np.isnan(f0))}"
    )

    # --------------------------------------------------------
    # Pitch stability
    # --------------------------------------------------------

    if len(valid_f0) > 1:

        pitch_std = float(
            np.std(
                12 * np.log2(
                    valid_f0 / median_f0
                )
            )
        )

        print(
            f"Pitch variation: {pitch_std:.2f} semitones"
        )

    print()
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()