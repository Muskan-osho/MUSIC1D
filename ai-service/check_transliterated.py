import json
from pathlib import Path


# ============================================================
# MUSIC1D - CHECK TRANSLITERATED LYRICS
# ============================================================

FILE = Path("lyrics_transliterated.json")


if not FILE.exists():

    print("ERROR: lyrics_transliterated.json not found.")

else:

    with FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        data = json.load(file)

    lines = data.get("lines", [])

    print("=" * 60)
    print("MUSIC1D TRANSLITERATED LYRICS CHECK")
    print("=" * 60)

    print()
    print("File         :", FILE)
    print("Language     :", data.get("language"))
    print("Total lines  :", len(lines))

    print()
    print("Transliteration metadata:")
    print(data.get("transliteration"))

    print()
    print("First 51 lines:")

    for index, line in enumerate(lines[:51], start=1):

        print()
        print(
            f"{index:02d}. Original : "
            f"{line.get('text', '')}"
        )

        print(
            f"    Roman    : "
            f"{line.get('roman_text', '')}"
        )

    # --------------------------------------------------------
    # Validate roman_text
    # --------------------------------------------------------

    missing = []

    for index, line in enumerate(lines, start=1):

        if "roman_text" not in line:
            missing.append(index)

    print()
    print("=" * 60)

    if missing:

        print(
            "WARNING: Missing roman_text on lines:",
            missing
        )

    else:

        print("SUCCESS: All lines contain roman_text.")

    print("=" * 60)