import librosa
import numpy as np
from pathlib import Path


# ============================================================
# MUSIC1D - BEGINNER MUSIC ANALYSIS ENGINE
# ============================================================

AUDIO_FILE = Path("test-audio/test-song.mp3")

BEATS_PER_BAR = 4


# ============================================================
# MUSICAL CONSTANTS
# ============================================================

NOTE_NAMES = [
    "C",
    "C#",
    "D",
    "D#",
    "E",
    "F",
    "F#",
    "G",
    "G#",
    "A",
    "A#",
    "B"
]


MAJOR_PROFILE = np.array([
    6.35,
    2.23,
    3.48,
    2.33,
    4.38,
    4.09,
    2.52,
    5.19,
    2.39,
    3.66,
    2.29,
    2.88
])


MINOR_PROFILE = np.array([
    6.33,
    2.68,
    3.52,
    5.38,
    2.60,
    3.53,
    2.54,
    4.75,
    3.98,
    2.69,
    3.34,
    3.17
])


# ============================================================
# CHORD DIFFICULTY
# ============================================================

CHORD_DIFFICULTY = {
    "C": 1,
    "D": 1,
    "E": 1,
    "G": 1,
    "A": 2,
    "Am": 2,
    "Em": 2,
    "Dm": 2,
    "Bm": 3,
    "C#m": 3,
    "F#m": 3,
    "G#m": 3
}


DIFFICULTY_LABELS = {
    1: "Easy",
    2: "Medium",
    3: "Challenging"
}


# ============================================================
# GENERAL UTILITIES
# ============================================================

def normalize_vector(values):
    """
    Normalize a numerical vector.
    """

    values = np.asarray(
        values,
        dtype=float
    )

    norm = np.linalg.norm(values)

    if norm == 0:
        return values

    return values / norm


def normalize_template(template):
    """
    Normalize a chord template.
    """

    return normalize_vector(
        template
    )


def format_time(seconds):
    """
    Convert seconds to MM:SS.
    """

    seconds = int(
        max(0, seconds)
    )

    minutes = seconds // 60

    remaining_seconds = (
        seconds % 60
    )

    return (
        f"{minutes:02d}:"
        f"{remaining_seconds:02d}"
    )


def calculate_confidence(
    best_score,
    second_score
):
    """
    Estimate confidence from the difference
    between the best and second-best result.

    This is an algorithmic confidence score,
    not a statistical probability.
    """

    difference = (
        best_score
        - second_score
    )

    confidence = difference / (
        abs(best_score)
        + 1e-8
    )

    confidence *= 3.0

    return max(
        0.0,
        min(
            1.0,
            confidence
        )
    )


def confidence_label(confidence):
    """
    Convert numerical confidence into a
    beginner-friendly label.
    """

    if confidence >= 0.75:
        return "Strong"

    if confidence >= 0.50:
        return "Good"

    if confidence >= 0.30:
        return "Uncertain"

    return "Low"


# ============================================================
# SCALE DETECTION
# ============================================================

def get_major_scale(key):
    """
    Return the notes of a major scale.
    """

    key_index = NOTE_NAMES.index(
        key
    )

    major_intervals = [
        0,
        2,
        4,
        5,
        7,
        9,
        11
    ]

    return [
        NOTE_NAMES[
            (key_index + interval) % 12
        ]
        for interval in major_intervals
    ]


def get_natural_minor_scale(key):
    """
    Return the notes of a natural minor scale.
    """

    key_index = NOTE_NAMES.index(
        key
    )

    minor_intervals = [
        0,
        2,
        3,
        5,
        7,
        8,
        10
    ]

    return [
        NOTE_NAMES[
            (key_index + interval) % 12
        ]
        for interval in minor_intervals
    ]


def get_scale(key, mode):
    """
    Return the detected major or minor scale.
    """

    if mode == "Major":

        return get_major_scale(
            key
        )

    return get_natural_minor_scale(
        key
    )


# ============================================================
# CHORD TEMPLATES
# ============================================================

