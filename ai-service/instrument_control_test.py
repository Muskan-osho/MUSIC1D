import torch
import librosa
import numpy as np

from transformers import (
    AutoFeatureExtractor,
    AutoModelForAudioClassification,
)


# ============================================================
# MUSIC1D - INSTRUMENT CLASSIFIER CONTROL TEST
# ============================================================

MODEL_NAME = "Bhaveen/Musical-Instrument-Classification"

BASE_DIR = "separated/htdemucs_6s/test-song"

STEMS = [
    "guitar.wav",
    "vocals.wav",
    "other.wav",
    "piano.wav",
]

SAMPLE_RATE = 16000

REGIONS = [
    (192.03, 193.50),
    (193.50, 195.00),
    (195.00, 196.50),
    (196.50, 198.00),
    (198.00, 198.54),
]

TOP_K = 5


# ============================================================
# LOAD MODEL
# ============================================================

print("=" * 80)
print("MUSIC1D - INSTRUMENT CLASSIFIER CONTROL TEST")
print("=" * 80)

print()
print("Loading model...")

feature_extractor = AutoFeatureExtractor.from_pretrained(
    MODEL_NAME
)

model = AutoModelForAudioClassification.from_pretrained(
    MODEL_NAME
)

model.eval()

id2label = model.config.id2label

print("Model loaded successfully.")


# ============================================================
# CLASSIFY AUDIO
# ============================================================

def classify_audio(audio):

    peak = np.max(
        np.abs(audio)
    )

    if peak > 0:
        audio = audio / peak

    inputs = feature_extractor(
        audio,
        sampling_rate=SAMPLE_RATE,
        return_tensors="pt",
    )

    with torch.no_grad():

        outputs = model(
            **inputs
        )

    probabilities = torch.softmax(
        outputs.logits,
        dim=-1,
    )[0]

    top_probabilities, top_indices = torch.topk(
        probabilities,
        k=min(
            TOP_K,
            len(probabilities),
        ),
    )

    results = []

    for probability, index in zip(
        top_probabilities,
        top_indices,
    ):

        label = id2label[
            int(index)
        ]

        results.append(
            (
                label,
                float(probability),
            )
        )

    return results


# ============================================================
# RUN ONE STEM
# ============================================================

def analyze_stem(stem):

    audio_file = (
        f"{BASE_DIR}/{stem}"
    )

    print()
    print()
    print("=" * 80)
    print(f"STEM: {stem}")
    print("=" * 80)

    violin_scores = []

    for start_time, end_time in REGIONS:

        duration = (
            end_time - start_time
        )

        audio, sr = librosa.load(
            audio_file,
            sr=SAMPLE_RATE,
            mono=True,
            offset=start_time,
            duration=duration,
        )

        results = classify_audio(
            audio
        )

        print()
        print(
            f"{start_time:.2f}s -> "
            f"{end_time:.2f}s"
        )

        for rank, (
            label,
            confidence,
        ) in enumerate(
            results,
            start=1,
        ):

            print(
                f"{rank}. "
                f"{label:<25}"
                f"{confidence * 100:6.2f}%"
            )

            if "violin" in label.lower():

                violin_scores.append(
                    confidence
                )

    return violin_scores


# ============================================================
# RUN CONTROL TEST
# ============================================================

all_violin_scores = {}


for stem in STEMS:

    scores = analyze_stem(
        stem
    )

    all_violin_scores[stem] = scores


# ============================================================
# VIOLIN COMPARISON
# ============================================================

print()
print()
print("=" * 80)
print("VIOLIN CONTROL COMPARISON")
print("=" * 80)

print()

print(
    f"{'STEM':<20}"
    f"{'AVG VIOLIN':>15}"
    f"{'MAX VIOLIN':>15}"
    f"{'WINDOWS':>12}"
)

print("-" * 80)


for stem, scores in all_violin_scores.items():

    if scores:

        average = float(
            np.mean(scores)
        )

        maximum = float(
            np.max(scores)
        )

        windows = len(scores)

        print(
            f"{stem:<20}"
            f"{average * 100:>14.2f}%"
            f"{maximum * 100:>14.2f}%"
            f"{windows:>12}"
        )

    else:

        print(
            f"{stem:<20}"
            f"{'NOT TOP-5':>15}"
            f"{'-':>15}"
            f"{'0':>12}"
        )


# ============================================================
# INTERPRETATION
# ============================================================

print()
print("=" * 80)
print("CONTROL TEST COMPLETE")
print("=" * 80)

print()
print(
    "Compare the violin score of guitar.wav against"
)

print(
    "vocals.wav, other.wav, and piano.wav."
)

print()
print(
    "If violin is consistently much stronger in"
)

print(
    "guitar.wav, this supports the violin hypothesis."
)

print()
print(
    "If all stems receive similar violin scores,"
)

print(
    "the classifier is likely biased for this audio."
)

print()
print("=" * 80)