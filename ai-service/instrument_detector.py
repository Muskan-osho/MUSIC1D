import json
from pathlib import Path

import librosa
import numpy as np


# ============================================================
# MUSIC1D - INSTRUMENT EVIDENCE SCORER
# ============================================================
#
# This system does NOT claim perfect instrument recognition.
#
# It combines:
#   - stem activity
#   - cross-stem dominance
#   - pitch characteristics
#   - spectral characteristics
#   - instrument-specific evidence
#
# Output:
#   instrument_evidence.json
#
# Confidence levels:
#   high
#   medium
#   low
# ============================================================


AUDIO_FILE = Path("test-audio/test-song.mp3")
STEM_DIR = Path("separated/htdemucs_6s/test-song")
OUTPUT_FILE = Path("instrument_evidence.json")

SAMPLE_RATE = 24000

STEMS = [
    "vocals",
    "guitar",
    "bass",
    "drums",
    "piano",
    "other",
]

LABELS = {
    "vocals": "Vocals",
    "guitar": "Guitar",
    "bass": "Bass",
    "drums": "Drums",
    "piano": "Piano",
    "other": "Other",
}

FRAME_LENGTH = 2048
HOP_LENGTH = 1024

ACTIVITY_THRESHOLD = 0.08


# ============================================================
# HELPERS
# ============================================================


def safe_float(value):
    if value is None:
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


def calculate_rms(y):
    return librosa.feature.rms(
        y=y,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )[0]


def calculate_pitch(y):
    try:

        f0, voiced_flag, voiced_prob = librosa.pyin(
            y,
            fmin=librosa.note_to_hz("C2"),
            fmax=librosa.note_to_hz("A6"),
            sr=SAMPLE_RATE,
            frame_length=FRAME_LENGTH,
            hop_length=HOP_LENGTH,
        )

        valid = np.isfinite(f0)

        if not np.any(valid):
            return {
                "available": False,
                "voiced_ratio": 0.0,
                "median_hz": None,
                "min_hz": None,
                "max_hz": None,
            }

        values = f0[valid]

        return {
            "available": True,
            "voiced_ratio": safe_float(np.mean(valid)),
            "median_hz": safe_float(np.median(values)),
            "min_hz": safe_float(np.min(values)),
            "max_hz": safe_float(np.max(values)),
        }

    except Exception:

        return {
            "available": False,
            "voiced_ratio": 0.0,
            "median_hz": None,
            "min_hz": None,
            "max_hz": None,
        }


def calculate_spectral_features(y):

    centroid = librosa.feature.spectral_centroid(
        y=y,
        sr=SAMPLE_RATE,
        n_fft=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )[0]

    zcr = librosa.feature.zero_crossing_rate(
        y,
        frame_length=FRAME_LENGTH,
        hop_length=HOP_LENGTH,
    )[0]

    return {
        "spectral_centroid": {
            "median_hz": safe_float(np.median(centroid)),
            "mean_hz": safe_float(np.mean(centroid)),
            "p10_hz": safe_float(np.percentile(centroid, 10)),
            "p90_hz": safe_float(np.percentile(centroid, 90)),
        },

        "zero_crossing_rate": {
            "mean": safe_float(np.mean(zcr)),
            "median": safe_float(np.median(zcr)),
        },
    }


def build_windows(mask, times, minimum_duration=0.5):

    windows = []

    start_index = None

    for i, active in enumerate(mask):

        if active and start_index is None:

            start_index = i

        elif not active and start_index is not None:

            start = times[start_index]
            end = times[i]

            duration = end - start

            if duration >= minimum_duration:

                windows.append({
                    "start": round(float(start), 2),
                    "end": round(float(end), 2),
                    "duration": round(float(duration), 2),
                })

            start_index = None

    if start_index is not None:

        start = times[start_index]
        end = times[-1]

        duration = end - start

        if duration >= minimum_duration:

            windows.append({
                "start": round(float(start), 2),
                "end": round(float(end), 2),
                "duration": round(float(duration), 2),
            })

    return windows


# ============================================================
# LOAD STEMS
# ============================================================


print()
print("=" * 72)
print("MUSIC1D - INSTRUMENT EVIDENCE SCORER")
print("=" * 72)
print()

stem_audio = {}
stem_rms = {}

for stem in STEMS:

    path = STEM_DIR / f"{stem}.wav"

    if not path.exists():
        raise FileNotFoundError(
            f"Missing stem: {path}"
        )

    print(f"Loading {stem}.wav ...")

    y, sr = librosa.load(
        path,
        sr=SAMPLE_RATE,
        mono=True,
    )

    stem_audio[stem] = y
    stem_rms[stem] = calculate_rms(y)


# ============================================================
# ALIGN FRAMES
# ============================================================


minimum_frames = min(
    len(rms)
    for rms in stem_rms.values()
)

for stem in STEMS:

    stem_rms[stem] = stem_rms[stem][
        :minimum_frames
    ]


# ============================================================
# CROSS-STEM ENERGY
# ============================================================