def build_chord_templates():
    """
    Create major and minor triad templates.
    """

    templates = {}

    for root_index, root in enumerate(
        NOTE_NAMES
    ):

        # Major triad
        major_template = np.zeros(12)

        for interval in [0, 4, 7]:

            major_template[
                (root_index + interval) % 12
            ] = 1

        templates[root] = normalize_template(
            major_template
        )

        # Minor triad
        minor_template = np.zeros(12)

        for interval in [0, 3, 7]:

            minor_template[
                (root_index + interval) % 12
            ] = 1

        templates[
            root + "m"
        ] = normalize_template(
            minor_template
        )

    return templates


# ============================================================
# DIATONIC CHORDS
# ============================================================

def get_diatonic_chords(
    key,
    mode
):
    """
    Return the main triads belonging
    to the detected key.
    """

    key_index = NOTE_NAMES.index(
        key
    )

    if mode == "Major":

        return [
            NOTE_NAMES[
                (key_index + 0) % 12
            ],

            NOTE_NAMES[
                (key_index + 2) % 12
            ] + "m",

            NOTE_NAMES[
                (key_index + 4) % 12
            ] + "m",

            NOTE_NAMES[
                (key_index + 5) % 12
            ],

            NOTE_NAMES[
                (key_index + 7) % 12
            ],

            NOTE_NAMES[
                (key_index + 9) % 12
            ] + "m"
        ]

    return [
        NOTE_NAMES[
            (key_index + 0) % 12
        ] + "m",

        NOTE_NAMES[
            (key_index + 2) % 12
        ],

        NOTE_NAMES[
            (key_index + 3) % 12
        ],

        NOTE_NAMES[
            (key_index + 5) % 12
        ] + "m",

        NOTE_NAMES[
            (key_index + 7) % 12
        ] + "m",

        NOTE_NAMES[
            (key_index + 8) % 12
        ]
    ]


# ============================================================
# KEY DETECTION
# ============================================================

def detect_key(y, sr):
    """
    Detect the most likely musical key and mode.
    """

    chroma = librosa.feature.chroma_cqt(
        y=y,
        sr=sr
    )

    chroma_mean = np.mean(
        chroma,
        axis=1
    )

    chroma_mean = normalize_vector(
        chroma_mean
    )

    scores = []

    for root_index, root in enumerate(
        NOTE_NAMES
    ):

        # ----------------------------------------------------
        # Major
        # ----------------------------------------------------

        major_profile = np.roll(
            MAJOR_PROFILE,
            root_index
        )

        major_profile = normalize_vector(
            major_profile
        )

        major_score = np.dot(
            chroma_mean,
            major_profile
        )

        scores.append(
            (
                major_score,
                root,
                "Major"
            )
        )

        # ----------------------------------------------------
        # Minor
        # ----------------------------------------------------

        minor_profile = np.roll(
            MINOR_PROFILE,
            root_index
        )

        minor_profile = normalize_vector(
            minor_profile
        )

        minor_score = np.dot(
            chroma_mean,
            minor_profile
        )

        scores.append(
            (
                minor_score,
                root,
                "Minor"
            )
        )

    scores.sort(
        key=lambda item: item[0],
        reverse=True
    )

    best_score = scores[0][0]

    best_key = scores[0][1]

    best_mode = scores[0][2]

    second_score = scores[1][0]

    confidence = calculate_confidence(
        best_score,
        second_score
    )

    return {
        "key": best_key,
        "mode": best_mode,
        "confidence": confidence,
        "label": confidence_label(
            confidence
        )
    }


# ============================================================
# CHORD DETECTION
# ============================================================

