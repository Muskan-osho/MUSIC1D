import json
import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - BEAT GRID
# ============================================================

AUDIO_FILE = Path(
    "test-audio/test-song.mp3"
)

OUTPUT_FILE = Path(
    "beat_grid.json"
)


# ============================================================
# LOAD AUDIO
# ============================================================

print()
print("=" * 60)
print("MUSIC1D - MUSICAL BEAT GRID")
print("=" * 60)

print()
print("Loading song...")
print()

y, sr = librosa.load(
    AUDIO_FILE,
    sr=None,
    mono=True
)


# ============================================================
# BEAT TRACKING
# ============================================================

print("Detecting beats...")
print()

tempo, beat_frames = librosa.beat.beat_track(
    y=y,
    sr=sr
)


# librosa may return an array
if isinstance(tempo, np.ndarray):

    tempo_value = float(
        np.asarray(tempo).flatten()[0]
    )

else:

    tempo_value = float(tempo)


beat_times = librosa.frames_to_time(
    beat_frames,
    sr=sr
)


# ============================================================
# OUTPUT
# ============================================================

print()
print("=" * 60)
print("BEAT INFORMATION")
print("=" * 60)

print()

print(
    f"Detected BPM: {tempo_value:.2f}"
)

print(
    f"Total beats: {len(beat_times)}"
)

print()


# ============================================================
# CREATE BEAT DATA
# ============================================================

beats = []

for index, time in enumerate(
    beat_times,
    start=1
):

    beats.append({

        "beat": index,

        "time": round(
            float(time),
            3
        )

    })


# ============================================================
# SAVE
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        {
            "bpm": round(
                tempo_value,
                2
            ),

            "total_beats": len(
                beats
            ),

            "beats": beats
        },

        file,

        indent=2
    )


# ============================================================
# SHOW FIRST BEATS
# ============================================================

print(
    "First 30 beats:"
)

print()

for beat in beats[:30]:

    print(
        f"Beat {beat['beat']:03d}: "
        f"{beat['time']:8.3f}s"
    )


print()
print("=" * 60)

print(
    f"Saved to: {OUTPUT_FILE}"
)

print("=" * 60)