import whisper

model = whisper.load_model("base")
result = model.transcribe(
    "whisper_test_30s.wav",
    language="hi",
    word_timestamps=True,
    fp16=False,
    condition_on_previous_text=False,
)

print("Detected segments:", len(result["segments"]))
for segment in result["segments"]:
    print(f"{segment['start']:.2f}-{segment['end']:.2f}s: {segment['text']}")
    for word in segment.get("words", []):
        print(f"  {word['start']:.2f}-{word['end']:.2f}s  {word['word']}")
