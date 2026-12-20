
import json
import os
from pathlib import Path


# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent


def get_configured_path(environment_variable, default_path):
    configured_value = os.environ.get(
        environment_variable,
        default_path
    )

    path = Path(configured_value)

    if not path.is_absolute():
        path = BASE_DIR / path

    return path


LYRICS_FILE = get_configured_path(
    "MUSIC1D_TRANSLITERATED_LYRICS_FILE",
    "lyrics_transliterated.json"
)

ACOUSTIC_FILE = get_configured_path(
    "MUSIC1D_WORD_TIMESTAMPS_FILE",
    "word_timestamps.json"
)

MMS_FILE = get_configured_path(
    "MUSIC1D_MMS_OUTPUT_FILE",
    "mms_word_timestamps.json"
)

OUTPUT_FILE = get_configured_path(
    "MUSIC1D_HYBRID_OUTPUT_FILE",
    "hybrid_karaoke.json"
)


# ------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------

def load_json(path):
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def get_confidence(score):
    try:
        score = float(score)
    except (TypeError, ValueError):
        return "unknown"

    if score >= 0.70:
        return "high"

    if score >= 0.50:
        return "medium"

    if score >= 0.30:
        return "low"

    return "very_low"


def get_line_number(line, fallback):
    number = line.get("line_number")

    if number is None:
        return fallback

    try:
        return int(number)
    except (TypeError, ValueError):
        return fallback


def get_line_timing(line, timing_type):
    """
    Prefer explicit acoustic line boundaries.
    Fall back to start/end for compatibility with older files.
    """
    if timing_type == "start":
        value = line.get("acoustic_start")

        if value is None:
            value = line.get("start")
    else:
        value = line.get("acoustic_end")

        if value is None:
            value = line.get("end")

    return value


# ------------------------------------------------------------
# MAIN GENERATOR
# ------------------------------------------------------------