def detect_chords(
    chroma,
    beats,
    key,
    mode,
    sr,
    total_duration,
    beats_per_bar=4
):
    """
    Detect the strongest estimated chord
    for each musical bar.
    """

    templates = build_chord_templates()

    allowed_chords = get_diatonic_chords(
        key,
        mode
    )

    beat_chroma = librosa.util.sync(
        chroma,
        beats,
        aggregate=np.mean
    )

    beat_times = librosa.frames_to_time(
        beats,
        sr=sr
    )

    usable_count = min(
        beat_chroma.shape[1],
        len(beat_times)
    )

    beat_chroma = beat_chroma[
        :,
        :usable_count
    ]

    beat_times = beat_times[
        :usable_count
    ]

    if usable_count == 0:

        return [], []

    bars = []

    # ========================================================
    # ANALYZE BARS
    # ========================================================

    for start in range(
        0,
        usable_count,
        beats_per_bar
    ):

        end = min(
            start + beats_per_bar,
            usable_count
        )

        bar_chroma = np.mean(
            beat_chroma[
                :,
                start:end
            ],
            axis=1
        )

        chord_scores = {}

        for chord_name in allowed_chords:

            template = templates[
                chord_name
            ]

            root_name = chord_name.replace(
                "m",
                ""
            )

            root_index = NOTE_NAMES.index(
                root_name
            )

            if chord_name.endswith("m"):

                third_interval = 3

            else:

                third_interval = 4

            fifth_interval = 7

            third_index = (
                root_index
                + third_interval
            ) % 12

            fifth_index = (
                root_index
                + fifth_interval
            ) % 12

            root_strength = (
                bar_chroma[
                    root_index
                ]
            )

            third_strength = (
                bar_chroma[
                    third_index
                ]
            )

            fifth_strength = (
                bar_chroma[
                    fifth_index
                ]
            )

            chord_strength = (
                0.50 * root_strength
                + 0.30 * third_strength
                + 0.20 * fifth_strength
            )

            template_score = np.dot(
                bar_chroma,
                template
            )

            chord_notes = np.zeros(12)

            chord_notes[
                root_index
            ] = 1

            chord_notes[
                third_index
            ] = 1

            chord_notes[
                fifth_index
            ] = 1

            extra_energy = np.sum(
                bar_chroma[
                    chord_notes == 0
                ]
            )

            total_energy = (
                np.sum(bar_chroma)
                + 1e-8
            )

            extra_ratio = (
                extra_energy
                / total_energy
            )

            penalty = (
                0.15
                * extra_ratio
            )

            score = (
                0.65 * chord_strength
                + 0.35 * template_score
                - penalty
            )

            chord_scores[
                chord_name
            ] = score

        # ----------------------------------------------------
        # Find best two chords
        # ----------------------------------------------------

        sorted_scores = sorted(
            chord_scores.items(),
            key=lambda item: item[1],
            reverse=True
        )

        best_chord = (
            sorted_scores[0][0]
        )

        best_score = (
            sorted_scores[0][1]
        )

        second_score = (
            sorted_scores[1][1]
        )

        confidence = calculate_confidence(
            best_score,
            second_score
        )

        # ----------------------------------------------------
        # Timing
        # ----------------------------------------------------

        start_time = float(
            beat_times[start]
        )

        if end < usable_count:

            end_time = float(
                beat_times[end]
            )

        else:

            end_time = float(
                total_duration
            )

        bars.append(
            {
                "bar": len(bars) + 1,
                "start": start_time,
                "end": end_time,
                "chord": best_chord,
                "confidence": confidence,
                "confidence_label": (
                    confidence_label(
                        confidence
                    )
                )
            }
        )

    # ========================================================
    # MERGE SAME CHORDS
    # ========================================================

    progression = []

    for bar in bars:

        if not progression:

            progression.append(
                {
                    "chord": bar["chord"],
                    "start": bar["start"],
                    "end": bar["end"],
                    "confidence": bar[
                        "confidence"
                    ],
                    "confidence_label": (
                        bar[
                            "confidence_label"
                        ]
                    )
                }
            )

            continue

        previous = progression[-1]

        if previous["chord"] == bar["chord"]:

            previous["end"] = (
                bar["end"]
            )

            previous["confidence"] = (
                previous["confidence"]
                + bar["confidence"]
            ) / 2

            previous[
                "confidence_label"
            ] = confidence_label(
                previous["confidence"]
            )

        else:

            progression.append(
                {
                    "chord": bar["chord"],
                    "start": bar["start"],
                    "end": bar["end"],
                    "confidence": bar[
                        "confidence"
                    ],
                    "confidence_label": (
                        bar[
                            "confidence_label"
                        ]
                    )
                }
            )

    return (
        bars,
        progression
    )


