import librosa
import numpy as np


AUDIO_FILE = "separated/htdemucs_6s/test-song/other.wav"

REGIONS = [
    (98.41, 112.76),
    (167.04, 180.65),
    (192.03, 205.64),
]


def analyze_region(y, sr, start, end):
    start_sample = int(start * sr)
    end_sample = int(end * sr)

    x = y[start_sample:end_sample]

    rms = np.sqrt(np.mean(x ** 2))

    f0, voiced_flag, voiced_prob = librosa.pyin(
        x,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
        sr=sr,
        frame_length=1024,
        hop_length=256,
    )

    valid_f0 = f0[~np.isnan(f0)]

    if len(valid_f0) > 0:
        voiced_ratio = len(valid_f0) / len(f0)
        median_f0 = np.median(valid_f0)
        min_f0 = np.min(valid_f0)
        max_f0 = np.max(valid_f0)
    else:
        voiced_ratio = 0
        median_f0 = 0
        min_f0 = 0
        max_f0 = 0

    S = np.abs(
        librosa.stft(
            x,
            n_fft=2048,
            hop_length=256,
        )
    )

    centroid = np.mean(
        librosa.feature.spectral_centroid(
            S=S,
            sr=sr,
        )
    )

    bandwidth = np.mean(
        librosa.feature.spectral_bandwidth(
            S=S,
            sr=sr,
        )
    )

    rolloff = np.mean(
        librosa.feature.spectral_rolloff(
            S=S,
            sr=sr,
            roll_percent=0.85,
        )
    )

    return {
        "start": start,
        "end": end,
        "duration": end - start,
        "rms": rms,
        "voiced_ratio": voiced_ratio,
        "median_f0": median_f0,
        "min_f0": min_f0,
        "max_f0": max_f0,
        "centroid": centroid,
        "bandwidth": bandwidth,
        "rolloff": rolloff,
    }


def main():

    print("=" * 80)
    print("MUSIC1D - OTHER STEM REGION ANALYSIS")
    print("=" * 80)

    print("Loading audio...")

    y, sr = librosa.load(
        AUDIO_FILE,
        sr=16000,
        mono=True,
    )

    print(f"Sample rate: {sr}")
    print(f"Audio duration: {len(y) / sr:.2f}s")

    print("=" * 80)

    for number, (start, end) in enumerate(REGIONS, 1):

        print()
        print(f"REGION {number}")
        print("-" * 80)

        result = analyze_region(
            y,
            sr,
            start,
            end,
        )

        print(
            f"Time:            "
            f"{result['start']:.2f}s -> {result['end']:.2f}s"
        )

        print(
            f"Duration:        "
            f"{result['duration']:.2f}s"
        )

        print(
            f"RMS:             "
            f"{result['rms']:.6f}"
        )

        print(
            f"Voiced ratio:    "
            f"{result['voiced_ratio'] * 100:.1f}%"
        )

        print(
            f"Median F0:       "
            f"{result['median_f0']:.2f} Hz"
        )

        print(
            f"F0 range:        "
            f"{result['min_f0']:.2f} - "
            f"{result['max_f0']:.2f} Hz"
        )

        print(
            f"Spectral centroid:"
            f" {result['centroid']:.2f} Hz"
        )

        print(
            f"Bandwidth:       "
            f"{result['bandwidth']:.2f} Hz"
        )

        print(
            f"Rolloff:         "
            f"{result['rolloff']:.2f} Hz"
        )

    print()
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()