energy_matrix = np.vstack([
    stem_rms[stem]
    for stem in STEMS
])

total_energy = np.sum(
    energy_matrix,
    axis=0,
)

safe_total = np.maximum(
    total_energy,
    1e-10,
)

dominance_matrix = (
    energy_matrix / safe_total
)


# ============================================================
# TIME AXIS
# ============================================================


times = librosa.frames_to_time(
    np.arange(minimum_frames),
    sr=SAMPLE_RATE,
    hop_length=HOP_LENGTH,
)


# ============================================================
# ANALYZE STEMS
# ============================================================


results = {}


for stem_index, stem in enumerate(STEMS):

    print(f"Analyzing {LABELS[stem]} ...")

    y = stem_audio[stem]
    rms = stem_rms[stem]

    # --------------------------------------------------------
    # ACTIVITY
    # --------------------------------------------------------

    max_rms = np.max(rms)

    if max_rms > 0:

        normalized_rms = (
            rms / max_rms
        )

    else:

        normalized_rms = np.zeros_like(rms)

    active_mask = (
        normalized_rms >= ACTIVITY_THRESHOLD
    )

    activity_ratio = float(
        np.mean(active_mask)
    )

    # --------------------------------------------------------
    # DOMINANCE
    # --------------------------------------------------------

    dominance = dominance_matrix[
        stem_index
    ]

    active_dominance = dominance[
        active_mask
    ]

    if len(active_dominance) > 0:

        median_dominance = float(
            np.median(active_dominance)
        )

        mean_dominance = float(
            np.mean(active_dominance)
        )

        p75_dominance = float(
            np.percentile(
                active_dominance,
                75,
            )
        )

    else:

        median_dominance = 0.0
        mean_dominance = 0.0
        p75_dominance = 0.0

    # --------------------------------------------------------
    # PITCH
    # --------------------------------------------------------

    pitch = calculate_pitch(y)

    # --------------------------------------------------------
    # SPECTRAL
    # --------------------------------------------------------

    spectral = calculate_spectral_features(y)

    # --------------------------------------------------------
    # WINDOWS
    # --------------------------------------------------------

    activity_windows = build_windows(
        active_mask,
        times,
    )

    # ========================================================
    # INSTRUMENT-SPECIFIC EVIDENCE
    # ========================================================

    score = 0.0
    reasons = []

    # --------------------------------------------------------
    # VOCALS
    # --------------------------------------------------------

    if stem == "vocals":

        if activity_ratio >= 0.50:

            score += 0.35
            reasons.append(
                "strong sustained vocal-stem activity"
            )

        if pitch["available"]:

            if pitch["voiced_ratio"] >= 0.60:

                score += 0.30
                reasons.append(
                    "strong pitched/voiced content"
                )

        if median_dominance >= 0.25:

            score += 0.20
            reasons.append(
                "meaningful mixture dominance"
            )

        if (
            spectral["spectral_centroid"]["median_hz"]
            >= 1200
        ):

            score += 0.15
            reasons.append(
                "vocal-like spectral range"
            )

    # --------------------------------------------------------
    # GUITAR
    # --------------------------------------------------------

    elif stem == "guitar":

        if activity_ratio >= 0.40:

            score += 0.30
            reasons.append(
                "substantial guitar-stem activity"
            )

        if pitch["available"]:

            if pitch["voiced_ratio"] >= 0.50:

                score += 0.25
                reasons.append(
                    "clear pitched material"
                )

        if (
            700
            <= spectral["spectral_centroid"]["median_hz"]
            <= 3500
        ):

            score += 0.20
            reasons.append(
                "spectral characteristics compatible with guitar"
            )

        if median_dominance >= 0.18:

            score += 0.15
            reasons.append(
                "guitar sometimes contributes strongly"
            )

        if p75_dominance >= 0.30:

            score += 0.10
            reasons.append(
                "guitar becomes dominant in some passages"
            )

    # --------------------------------------------------------
    # BASS
    # --------------------------------------------------------

    elif stem == "bass":

        if activity_ratio >= 0.40:

            score += 0.30
            reasons.append(
                "substantial bass-stem activity"
            )

        if pitch["available"]:

            if (
                pitch["median_hz"] is not None
                and pitch["median_hz"] <= 120
            ):

                score += 0.30
                reasons.append(
                    "low median pitch supports bass interpretation"
                )

            if pitch["voiced_ratio"] >= 0.50:

                score += 0.15
                reasons.append(
                    "strong pitched bass content"
                )

        if (
            spectral["spectral_centroid"]["median_hz"]
            <= 700
        ):

            score += 0.15
            reasons.append(
                "low spectral center supports bass"
            )

        if median_dominance >= 0.18:

            score += 0.10
            reasons.append(
                "bass contributes strongly in active regions"
            )

    # --------------------------------------------------------
    # DRUMS
    # --------------------------------------------------------

    elif stem == "drums":

        if activity_ratio >= 0.60:

            score += 0.35
            reasons.append(
                "very high drum-stem activity"
            )

        if (
            spectral["spectral_centroid"]["median_hz"]
            >= 1200
        ):

            score += 0.20
            reasons.append(
                "broad/high-frequency percussion spectrum"
            )

        if (
            spectral["zero_crossing_rate"]["median"]
            >= 0.02
        ):

            score += 0.15
            reasons.append(
                "percussive spectral behavior"
            )

        if median_dominance >= 0.20:

            score += 0.20
            reasons.append(
                "drums contribute strongly to mixture energy"
            )

        if p75_dominance >= 0.35:

            score += 0.10
            reasons.append(
                "drums dominate some passages"
            )

    # --------------------------------------------------------
    # PIANO
    # --------------------------------------------------------

    elif stem == "piano":

        # Piano requires stronger evidence because
        # Demucs piano output can be extremely small.

        if activity_ratio >= 0.10:

            score += 0.15
            reasons.append(
                "some piano-stem activity exists"
            )

        if median_dominance >= 0.10:

            score += 0.20
            reasons.append(
                "piano contributes measurable mixture energy"
            )

        if p75_dominance >= 0.20:

            score += 0.20
            reasons.append(
                "piano becomes significant in some frames"
            )

        if pitch["available"]:

            if pitch["voiced_ratio"] >= 0.50:

                score += 0.15
                reasons.append(
                    "pitched content is present"
                )

        if (
            spectral["spectral_centroid"]["median_hz"]
            >= 1000
        ):

            score += 0.10
            reasons.append(
                "spectral range is compatible with piano"
            )

    # --------------------------------------------------------
    # OTHER
    # --------------------------------------------------------

    elif stem == "other":

        if activity_ratio >= 0.40:

            score += 0.30
            reasons.append(
                "residual stem is substantially active"
            )

        if pitch["available"]:

            if pitch["voiced_ratio"] >= 0.50:

                score += 0.20
                reasons.append(
                    "residual stem contains pitched material"
                )

        if median_dominance >= 0.20:

            score += 0.20
            reasons.append(
                "residual material contributes meaningful energy"
            )

        reasons.append(
            "residual material is not treated as a specific instrument"
        )

    # ========================================================
    # NORMALIZE SCORE
    # ========================================================

    score = min(
        max(score, 0.0),
        1.0,
    )

    # ========================================================
    # CONFIDENCE
    # ========================================================

    if stem == "other":

        if score >= 0.55:

            confidence = "low"

            classification = "residual_active"

        else:

            confidence = "low"

            classification = "residual"

    else:

        if score >= 0.70:

            confidence = "high"
            classification = "detected"

        elif score >= 0.45:

            confidence = "medium"
            classification = "candidate"

        else:

            confidence = "low"
            classification = "weak"

    # ========================================================
    # RESULT
    # ========================================================

    results[stem] = {

        "stem": stem,

        "label": LABELS[stem],

        "classification": classification,

        "confidence": confidence,

        "evidence_score": round(
            score,
            3,
        ),

        "reason": (
            "; ".join(reasons)
            if reasons
            else "Insufficient evidence."
        ),

        "duration_seconds": round(
            len(y) / SAMPLE_RATE,
            3,
        ),

        "activity": {

            "ratio": round(
                activity_ratio,
                4,
            ),

            "percent": round(
                activity_ratio * 100,
                2,
            ),

        },

        "dominance": {

            "median_active_ratio": round(
                median_dominance,
                4,
            ),

            "mean_active_ratio": round(
                mean_dominance,
                4,
            ),

            "p75_active_ratio": round(
                p75_dominance,
                4,
            ),

        },

        "rms": {

            "mean": round(
                float(np.mean(rms)),
                6,
            ),

            "max": round(
                float(np.max(rms)),
                6,
            ),

        },

        "spectral_centroid":
            spectral["spectral_centroid"],

        "zero_crossing_rate":
            spectral["zero_crossing_rate"],

        "pitch": pitch,

        "activity_windows":
            activity_windows,
    }


# ============================================================
# FINAL OUTPUT
# ============================================================


output = {

    "audio_file": str(AUDIO_FILE),

    "stem_directory": str(STEM_DIR),

    "sample_rate": SAMPLE_RATE,

    "method": "demucs_instrument_evidence_scoring",

    "warning": (
        "Evidence scores are heuristic estimates. "
        "They are not machine-learning probabilities "
        "and should not be interpreted as exact instrument certainty."
    ),

    "instruments": results,
}


with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8",
) as f:

    json.dump(
        output,
        f,
        indent=2,
        ensure_ascii=False,
    )


# ============================================================
# TERMINAL SUMMARY
# ============================================================


print()
print("=" * 72)
print("MUSIC1D INSTRUMENT RESULTS")
print("=" * 72)
print()

for stem in STEMS:

    item = results[stem]

    print(
        f"{item['label']:<10} "
        f"{item['classification']:<16} "
        f"confidence={item['confidence']:<6} "
        f"score={item['evidence_score']:.3f}"
    )

print()
print(f"Saved: {OUTPUT_FILE}")
print()