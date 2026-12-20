
import json
import os
from pathlib import Path

from transliteration import transliterate_text


# ============================================================
# MUSIC1D - GENERATE TRANSLITERATED LYRICS
# ============================================================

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


INPUT_FILE = get_configured_path(
    "MUSIC1D_LYRICS_FILE",
    "lyrics.json"
)

OUTPUT_FILE = get_configured_path(
    "MUSIC1D_TRANSLITERATED_LYRICS_FILE",
    "lyrics_transliterated.json"
)


# ============================================================
# MAIN
# ============================================================

def generate_transliterated_lyrics():

    print()
    print("=" * 60)
    print("MUSIC1D TRANSLITERATED LYRICS")
    print("=" * 60)
    print()

    # --------------------------------------------------------
    # CHECK INPUT
    # --------------------------------------------------------

    if not INPUT_FILE.is_file():
        print(f"ERROR: Input file not found: {INPUT_FILE}")
        return False

    # --------------------------------------------------------
    # LOAD ORIGINAL LYRICS
    # --------------------------------------------------------

    try:
        with INPUT_FILE.open(
            "r",
            encoding="utf-8"
        ) as file:
            data = json.load(file)

    except (json.JSONDecodeError, OSError) as error:
        print(f"ERROR: Could not read lyrics JSON: {error}")
        return False

    # --------------------------------------------------------
    # VALIDATE LANGUAGE
    # --------------------------------------------------------

    language_code = data.get("language", "")

    if not language_code:
        print("ERROR: No language code found in lyrics JSON.")
        return False

    # --------------------------------------------------------
    # VALIDATE LINES
    # --------------------------------------------------------

    lines = data.get("lines", [])

    if not lines:
        print("ERROR: No lyric lines found in lyrics JSON.")
        return False

    # --------------------------------------------------------
    # CREATE OUTPUT COPY
    # Original lyrics file is never modified.
    # --------------------------------------------------------

    output_data = data.copy()
    output_lines = []

    # --------------------------------------------------------
    # TRANSLITERATE EVERY LINE
    # --------------------------------------------------------

    for index, line in enumerate(lines, start=1):

        if not isinstance(line, dict):
            print(
                f"WARNING: Invalid lyric line at position "
                f"{index}; skipping."
            )
            continue

        new_line = line.copy()
        original_text = line.get("text", "")

        if not isinstance(original_text, str):
            original_text = ""

        roman_text = transliterate_text(
            original_text,
            language_code
        )

        new_line["roman_text"] = roman_text
        output_lines.append(new_line)

    if not output_lines:
        print("ERROR: No lines could be transliterated.")
        return False

    # --------------------------------------------------------
    # ADD TRANSLITERATION METADATA
    # --------------------------------------------------------

    output_data["lines"] = output_lines

    output_data["transliteration"] = {
        "enabled": True,
        "language": language_code,
        "system": (
            "Aksharamukha + Music1D Roman Hindi normalization"
        ),
        "source_file": str(INPUT_FILE),
        "output_file": str(OUTPUT_FILE),
        "line_count": len(output_lines),
    }

    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    try:
        OUTPUT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with OUTPUT_FILE.open(
            "w",
            encoding="utf-8"
        ) as file:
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
    # RESULT
    # --------------------------------------------------------

    print(f"Input       : {INPUT_FILE}")
    print(f"Output      : {OUTPUT_FILE}")
    print(f"Language    : {language_code}")
    print(f"Total lines : {len(output_lines)}")
    print()
    print("First 5 lines:")

    for index, line in enumerate(output_lines[:5], start=1):
        print()
        print(f"{index:02d}. Original : {line.get('text', '')}")
        print(f"    Roman    : {line.get('roman_text', '')}")

    print()
    print("=" * 60)
    print("DONE")
    print("=" * 60)

    return True


if __name__ == "__main__":
    if not generate_transliterated_lyrics():
        raise SystemExit(1)