# ============================================================
# CHORD LEARNING INFORMATION
# ============================================================

def build_chord_information(
    chords,
    key,
    mode
):
    """
    Create beginner-friendly information
    about the chords in the song.
    """

    information = []

    for chord in chords:

        difficulty = CHORD_DIFFICULTY.get(
            chord,
            2
        )

        information.append(
            {
                "chord": chord,
                "difficulty": (
                    DIFFICULTY_LABELS[
                        difficulty
                    ]
                ),
                "difficulty_level": (
                    difficulty
                )
            }
        )

    return information


# ============================================================
# PRACTICE PROGRESSIONS
# ============================================================

def build_practice_progressions(
    progression
):
    """
    Find short chord groups that are useful
    for beginner practice.
    """

    if not progression:

        return []

    groups = []

    current = []

    for event in progression:

        chord = event["chord"]

        if not current:

            current.append(
                chord
            )

        elif current[-1] != chord:

            current.append(
                chord
            )

        # Keep groups small
        if len(current) == 4:

            text = " → ".join(
                current
            )

            if text not in groups:

                groups.append(
                    text
                )

            current = []

    if len(current) >= 2:

        text = " → ".join(
            current
        )

        if text not in groups:

            groups.append(
                text
            )

    return groups[:5]


# ============================================================
# RHYTHM INFORMATION
# ============================================================

def analyze_rhythm(
    bpm,
    beats,
    duration
):
    """
    Create simple beginner-friendly rhythm information.
    """

    if bpm < 70:

        tempo_description = "Slow"

    elif bpm < 100:

        tempo_description = "Moderate"

    elif bpm < 130:

        tempo_description = "Medium-fast"

    elif bpm < 160:

        tempo_description = "Fast"

    else:

        tempo_description = "Very fast"

    estimated_bars = (
        len(beats)
        / BEATS_PER_BAR
    )

    return {
        "bpm": bpm,
        "tempo_description": (
            tempo_description
        ),
        "beats": len(beats),
        "beats_per_bar": (
            BEATS_PER_BAR
        ),
        "estimated_bars": int(
            estimated_bars
        ),
        "duration_seconds": duration
    }


# ============================================================
# BEGINNER EXPLANATIONS
# ============================================================

def build_learning_summary(
    key_info,
    scale_notes,
    chord_information,
    rhythm
):
    """
    Create simple explanations for beginner musicians.
    """

    key_name = (
        f"{key_info['key']} "
        f"{key_info['mode']}"
    )

    if key_info["mode"] == "Major":

        key_explanation = (
            f"This song is centered around "
            f"{key_name}. The A Major-style "
            f"tonality gives the song its main "
            f"harmonic foundation."
        )

    else:

        key_explanation = (
            f"This song is centered around "
            f"{key_name}. The minor tonality "
            f"provides the main harmonic foundation."
        )

    scale_text = (
        " → ".join(
            scale_notes
        )
    )

    chord_names = [
        item["chord"]
        for item in chord_information
    ]

    chord_text = (
        " → ".join(
            chord_names
        )
    )

    practice_speed = round(
        rhythm["bpm"] * 0.75
    )

    return {
        "key_explanation": key_explanation,

        "scale_explanation": (
            f"The {key_name} scale contains: "
            f"{scale_text}."
        ),

        "chord_explanation": (
            "These are the main estimated "
            "chords found in the song: "
            f"{', '.join(chord_names)}."
        ),

        "rhythm_explanation": (
            f"The song is around "
            f"{rhythm['bpm']:.0f} BPM, "
            f"which is {rhythm['tempo_description'].lower()}. "
            f"For practice, try around "
            f"{practice_speed} BPM first."
        ),

        "progression_explanation": (
            f"The main chord movement detected "
            f"includes: {chord_text}."
        ),

        "recommended_practice_speed": (
            practice_speed
        )
    }


# ============================================================
# COMPLETE SONG ANALYSIS
# ============================================================

