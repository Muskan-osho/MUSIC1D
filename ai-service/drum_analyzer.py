import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - DRUM ANALYZER
# ============================================================
#
# Purpose:
#   Analyze the separated drums stem.
#
# Detects:
#   - Overall drum activity
#   - Onset/rhythm density
#   - Estimated beat positions
#   - Kick-like events
#   - Snare/tom-like events
#   - Hi-hat/cymbal-like events
#   - Rhythmic activity regions
#
# IMPORTANT:
#   These are signal-based estimates.
#   "Kick-like", "snare-like", etc. do not guarantee
#   that the original recording contains that exact drum.
# ============================================================


# ============================================================
# FILES
# ============================================================

DRUM_FILE = Path(
    "separated/htdemucs_6s/test-song/drums.wav"
)

OUTPUT_FILE = Path(
    "drum_analysis.json"
)


# ============================================================
# AUDIO SETTINGS
# ============================================================

TARGET_SR = 24000

FRAME_LENGTH = 2048
HOP_LENGTH = 256


# ============================================================
# ACTIVITY SETTINGS
# ============================================================

ACTIVITY_THRESHOLD_RATIO = 0.12

MIN_REGION_SECONDS = 0.50

MAX_REGION_GAP = 0.35


# ============================================================
# EVENT SETTINGS
# ============================================================

MIN_EVENT_GAP = 0.08


# ============================================================
# HELPERS
# ============================================================


def safe_normalize(values):

    values = np.asarray(
        values,
        dtype=float
    )

    maximum = np.max(values)

    if maximum <= 0:

        return np.zeros_like(
            values
        )

    return values / maximum


def frequency_band_energy(
    audio,
    sr,
    low,
    high,
):
    """
    Calculate RMS energy for a frequency band.
    """

    stft = librosa.stft(
        audio,
        n_fft=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )

    magnitude = np.abs(
        stft
    )

    frequencies = librosa.fft_frequencies(
        sr=sr,
        n_fft=FRAME_LENGTH,
    )

    mask = (
        (frequencies >= low)
        &
        (frequencies < high)
    )


    if not np.any(mask):

        return np.zeros(
            magnitude.shape[1]
        )


    band = magnitude[
        mask
    ]


    return np.sqrt(
        np.mean(
            band ** 2,
            axis=0
        )
    )


def extract_events(
    times,
    strength,
    threshold_percentile,
):

    if len(strength) == 0:

        return []


    threshold = np.percentile(
        strength,
        threshold_percentile
    )


    candidates = np.where(
        strength >= threshold
    )[0]


    events = []


    for index in candidates:

        time = float(
            times[index]
        )

        if not events:

            events.append(
                time
            )

            continue


        if (
            time
            - events[-1]
            >= MIN_EVENT_GAP
        ):

            events.append(
                time
            )


    return events


# ============================================================
# LOAD AUDIO
# ============================================================

print()
print("=" * 72)
print("MUSIC1D - DRUM ANALYZER")
print("=" * 72)
print()

if not DRUM_FILE.exists():

    raise FileNotFoundError(
        f"Missing drums stem:\n{DRUM_FILE}"
    )


print(
    "Loading drums stem..."
)


audio, sr = librosa.load(
    DRUM_FILE,
    sr=TARGET_SR,
    mono=True,
)


duration = (
    len(audio) / sr
)


print(
    f"Duration: {duration:.2f} seconds"
)


# ============================================================
# RMS
# ============================================================

print(
    "Calculating drum activity..."
)


rms = librosa.feature.rms(
    y=audio,
    frame_length=FRAME_LENGTH,
    hop_length=HOP_LENGTH,
)[0]


times = librosa.times_like(
    rms,
    sr=sr,
    hop_length=HOP_LENGTH,
)


max_rms = float(
    np.max(rms)
)


activity_threshold = (
    max_rms
    * ACTIVITY_THRESHOLD_RATIO
)


active = (
    rms >= activity_threshold
)


activity_ratio = float(
    np.mean(active)
)


