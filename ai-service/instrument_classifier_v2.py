import torch
import librosa
import numpy as np

from transformers import (
    AutoFeatureExtractor,
    AutoModelForAudioClassification,
)


# ============================================================
# MUSIC1D - INSTRUMENT CLASSIFIER V2
# ============================================================
#
# Purpose:
# Test instrument predictions across several short windows
# of the same melodic phrase.
#
# This is an EXPERIMENT.
# It does NOT confirm an instrument by itself.
# ============================================================


MODEL_NAME = "Bhaveen/Musical-Instrument-Classification"

AUDIO_FILE = (
    "separated/htdemucs_6s/test-song/guitar.wav"
)

SAMPLE_RATE = 16000


# ============================================================
# TEST WINDOWS
# ============================================================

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
print("MUSIC1D - INSTRUMENT CLASSIFIER V2")
print("=" * 80)

print()
print("Loading model:")
print(MODEL_NAME)

feature_extractor = AutoFeatureExtractor.from_pretrained(
    MODEL_NAME
)

model = AutoModelForAudioClassification.from_pretrained(
    MODEL_NAME
)

model.eval()

print()
print("Model loaded successfully.")


# ============================================================
# CLASS LABELS
# ============================================================

id2label = model.config.id2label


# ============================================================
# CLASSIFY ONE REGION
# ============================================================

def classify_region(start_time, end_time):

    duration = end_time - start_time

    print()
    print("-" * 80)

    print(
        f"Region: "
        f"{start_time:.2f}s -> "
        f"{end_time:.2f}s"
    )

    print(
        f"Duration: "
        f"{duration:.2f}s"
    )

    print("-" * 80)

    # --------------------------------------------------------
    # LOAD AUDIO
    # --------------------------------------------------------

    audio, sr = librosa.load(
        AUDIO_FILE,
        sr=SAMPLE_RATE,
        mono=True,
        offset=start_time,
        duration=duration,
    )

    if len(audio) == 0:

        print("No audio loaded.")

        return []

    # --------------------------------------------------------
    # NORMALIZE
    # --------------------------------------------------------

    peak = np.max(
        np.abs(audio)
    )

    if peak > 0:

        audio = audio / peak

    # --------------------------------------------------------
    # FEATURE EXTRACTION
    # --------------------------------------------------------

    inputs = feature_extractor(
        audio,
        sampling_rate=SAMPLE_RATE,
        return_tensors="pt",
    )

    # --------------------------------------------------------
    # MODEL
    # --------------------------------------------------------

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

        confidence = float(
            probability
        )

        results.append(
            {
                "label": label,
                "confidence": confidence,
            }
        )

    # --------------------------------------------------------
    # PRINT RESULTS
    # --------------------------------------------------------

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(
            f"{rank}. "
            f"{result['label']:<25}"
            f"{result['confidence'] * 100:6.2f}%"
        )

    return results


# ============================================================
# RUN ALL REGIONS
# ============================================================

all_results = []


for start_time, end_time in REGIONS:

    results = classify_region(
        start_time,
        end_time,
    )

    all_results.append(
        {
            "start": start_time,
            "end": end_time,
            "results": results,
        }
    )


# ============================================================
# SUMMARY
# ============================================================

print()
print()
print("=" * 80)
print("CROSS-WINDOW INSTRUMENT SUMMARY")
print("=" * 80)


# Store confidence for every instrument.
instrument_scores = {}


for region in all_results:

    for result in region["results"]:

        label = result["label"]
        confidence = result["confidence"]

        if label not in instrument_scores:

            instrument_scores[label] = []

        instrument_scores[label].append(
            confidence
        )


# ------------------------------------------------------------
# Calculate average and consistency
# ------------------------------------------------------------

summary = []


for label, scores in instrument_scores.items():

    average = float(
        np.mean(scores)
    )

    maximum = float(
        np.max(scores)
    )

    appearances = len(scores)

    consistency = (
        appearances
        / len(REGIONS)
    )

    summary.append(
        {
            "label": label,
            "average": average,
            "maximum": maximum,
            "appearances": appearances,
            "consistency": consistency,
        }
    )


# Sort primarily by average confidence.
summary.sort(
    key=lambda item: item["average"],
    reverse=True,
)


# ============================================================
# PRINT SUMMARY
# ============================================================

print()

print(
    f"{'Instrument':<25}"
    f"{'Average':>12}"
    f"{'Maximum':>12}"
    f"{'Windows':>10}"
    f"{'Consistency':>14}"
)

print("-" * 80)


for item in summary:

    print(
        f"{item['label']:<25}"
        f"{item['average'] * 100:>11.2f}%"
        f"{item['maximum'] * 100:>11.2f}%"
        f"{item['appearances']:>10}"
        f"{item['consistency'] * 100:>13.1f}%"
    )


# ============================================================
# VIOLIN FOCUS
# ============================================================

print()
print("=" * 80)
print("VIOLIN FOCUS")
print("=" * 80)

violin_entries = []

for region in all_results:

    for result in region["results"]:

        label = result["label"].lower()

        if "violin" in label:

            violin_entries.append(
                {
                    "start": region["start"],
                    "end": region["end"],
                    "confidence": result["confidence"],
                }
            )


if violin_entries:

    print()

    for entry in violin_entries:

        print(
            f"{entry['start']:.2f}s -> "
            f"{entry['end']:.2f}s   "
            f"Violin: "
            f"{entry['confidence'] * 100:.2f}%"
        )

    violin_scores = [
        entry["confidence"]
        for entry in violin_entries
    ]

    print()

    print(
        f"Average violin score: "
        f"{np.mean(violin_scores) * 100:.2f}%"
    )

    print(
        f"Maximum violin score: "
        f"{np.max(violin_scores) * 100:.2f}%"
    )

    print(
        f"Detected in "
        f"{len(violin_entries)} "
        f"of {len(REGIONS)} test windows."
    )

else:

    print()
    print(
        "Violin did not appear in the top results."
    )


# ============================================================
# IMPORTANT INTERPRETATION
# ============================================================

print()
print("=" * 80)
print("INTERPRETATION")
print("=" * 80)

print()
print(
    "This experiment measures consistency across"
)

print(
    "multiple short windows."
)

print()
print(
    "A high score alone does NOT prove the instrument."
)

print(
    "Consistent predictions across several windows"
)

print(
    "provide stronger evidence than one prediction."
)

print()
print("=" * 80)
print("ANALYSIS COMPLETE")
print("=" * 80)