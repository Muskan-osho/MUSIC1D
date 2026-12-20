from lingua import Language, LanguageDetectorBuilder
import re


# ============================================================
# MUSIC1D - LANGUAGE DETECTOR
# ============================================================

SUPPORTED_LANGUAGES = [
    Language.ENGLISH,
    Language.HINDI,
    Language.BENGALI,
    Language.PUNJABI,
    Language.URDU,
    Language.TAMIL,
    Language.TELUGU,
    Language.MARATHI,
    Language.GUJARATI,
]


# ============================================================
# BUILD DETECTOR
# ============================================================

DETECTOR = (
    LanguageDetectorBuilder
    .from_languages(*SUPPORTED_LANGUAGES)
    .build()
)


# ============================================================
# LANGUAGE CODE MAP
# ============================================================

LANGUAGE_CODES = {
    Language.ENGLISH: "en",
    Language.HINDI: "hi",
    Language.BENGALI: "bn",
    Language.PUNJABI: "pa",
    Language.URDU: "ur",
    Language.TAMIL: "ta",
    Language.TELUGU: "te",
    Language.MARATHI: "mr",
    Language.GUJARATI: "gu",
}


# ============================================================
# ROMANIZED HINDI WORDS
# ============================================================
#
# These are common Hindi words frequently found in
# Romanized Hindi lyrics.
#
# This is intentionally conservative. We don't want to
# classify normal English lyrics as Hindi just because
# one word happens to look similar.
#

ROMANIZED_HINDI_WORDS = {
    "hai",
    "hain",
    "ho",
    "hun",
    "houn",
    "tha",
    "thi",
    "the",
    "tu",
    "tum",
    "tera",
    "teri",
    "tere",
    "mera",
    "meri",
    "mere",
    "hum",
    "ham",
    "aap",
    "mujhe",
    "mujh",
    "tujhe",
    "tujh",
    "kya",
    "kyun",
    "kyunki",
    "kaise",
    "kaisa",
    "kaisi",
    "kab",
    "kahan",
    "kahaan",
    "yahaan",
    "yahan",
    "wahan",
    "woh",
    "yeh",
    "ye",
    "jo",
    "jise",
    "jisko",
    "jiska",
    "jinki",
    "jinke",
    "bin",
    "bina",
    "dil",
    "dilse",
    "dilko",
    "pyaar",
    "pyar",
    "ishq",
    "mohabbat",
    "zindagi",
    "jeena",
    "marna",
    "jaan",
    "jaana",
    "aaja",
    "aao",
    "jao",
    "chalo",
    "chal",
    "mere",
    "saath",
    "sath",
    "liye",
    "liya",
    "diya",
    "de",
    "do",
    "le",
    "lo",
    "mujhse",
    "tujhse",
    "apna",
    "apni",
    "apne",
    "sab",
    "kuch",
    "koi",
    "koyi",
    "ka",
    "ke",
    "ki",
    "ko",
    "se",
    "mein",
    "main",
    "me",
    "par",
    "pe",
    "aur",
    "ya",
    "nahi",
    "nahin",
    "mat",
    "mera",
    "meri",
    "mere",
    "teri",
    "tera",
    "tere",
    "tumse",
    "tumko",
    "tumhe",
    "tumhari",
    "tumhara",
    "hamara",
    "hamari",
    "hamare",
}


# ============================================================
# ROMANIZED HINDI DETECTION
# ============================================================

def detect_romanized_hindi(text):
    """
    Detect likely Romanized Hindi.

    Returns:
        confidence between 0 and 1
        or 0 when there is not enough evidence.
    """

    words = re.findall(
        r"[a-zA-Z]+",
        text.lower()
    )

    if not words:
        return 0.0

    hindi_matches = sum(
        1
        for word in words
        if word in ROMANIZED_HINDI_WORDS
    )

    if hindi_matches == 0:
        return 0.0

    ratio = hindi_matches / len(words)

    # Strong evidence:
    # multiple Hindi words in a short lyric.
    if hindi_matches >= 3:
        return min(
            0.70 + (ratio * 0.30),
            0.99
        )

    if hindi_matches == 2:
        return min(
            0.60 + (ratio * 0.30),
            0.90
        )

    return min(
        0.50 + (ratio * 0.20),
        0.70
    )


# ============================================================
# SCRIPT DETECTION
# ============================================================

def has_native_indic_script(text):

    for character in text:

        code = ord(character)

        # Devanagari
        if 0x0900 <= code <= 0x097F:
            return True

        # Bengali
        if 0x0980 <= code <= 0x09FF:
            return True

        # Gujarati
        if 0x0A80 <= code <= 0x0AFF:
            return True

        # Gurmukhi
        if 0x0A00 <= code <= 0x0A7F:
            return True

        # Tamil
        if 0x0B80 <= code <= 0x0BFF:
            return True

        # Telugu
        if 0x0C00 <= code <= 0x0C7F:
            return True

        # Malayalam
        if 0x0D00 <= code <= 0x0D7F:
            return True

    return False


# ============================================================
# DETECT LANGUAGE
# ============================================================

def detect_language(text):

    if not text:
        return None

    text = text.strip()

    if not text:
        return None

    try:

        # ----------------------------------------------------
        # First: check Romanized Hindi
        # ----------------------------------------------------

        romanized_hindi_confidence = (
            detect_romanized_hindi(text)
        )

        # ----------------------------------------------------
        # Native-script text
        # ----------------------------------------------------

        if has_native_indic_script(text):

            language = (
                DETECTOR.detect_language_of(text)
            )

            if language is None:
                return None

            confidence = (
                DETECTOR.compute_language_confidence(
                    text,
                    language
                )
            )

            return {
                "language": language.name.title(),
                "language_code": LANGUAGE_CODES.get(
                    language
                ),
                "confidence": round(
                    float(confidence),
                    4
                )
            }

        # ----------------------------------------------------
        # Romanized Hindi
        # ----------------------------------------------------

        if romanized_hindi_confidence > 0:

            return {
                "language": "Hindi",
                "language_code": "hi",
                "confidence": round(
                    romanized_hindi_confidence,
                    4
                )
            }

        # ----------------------------------------------------
        # Normal Lingua detection
        # ----------------------------------------------------

        language = (
            DETECTOR.detect_language_of(text)
        )

        if language is None:
            return None

        confidence = (
            DETECTOR.compute_language_confidence(
                text,
                language
            )
        )

        return {
            "language": language.name.title(),
            "language_code": LANGUAGE_CODES.get(
                language
            ),
            "confidence": round(
                float(confidence),
                4
            )
        }

    except Exception as error:

        return {
            "language": None,
            "language_code": None,
            "confidence": 0,
            "error": str(error)
        }


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    print()
    print("=" * 60)
    print("MUSIC1D - LANGUAGE DETECTOR TEST")
    print("=" * 60)

    tests = [

        # Romanized Hindi
        "Oh humdum bin tere kya jeena",

        # English
        "Hello, how are you today?",

        # Hindi
        "तुम मेरे साथ हो",

        # Bengali
        "আমি তোমাকে ভালোবাসি",

        # More Romanized Hindi
        "Mera dil tumhare bina nahi lagta",
    ]

    for text in tests:

        result = detect_language(text)

        print()
        print(f"Text   : {text}")
        print(f"Result : {result}")

    print()
    print("=" * 60)
    print("LANGUAGE DETECTION TEST COMPLETE")
    print("=" * 60)