# ============================================================
# ONSET DETECTION
# ============================================================

print(
    "Detecting drum onsets..."
)


onset_strength = librosa.onset.onset_strength(
    y=audio,
    sr=sr,
    hop_length=HOP_LENGTH,
)


onset_times = librosa.onset.onset_detect(
    y=audio,
    sr=sr,
    hop_length=HOP_LENGTH,
    units="time",
    backtrack=False,
)


onset_strength_norm = safe_normalize(
    onset_strength
)


# ============================================================
# TEMPO / BEATS
# ============================================================

print(
    "Estimating drum beat timing..."
)


tempo, beat_frames = librosa.beat.beat_track(
    y=audio,
    sr=sr,
    hop_length=HOP_LENGTH,
)


tempo_value = float(
    np.asarray(
        tempo
    ).reshape(-1)[0]
)


beat_times = librosa.frames_to_time(
    beat_frames,
    sr=sr,
    hop_length=HOP_LENGTH,
)


# ============================================================
# FREQUENCY BANDS
# ============================================================
#
# These bands are deliberately broad.
#
# Kick-like:
#   roughly 40-150 Hz
#
# Snare/tom-like:
#   roughly 150-2500 Hz
#
# Hi-hat/cymbal-like:
#   roughly 4000-12000 Hz
#
# These are NOT exact instrument classifiers.
# ============================================================

print(
    "Analyzing drum frequency bands..."
)


kick_energy = frequency_band_energy(
    audio,
    sr,
    40,
    150,
)


snare_energy = frequency_band_energy(
    audio,
    sr,
    150,
    2500,
)


hat_energy = frequency_band_energy(
    audio,
    sr,
    4000,
    12000,
)


# ============================================================
# NORMALIZE
# ============================================================

kick_norm = safe_normalize(
    kick_energy
)

snare_norm = safe_normalize(
    snare_energy
)

hat_norm = safe_normalize(
    hat_energy
)


# ============================================================
# EVENT DETECTION
# ============================================================

print(
    "Detecting drum event candidates..."
)


kick_events = extract_events(
    times,
    kick_norm,
    92,
)


snare_events = extract_events(
    times,
    snare_norm,
    94,
)


hat_events = extract_events(
    times,
    hat_norm,
    85,
)


# ============================================================
# RHYTHMIC DENSITY
# ============================================================


duration_for_density = max(
    duration,
    0.01
)


onsets_per_second = (
    len(onset_times)
    / duration_for_density
)


beats_per_second = (
    len(beat_times)
    / duration_for_density
)


# ============================================================
# BUILD ACTIVITY REGIONS
# ============================================================


print(
    "Building rhythmic activity regions..."
)


active_regions = []


current_start = None
current_end = None


for i, is_active in enumerate(
    active
):

    time = float(
        times[i]
    )


    if is_active:

        if current_start is None:

            current_start = time

        current_end = time


    else:

        if current_start is not None:

            if (
                current_end
                - current_start
                >= MIN_REGION_SECONDS
            ):

                active_regions.append({

                    "start":
                        round(
                            current_start,
                            2
                        ),

                    "end":
                        round(
                            current_end,
                            2
                        ),

                })


            current_start = None
            current_end = None


if current_start is not None:

    if (
        current_end
        - current_start
        >= MIN_REGION_SECONDS
    ):

        active_regions.append({

            "start":
                round(
                    current_start,
                    2
                ),

            "end":
                round(
                    current_end,
                    2
                ),

        })


# ============================================================
# MERGE NEARBY REGIONS
# ============================================================


merged_regions = []


for region in active_regions:

    if not merged_regions:

        merged_regions.append(
            region.copy()
        )

        continue


    previous = (
        merged_regions[-1]
    )


    gap = (
        region["start"]
        - previous["end"]
    )


    if gap <= MAX_REGION_GAP:

        previous["end"] = (
            region["end"]
        )

    else:

        merged_regions.append(
            region.copy()
        )


for region in merged_regions:

    region["duration"] = round(
        region["end"]
        - region["start"],
        2
    )


