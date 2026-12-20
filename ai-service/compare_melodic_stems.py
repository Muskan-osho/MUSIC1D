import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - MELODIC STEM COMPARISON
# ============================================================

BASE_DIR = Path("separated/htdemucs_6s/test-song")

STEMS = [
    "vocals.wav",
    "guitar.wav",
    "bass.wav",
    "drums.wav",
    "piano.wav",
    "other.wav",
]

START_TIME = 192.03
END_TIME = 198.54

SAMPLE_RATE = 16000
HOP_LENGTH = 256
FRAME_LENGTH = 2048

MIN_FREQUENCY = librosa.note_to_hz("C4")
MAX_FREQUENCY = librosa.note_to_hz("C7")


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
# FREQUENCY -> NOTE
# ============================================================

def frequency_to_note(frequency):

    if frequency <= 0:
        return None

    midi = 69 + 12 * np.log2(frequency / 440.0)

    midi_note = int(round(midi))

    note_name = NOTE_NAMES[midi_note % 12]

    octave = (midi_note // 12) - 1

    return f"{note_name}{octave}"


# ============================================================
# ANALYZE ONE STEM
# ============================================================

def analyze_stem(stem_name):

    audio_file = BASE_DIR / stem_name

    print()
    print("-" * 80)
    print(f"Analyzing: {stem_name}")
    print("-" * 80)

    if not audio_file.exists():

        print("FILE NOT FOUND")

        return None

    y, sr = librosa.load(
        audio_file,
        sr=SAMPLE_RATE,
        mono=True,
        offset=START_TIME,
        duration=END_TIME - START_TIME,
    )

    # --------------------------------------------------------
    # RMS ENERGY
    # --------------------------------------------------------

    rms = librosa.feature.rms(
        y=y,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )[0]

    mean_rms = float(np.mean(rms))

    # --------------------------------------------------------
    # PITCH TRACKING
    # --------------------------------------------------------

    f0, voiced_flag, voiced_prob = librosa.pyin(
        y,
        fmin=MIN_FREQUENCY,
        fmax=MAX_FREQUENCY,
        sr=sr,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )

    # Safety filter
    valid_mask = (
        (~np.isnan(f0))
        & (f0 >= MIN_FREQUENCY)
        & (f0 <= MAX_FREQUENCY)
    )

    valid_f0 = f0[valid_mask]

    # --------------------------------------------------------
    # RESULTS
    # --------------------------------------------------------

    if len(valid_f0) == 0:

        print("No reliable pitched material.")

        return {
            "stem": stem_name,
            "rms": mean_rms,
            "voiced_ratio": 0,
            "median_f0": None,
            "median_note": None,
            "min_f0": None,
            "max_f0": None,
        }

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

    median_note = frequency_to_note(
        median_f0
    )

    # --------------------------------------------------------
    # PITCH VARIATION
    # --------------------------------------------------------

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

    else:

        pitch_variation = 0.0

    # --------------------------------------------------------
    # MOST COMMON NOTES
    # --------------------------------------------------------

    notes = []

    for frequency in valid_f0:

        note = frequency_to_note(
            float(frequency)
        )

        if note is not None:

            notes.append(note)

    note_counts = {}

    for note in notes:

        note_counts[note] = (
            note_counts.get(note, 0)
            + 1
        )

    top_notes = sorted(
        note_counts.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:8]

    # --------------------------------------------------------
    # PRINT
    # --------------------------------------------------------

    print(
        f"Mean RMS:          {mean_rms:.6f}"
    )

    print(
        f"Voiced ratio:      "
        f"{voiced_ratio * 100:.1f}%"
    )

    print(
        f"Median F0:         "
        f"{median_f0:.2f} Hz"
    )

    print(
        f"Frequency range:   "
        f"{min_f0:.2f} - {max_f0:.2f} Hz"
    )

    print(
        f"Median note:       "
        f"{median_note}"
    )

    print(
        f"Pitch variation:   "
        f"{pitch_variation:.2f} semitones"
    )

    print(
        "Top notes:         ",
        ", ".join(
            f"{note} ({count})"
            for note, count in top_notes
        )
    )

    return {
        "stem": stem_name,
        "rms": mean_rms,
        "voiced_ratio": voiced_ratio,
        "median_f0": median_f0,
        "median_note": median_note,
        "min_f0": min_f0,
        "max_f0": max_f0,
        "pitch_variation": pitch_variation,
        "top_notes": top_notes,
    }


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 80)
    print("MUSIC1D - MELODIC STEM COMPARISON")
    print("=" * 80)

    print()
    print(
        f"Phrase: "
        f"{START_TIME:.2f}s -> {END_TIME:.2f}s"
    )

    print(
        f"Duration: "
        f"{END_TIME - START_TIME:.2f}s"
    )

    results = []

    for stem in STEMS:

        result = analyze_stem(
            stem
        )

        if result is not None:

            results.append(result)

    # ========================================================
    # COMPARISON TABLE
    # ========================================================

    print()
    print()
    print("=" * 80)
    print("STEM COMPARISON")
    print("=" * 80)

    print()

    print(
        f"{'STEM':<15}"
        f"{'RMS':>12}"
        f"{'VOICED':>10}"
        f"{'MED F0':>12}"
        f"{'NOTE':>8}"
        f"{'VAR':>10}"
    )

    print("-" * 80)

    for result in results:

        median_f0 = result["median_f0"]

        if median_f0 is None:

            f0_text = "N/A"
            note_text = "N/A"
            voiced_text = "0.0%"

        else:

            f0_text = f"{median_f0:.1f}"
            note_text = result["median_note"]
            voiced_text = (
                f"{result['voiced_ratio'] * 100:.1f}%"
            )

        print(
            f"{result['stem']:<15}"
            f"{result['rms']:>12.6f}"
            f"{voiced_text:>10}"
            f"{f0_text:>12}"
            f"{note_text:>8}"
            f"{result.get('pitch_variation', 0):>10.2f}"
        )

    # ========================================================
    # MELODIC CANDIDATE RANKING
    # ========================================================

    print()
    print("=" * 80)
    print("MELODIC CANDIDATE RANKING")
    print("=" * 80)

    # A simple research-oriented score.
    #
    # This is NOT an instrument classification.
    # It only measures how strongly a stem contains
    # stable pitched material in this region.

    ranked = []

    for result in results:

        voiced = result["voiced_ratio"]

        variation = result.get(
            "pitch_variation",
            99.0,
        )

        rms = result["rms"]

        # Stable pitch gets a higher score.
        stability = max(
            0.0,
            1.0 - (variation / 12.0)
        )

        score = (
            voiced * 0.60
            + stability * 0.25
            + min(rms * 5.0, 1.0) * 0.15
        )

        ranked.append(
            (
                result["stem"],
                score,
                voiced,
                variation,
            )
        )

    ranked.sort(
        key=lambda item: item[1],
        reverse=True,
    )

    print()

    for index, item in enumerate(
        ranked,
        start=1,
    ):

        stem, score, voiced, variation = item

        print(
            f"{index}. "
            f"{stem:<15}"
            f"score={score:.3f}   "
            f"voiced={voiced * 100:.1f}%   "
            f"variation={variation:.2f} semitones"
        )

    print()
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    main()