import whisper


AUDIO_FILE = "separated/htdemucs/test-song/vocals.wav"


print()
print("=" * 60)
print("MUSIC1D - WHISPER TIMESTAMP TEST")
print("=" * 60)

print()
print("Loading Whisper Small model...")

model = whisper.load_model("small")

print("Model loaded.")
print()
print("Transcribing vocals...")
print("Please wait...")
print()

result = model.transcribe(
    AUDIO_FILE,
    language="hi",
    task="transcribe",
    fp16=False,
    word_timestamps=True
)

print()
print("=" * 60)
print("WHISPER SEGMENTS")
print("=" * 60)

for number, segment in enumerate(
    result["segments"],
    start=1
):

    start = segment["start"]
    end = segment["end"]
    text = segment["text"].strip()

    print()
    print(
        f"{number:02d}. "
        f"{start:7.2f}s -> "
        f"{end:7.2f}s"
    )

    print(
        f"    {text}"
    )

print()
print("=" * 60)
print(
    f"Total segments: "
    f"{len(result['segments'])}"
)
print("=" * 60)