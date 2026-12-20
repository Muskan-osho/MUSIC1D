import librosa
import numpy as np
import torch
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification


MODEL_NAME = "Bhaveen/Musical-Instrument-Classification"

AUDIO_FILE = "separated/htdemucs_6s/test-song/guitar.wav"

REGIONS = [
    (192.03, 195.50),
    (195.50, 199.00),
    (199.00, 202.50),
    (202.50, 205.64),
]


print("=" * 80)
print("MUSIC1D - INSTRUMENT CLASSIFIER")
print("=" * 80)

print("Loading model...")
print(MODEL_NAME)

feature_extractor = AutoFeatureExtractor.from_pretrained(
    MODEL_NAME
)

model = AutoModelForAudioClassification.from_pretrained(
    MODEL_NAME
)

model.eval()

print("Model loaded successfully.")

print("=" * 80)

print("Loading audio...")

audio, sample_rate = librosa.load(
    AUDIO_FILE,
    sr=16000,
    mono=True,
)

print(f"Sample rate: {sample_rate}")
print(f"Duration: {len(audio) / sample_rate:.2f}s")

print("=" * 80)


def classify_region(start, end):

    start_sample = int(start * sample_rate)
    end_sample = int(end * sample_rate)

    segment = audio[start_sample:end_sample]

    inputs = feature_extractor(
        segment,
        sampling_rate=16000,
        return_tensors="pt",
    )

    with torch.no_grad():
        outputs = model(**inputs)

    probabilities = torch.softmax(
        outputs.logits,
        dim=-1,
    )[0]

    top_values, top_indices = torch.topk(
        probabilities,
        k=min(5, len(probabilities)),
    )

    print()
    print(f"REGION: {start:.2f}s -> {end:.2f}s")
    print("-" * 80)

    for probability, index in zip(
        top_values,
        top_indices,
    ):

        label = model.config.id2label[
            int(index)
        ]

        confidence = float(probability) * 100

        print(
            f"{label:25s} "
            f"{confidence:6.2f}%"
        )


for start, end in REGIONS:

    classify_region(
        start,
        end,
    )


print()
print("=" * 80)
print("CLASSIFICATION COMPLETE")
print("=" * 80)