# ============================================================
# CREATE EVENT RECORDS
# ============================================================


def event_records(
    events,
    label,
    energy,
):

    records = []


    for event_time in events:

        index = int(
            np.argmin(
                np.abs(
                    times
                    - event_time
                )
            )
        )


        confidence = float(
            energy[index]
        )


        records.append({

            "time":
                round(
                    event_time,
                    3
                ),

            "type":
                label,

            "signal_strength":
                round(
                    confidence,
                    3
                ),

        })


    return records


kick_records = event_records(
    kick_events,
    "kick-like",
    kick_norm,
)


snare_records = event_records(
    snare_events,
    "snare-like",
    snare_norm,
)


hat_records = event_records(
    hat_events,
    "hi-hat/cymbal-like",
    hat_norm,
)


# ============================================================
# SUMMARY
# ============================================================


event_counts = {

    "kick_like":
        len(kick_records),

    "snare_like":
        len(snare_records),

    "hi_hat_cymbal_like":
        len(hat_records),

}


# ============================================================
# SAVE JSON
# ============================================================


result = {

    "instrument":
        "drums",

    "source":
        str(DRUM_FILE),

    "duration_seconds":
        round(
            duration,
            3
        ),

    "sample_rate":
        sr,

    "activity":
        round(
            activity_ratio,
            3
        ),

    "tempo": {

        "estimated_bpm":
            round(
                tempo_value,
                2
            ),

        "beat_count":
            int(
                len(beat_times)
            ),

    },

    "rhythm": {

        "onset_count":
            int(
                len(onset_times)
            ),

        "onsets_per_second":
            round(
                onsets_per_second,
                3
            ),

        "beats_per_second":
            round(
                beats_per_second,
                3
            ),

    },

    "event_counts":
        event_counts,

    "events": {

        "kick_like":
            kick_records,

        "snare_like":
            snare_records,

        "hi_hat_cymbal_like":
            hat_records,

    },

    "beat_times":
        [
            round(
                float(t),
                3
            )
            for t in beat_times
        ],

    "activity_regions":
        merged_regions,

    "warning":
        (
            "Drum events are signal-based candidates. "
            "Frequency bands may contain overlapping "
            "drum or percussion sounds and should not "
            "be treated as perfect instrument transcription."
        ),

}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        result,
        f,
        indent=2,
        ensure_ascii=False,
    )


# ============================================================
# TERMINAL OUTPUT
# ============================================================


print()
print("=" * 72)
print("DRUM ANALYSIS RESULT")
print("=" * 72)
print()

print(
    f"Drum activity: "
    f"{activity_ratio:.2%}"
)

print(
    f"Estimated BPM: "
    f"{tempo_value:.2f}"
)

print(
    f"Beat count: "
    f"{len(beat_times)}"
)

print(
    f"Onset count: "
    f"{len(onset_times)}"
)

print(
    f"Onsets/sec: "
    f"{onsets_per_second:.3f}"
)

print(
    f"Rhythmic activity regions: "
    f"{len(merged_regions)}"
)

print()

print(
    "Drum event candidates:"
)

print(
    f"Kick-like: "
    f"{len(kick_records)}"
)

print(
    f"Snare-like: "
    f"{len(snare_records)}"
)

print(
    f"Hi-hat/cymbal-like: "
    f"{len(hat_records)}"
)

print()

print(
    "First rhythmic activity regions:"
)

for region in merged_regions[:30]:

    print(
        f"{region['start']:7.2f}s - "
        f"{region['end']:7.2f}s   "
        f"duration="
        f"{region['duration']:.2f}s"
    )


print()

print(
    "First drum events:"
)

combined_events = (
    kick_records
    + snare_records
    + hat_records
)

combined_events.sort(
    key=lambda x: x["time"]
)


for event in combined_events[:40]:

    print(
        f"{event['time']:7.3f}s   "
        f"{event['type']:20s}   "
        f"strength="
        f"{event['signal_strength']:.3f}"
    )


print()

print(
    f"Saved: {OUTPUT_FILE}"
)

print()