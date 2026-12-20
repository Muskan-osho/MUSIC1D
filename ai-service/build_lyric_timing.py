import json
from pathlib import Path

LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")
BEAT_FILE = Path("beat_grid.json")
VOCAL_FILE = Path("vocal_regions.json")
OUTPUT_FILE = Path("lyrics_timed_v2.json")

MIN_LINE_DURATION = 0.70
MAX_LINE_DURATION = 6.00
BEAT_SNAP_LIMIT = 0.30

with open(LYRICS_FILE, "r", encoding="utf-8") as f:
    lyrics = [
        line.strip()
        for line in f.readlines()
        if line.strip()
    ]

with open(BEAT_FILE, "r", encoding="utf-8") as f:
    beat_data = json.load(f)

beats = [item["time"] for item in beat_data["beats"]]

with open(VOCAL_FILE, "r", encoding="utf-8") as f:
    regions = json.load(f)

regions = sorted(
    regions,
    key=lambda r: r["start"]
)

clean_regions = []

for region in regions:
    start = float(region["start"])
    end = float(region["end"])

    if end <= start:
        continue

    if not clean_regions:
        clean_regions.append({
            "start": start,
            "end": end
        })
        continue

    previous = clean_regions[-1]

    if start <= previous["end"]:
        previous["end"] = max(
            previous["end"],
            end
        )
    else:
        clean_regions.append({
            "start": start,
            "end": end
        })

regions = clean_regions

if not lyrics:
    raise ValueError("No lyrics were found.")

if not beats:
    raise ValueError("No beats were found.")

if not regions:
    raise ValueError("No vocal regions were found.")


def nearest_beat(time):
    return min(
        beats,
        key=lambda beat: abs(beat - time)
    )


def snap_to_beat(time):
    beat = nearest_beat(time)

    if abs(beat - time) <= BEAT_SNAP_LIMIT:
        return beat

    return time


def region_duration(region):
    return region["end"] - region["start"]


print()
print("=" * 60)
print("MUSIC1D - LYRIC TIMING ENGINE V2.1")
print("=" * 60)

print()
print(f"Lyrics lines:       {len(lyrics)}")
print(f"Beat positions:     {len(beats)}")
print(f"Vocal regions:      {len(regions)}")

print()
print("Clean vocal regions:")
print()

for i, region in enumerate(regions, 1):
    duration = region_duration(region)

    print(
        f"{i:02d}. "
        f"{region['start']:7.2f}s → "
        f"{region['end']:7.2f}s "
        f"({duration:5.2f}s)"
    )

total_vocal_time = sum(
    region_duration(region)
    for region in regions
)

print()
print(f"Total vocal activity: {total_vocal_time:.2f}s")


def lyric_weight(text):
    length = len(text)
    words = len(text.split())

    character_weight = length * 0.035
    word_weight = words * 0.10

    weight = (
        0.50
        + character_weight
        + word_weight
    )

    return max(
        MIN_LINE_DURATION,
        min(MAX_LINE_DURATION, weight)
    )


weights = [
    lyric_weight(lyric)
    for lyric in lyrics
]

total_weight = sum(weights)

line_durations = [
    weight * total_vocal_time / total_weight
    for weight in weights
]

line_durations = [
    max(
        MIN_LINE_DURATION,
        min(MAX_LINE_DURATION, duration)
    )
    for duration in line_durations
]

duration_total = sum(line_durations)

if duration_total > 0:
    correction = total_vocal_time / duration_total

    line_durations = [
        duration * correction
        for duration in line_durations
    ]


def absolute_time_from_vocal_time(vocal_time):
    remaining = vocal_time

    for region in regions:
        duration = region_duration(region)

        if remaining <= duration:
            return region["start"] + remaining

        remaining -= duration

    return regions[-1]["end"]


result = []

cumulative_time = 0.0

for index, lyric in enumerate(lyrics):

    duration = line_durations[index]

    start = absolute_time_from_vocal_time(
        cumulative_time
    )

    end = absolute_time_from_vocal_time(
        cumulative_time + duration
    )

    start = snap_to_beat(start)
    end = snap_to_beat(end)

    if end <= start:
        end = start + MIN_LINE_DURATION

    result.append({
        "line": index + 1,
        "text": lyric,
        "start": round(start, 3),
        "end": round(end, 3),
        "duration": round(end - start, 3)
    })

    cumulative_time += duration


if len(result) != len(lyrics):
    raise RuntimeError(
        f"Expected {len(lyrics)} lyric lines, "
        f"but generated {len(result)}."
    )


output_data = {
    "song": "test-song",
    "bpm": beat_data["bpm"],
    "total_lines": len(result),
    "lyrics": result
}

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:
    json.dump(
        output_data,
        f,
        ensure_ascii=False,
        indent=2
    )


print()
print("=" * 60)
print("TIMING RESULT")
print("=" * 60)

print()

for item in result:
    print(
        f"{item['line']:02d}. "
        f"{item['start']:7.2f}s → "
        f"{item['end']:7.2f}s "
        f"({item['duration']:5.2f}s) | "
        f"{item['text']}"
    )

print()
print("=" * 60)
print("SUMMARY")
print("=" * 60)

print()
print(f"Original lyrics:     {len(lyrics)}")
print(f"Generated timings:   {len(result)}")
print(f"BPM:                 {beat_data['bpm']}")
print(f"Beats:               {len(beats)}")
print(f"Vocal regions:       {len(regions)}")
print()
print(f"Saved to: {OUTPUT_FILE}")
print()
print("=" * 60)