def analyze_song(
    audio_file
):
    """
    Run the complete Music1D analysis.
    """

    print(
        f"Loading: {audio_file}"
    )

    # ========================================================
    # LOAD AUDIO
    # ========================================================

    y, sr = librosa.load(
        audio_file,
        sr=None,
        mono=True
    )

    # ========================================================
    # SONG DURATION
    # ========================================================

    duration = librosa.get_duration(
        y=y,
        sr=sr
    )

    # ========================================================
    # BPM / BEATS
    # ========================================================

    tempo, beats = librosa.beat.beat_track(
        y=y,
        sr=sr
    )

    if isinstance(
        tempo,
        np.ndarray
    ):

        bpm = float(
            tempo.flatten()[0]
        )

    else:

        bpm = float(
            tempo
        )

    # ========================================================
    # KEY
    # ========================================================

    key_info = detect_key(
        y,
        sr
    )

    key = key_info["key"]

    mode = key_info["mode"]

    # ========================================================
    # SCALE
    # ========================================================

    scale_notes = get_scale(
        key,
        mode
    )

    # ========================================================
    # CHROMA
    # ========================================================

    chroma = librosa.feature.chroma_cqt(
        y=y,
        sr=sr
    )

    # ========================================================
    # CHORDS
    # ========================================================

    bars, progression = detect_chords(
        chroma=chroma,
        beats=beats,
        key=key,
        mode=mode,
        sr=sr,
        total_duration=duration,
        beats_per_bar=BEATS_PER_BAR
    )

    # ========================================================
    # UNIQUE CHORDS
    # ========================================================

    chords_used = []

    for event in progression:

        chord = event["chord"]

        if chord not in chords_used:

            chords_used.append(
                chord
            )

    # ========================================================
    # CHORD INFORMATION
    # ========================================================

    chord_information = (
        build_chord_information(
            chords_used,
            key,
            mode
        )
    )

    # ========================================================
    # RHYTHM
    # ========================================================

    rhythm = analyze_rhythm(
        bpm=bpm,
        beats=beats,
        duration=duration
    )

    # ========================================================
    # PRACTICE PROGRESSIONS
    # ========================================================

    practice_progressions = (
        build_practice_progressions(
            progression
        )
    )

    # ========================================================
    # LEARNING SUMMARY
    # ========================================================

    learning = build_learning_summary(
        key_info=key_info,
        scale_notes=scale_notes,
        chord_information=chord_information,
        rhythm=rhythm
    )

    # ========================================================
    # FINAL RESULT
    # ========================================================

    return {
        "song": {
            "file": audio_file.name,
            "duration_seconds": duration,
            "duration": format_time(
                duration
            ),
            "sample_rate": sr
        },

        "key": {
            "name": (
                f"{key} {mode}"
            ),
            "root": key,
            "mode": mode,
            "confidence": (
                key_info["confidence"]
            ),
            "confidence_label": (
                key_info["label"]
            )
        },

        "scale": {
            "name": (
                f"{key} {mode}"
            ),
            "notes": scale_notes
        },

        "rhythm": rhythm,

        "chords": {
            "used": chords_used,
            "information": chord_information,
            "progression": progression,
            "bars": bars
        },

        "learning": {
            "practice_progressions": (
                practice_progressions
            ),
            "recommended_practice_speed": (
                learning[
                    "recommended_practice_speed"
                ]
            ),
            "explanations": learning
        }
    }


# ============================================================
# BEGINNER-FRIENDLY TERMINAL OUTPUT
# ============================================================