def generate_hybrid_karaoke():

    print()
    print("=" * 60)
    print("MUSIC1D HYBRID KARAOKE GENERATOR")
    print("=" * 60)
    print()

    # --------------------------------------------------------
    # CHECK INPUT FILES
    # --------------------------------------------------------

    input_files = [
        ("Transliterated lyrics", LYRICS_FILE),
        ("Acoustic timestamps", ACOUSTIC_FILE),
        ("MMS timestamps", MMS_FILE),
    ]

    for label, path in input_files:
        if not path.is_file():
            print(f"ERROR: {label} file not found:")
            print(f"  {path}")
            return False

    try:
        lyrics_data = load_json(LYRICS_FILE)
        acoustic_data = load_json(ACOUSTIC_FILE)
        mms_data = load_json(MMS_FILE)
    except (OSError, json.JSONDecodeError) as error:
        print(f"ERROR: Could not read an input JSON file: {error}")
        return False

    lyrics_lines = lyrics_data.get("lines", [])
    acoustic_lines = acoustic_data.get("lines", [])
    mms_lines = mms_data.get("lines", [])

    print(f"Lyrics file    : {LYRICS_FILE}")
    print(f"Acoustic file  : {ACOUSTIC_FILE}")
    print(f"MMS file       : {MMS_FILE}")
    print()
    print(f"Lyrics lines   : {len(lyrics_lines)}")
    print(f"Acoustic lines : {len(acoustic_lines)}")
    print(f"MMS lines      : {len(mms_lines)}")
    print()

    if not lyrics_lines:
        print("ERROR: The lyrics file contains no lines.")
        return False

    if not acoustic_lines:
        print("ERROR: The acoustic file contains no lines.")
        return False

    if not mms_lines:
        print("ERROR: The MMS file contains no lines.")
        return False

    # --------------------------------------------------------
    # INDEX INPUT LINES BY LINE NUMBER
    # --------------------------------------------------------

    acoustic_by_number = {
        get_line_number(line, index + 1): line
        for index, line in enumerate(acoustic_lines)
    }

    mms_by_number = {
        get_line_number(line, index + 1): line
        for index, line in enumerate(mms_lines)
    }

    # --------------------------------------------------------
    # BUILD HYBRID LINES
    # --------------------------------------------------------

    hybrid_lines = []
    skipped_lines = []

    for lyric_index, lyric_line in enumerate(lyrics_lines):

        line_number = get_line_number(
            lyric_line,
            lyric_index + 1
        )

        acoustic_line = acoustic_by_number.get(line_number)
        mms_line = mms_by_number.get(line_number)

        if acoustic_line is None:
            print(
                f"WARNING: Acoustic line {line_number} not found. "
                "Skipping."
            )
            skipped_lines.append(line_number)
            continue

        if mms_line is None:
            print(
                f"WARNING: MMS line {line_number} not found. "
                "Skipping."
            )
            skipped_lines.append(line_number)
            continue

        acoustic_words = acoustic_line.get("words", [])
        mms_words = mms_line.get("words", [])

        # ----------------------------------------------------
        # BUILD WORDS
        # ----------------------------------------------------

        words = []

        for index, acoustic_word in enumerate(acoustic_words):

            word_data = {
                "word": acoustic_word.get("word", ""),
                "start": acoustic_word.get("start"),
                "end": acoustic_word.get("end"),
            }

            # MMS is attached as verification evidence only.
            if index < len(mms_words):
                mms_word = mms_words[index]
                score = mms_word.get("score")

                word_data["verification_score"] = score
                word_data["verification_confidence"] = (
                    get_confidence(score)
                )
            else:
                word_data["verification_score"] = None
                word_data["verification_confidence"] = "unknown"

            words.append(word_data)

        # ----------------------------------------------------
        # LINE-LEVEL VERIFICATION
        # ----------------------------------------------------

        mms_score = mms_line.get("average_score")

        # ----------------------------------------------------
        # BUILD HYBRID LINE
        # ----------------------------------------------------

        hybrid_line = {
            "line_number": line_number,

            "text": lyric_line.get(
                "text",
                acoustic_line.get("text", "")
            ),

            "roman_text": lyric_line.get("roman_text", ""),

            # Acoustic timing remains the primary timing source.
            "start": get_line_timing(acoustic_line, "start"),
            "end": get_line_timing(acoustic_line, "end"),

            "words": words,

            "verification": {
                "method": "MMS forced alignment",
                "score": mms_score,
                "confidence": get_confidence(mms_score),
                "is_verified_as_accurate": False,
            },

            "evidence": {
                "timing_source": "acoustic word detection",
                "verification_source": "MMS forced alignment",
                "timing_confidence": "preliminary",
                "verification_confidence": get_confidence(
                    mms_score
                ),
                "note": (
                    "MMS scores are verification signals, not proof "
                    "of accurate word timing. Review low-confidence "
                    "words and extended timing gaps."
                ),
            },
        }

        hybrid_lines.append(hybrid_line)

    # --------------------------------------------------------
    # CHECK RESULTS
    # --------------------------------------------------------

    if not hybrid_lines:
        print("ERROR: No hybrid lines could be generated.")
        return False

    total_words = sum(
        len(line["words"])
        for line in hybrid_lines
    )

    # Keep production readiness disabled until timing quality
    # has been independently evaluated.
    output_data = {
        "title": lyrics_data.get("title"),
        "artist": lyrics_data.get("artist"),
        "album": lyrics_data.get("album"),
        "language": lyrics_data.get("language"),

        "duration_seconds": lyrics_data.get(
            "duration_seconds"
        ),

        "total_lines": len(hybrid_lines),
        "total_words": total_words,
        "skipped_line_numbers": skipped_lines,

        "alignment": {
            "timing_source": "Acoustic word detection",
            "verification_source": "MMS forced alignment",
            "production_ready": False,
            "timing_quality_review_required": True,
        },

        "lines": hybrid_lines,
    }

    # --------------------------------------------------------
    # SAVE OUTPUT
    # --------------------------------------------------------

    try:
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

        with OUTPUT_FILE.open("w", encoding="utf-8") as file:
            json.dump(
                output_data,
                file,
                ensure_ascii=False,
                indent=2
            )
    except OSError as error:
        print(f"ERROR: Could not save output: {error}")
        return False

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    print()
    print("-" * 60)
    print("HYBRID KARAOKE SUMMARY")
    print("-" * 60)
    print(f"Output         : {OUTPUT_FILE}")
    print(f"Total lines    : {len(hybrid_lines)}")
    print(f"Total words    : {total_words}")
    print(f"Skipped lines  : {len(skipped_lines)}")
    print("Production ready: NO")
    print()

    print("First line:")
    print(
        json.dumps(
            hybrid_lines[0],
            ensure_ascii=False,
            indent=2
        )
    )

    print()
    print("=" * 60)
    print("DONE")
    print("=" * 60)

    return True


if __name__ == "__main__":
    success = generate_hybrid_karaoke()

    if not success:
        raise SystemExit(1)

