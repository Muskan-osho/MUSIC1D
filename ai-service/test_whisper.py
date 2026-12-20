import whisper


# ============================================================
# MUSIC1D - WHISPER VOCAL TEST
# ============================================================

AUDIO_FILE = "separated/htdemucs/test-song/vocals.wav"


print()
print("=" * 60)
print("MUSIC1D - WHISPER VOCAL TEST")
print("=" * 60)
print()

print("Loading Whisper model: small")
print("CPU mode")
print()

model = whisper.load_model("small")


print("Transcribing vocals...")
print()

result = model.transcribe(
    AUDIO_FILE,
    language="hi",
    task="transcribe",
    fp16=False,
    verbose=False
)


print()
print("=" * 60)
print("TRANSCRIPTION")
print("=" * 60)
print()

for index, segment in enumerate(
    result["segments"],
    start=1
):

    start = segment["start"]
    end = segment["end"]
    text = segment["text"].strip()

    print(
        f"{index:03d} "
        f"[{start:8.2f} - {end:8.2f}] "
        f"{text}"
    )


print()
print("=" * 60)
print("WHISPER TEST COMPLETE")
print("=" * 60)
print()