def print_analysis(
    result
):
    """
    Display the analysis in a format
    that is easy for beginner musicians.
    """

    print()
    print("=" * 72)
    print("                     🎵 MUSIC1D")
    print("                SONG LEARNING GUIDE")
    print("=" * 72)

    # ========================================================
    # SONG
    # ========================================================

    print()
    print("🎵 1. SONG")
    print("-" * 72)

    print(
        f"Song            : "
        f"{result['song']['file']}"
    )

    print(
        f"Duration        : "
        f"{result['song']['duration']}"
    )

    print(
        f"Sample Rate     : "
        f"{result['song']['sample_rate']} Hz"
    )

    # ========================================================
    # MUSICAL KEY
    # ========================================================

    print()
    print("🎼 2. MUSICAL KEY")
    print("-" * 72)

    print(
        f"Key             : "
        f"{result['key']['name']}"
    )

    print(
        f"Confidence      : "
        f"{result['key']['confidence'] * 100:.1f}% "
        f"({result['key']['confidence_label']})"
    )

    print()
    print(
        "What this means:"
    )

    print(
        f"  {result['learning']['explanations']['key_explanation']}"
    )

    # ========================================================
    # SCALE
    # ========================================================

    print()
    print("🎵 3. SCALE")
    print("-" * 72)

    print(
        f"Scale           : "
        f"{result['scale']['name']}"
    )

    print(
        "Notes           : "
        + " - ".join(
            result["scale"]["notes"]
        )
    )

    print()
    print(
        "For a beginner:"
    )

    print(
        f"  {result['learning']['explanations']['scale_explanation']}"
    )

    # ========================================================
    # RHYTHM & TEMPO
    # ========================================================

    print()
    print("🥁 4. RHYTHM & TEMPO")
    print("-" * 72)

    print(
        f"BPM             : "
        f"{result['rhythm']['bpm']:.2f}"
    )

    print(
        f"Tempo           : "
        f"{result['rhythm']['tempo_description']}"
    )

    print(
        f"Beats           : "
        f"{result['rhythm']['beats']}"
    )

    print(
        f"Beats per bar   : "
        f"{result['rhythm']['beats_per_bar']}"
    )

    print(
        f"Estimated bars  : "
        f"{result['rhythm']['estimated_bars']}"
    )

    print()
    print(
        f"  {result['learning']['explanations']['rhythm_explanation']}"
    )

    # ========================================================
    # CHORDS
    # ========================================================

    print()
    print("🎸 5. CHORDS")
    print("-" * 72)

    print(
        "Chords used:"
    )

    print(
        "  "
        + "   ".join(
            result["chords"]["used"]
        )
    )

    print()

    print(
        f"  {result['learning']['explanations']['chord_explanation']}"
    )

    print()
    print(
        "Chord difficulty:"
    )

    for item in result[
        "chords"
    ]["information"]:

        print(
            f"  {item['chord']:<5} "
            f"{item['difficulty']}"
        )

    # ========================================================
    # PROGRESSIONS
    # ========================================================

    print()
    print("🔄 6. CHORD PROGRESSIONS")
    print("-" * 72)

    practice_groups = result[
        "learning"
    ]["practice_progressions"]

    if practice_groups:

        for index, group in enumerate(
            practice_groups,
            start=1
        ):

            print(
                f"  {index}. "
                f"{group}"
            )

    else:

        print(
            "  No clear short progression found."
        )

    print()
    print(
        "For a beginner:"
    )

    print(
        f"  {result['learning']['explanations']['progression_explanation']}"
    )

    # ========================================================
    # PRACTICE
    # ========================================================

    print()
    print("🎯 7. BEGINNER PRACTICE")
    print("-" * 72)

    print(
        f"Recommended practice speed: "
        f"{result['learning']['recommended_practice_speed']} BPM"
    )

    print()

    print(
        "Suggested approach:"
    )

    print(
        "  1. Learn each chord individually."
    )

    print(
        "  2. Practice the first chord group slowly."
    )

    print(
        "  3. Change between chords on the beat."
    )

    print(
        "  4. Increase speed when the changes become smooth."
    )

    # ========================================================
    # CURRENT LIMITATIONS
    # ========================================================

    print()
    print("ℹ️  ANALYSIS NOTE")
    print("-" * 72)

    print(
        "  Chords are AI-estimated from the audio."
    )

    print(
        "  Confidence shows how strongly the algorithm"
    )

    print(
        "  supports a detected result."
    )

    print(
        "  Song sections such as Verse and Chorus"
    )

    print(
        "  will be added with the structure analyzer."
    )

    print()
    print("=" * 72)
    print("                 Analysis complete.")
    print("=" * 72)


# ============================================================
# PROGRAM ENTRY POINT
# ============================================================

if __name__ == "__main__":

    result = analyze_song(
        AUDIO_FILE
    )

    print_analysis(
        result
    )