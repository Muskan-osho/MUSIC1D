import json
from pathlib import Path


# ============================================================
# MUSIC1D - FINAL WORD TIMESTAMP REFINEMENT V2
# ============================================================
#
# Combines:
#
#   LRCLIB lyric timing
#   +
#   acoustic / vocal-energy timing
#   +
#   MMS forced alignment
#
# Output:
#
#   final_word_timestamps.json
#
# Existing files are NEVER modified.
#
# ============================================================


LYRICS_FILE = Path("lyrics.json")
ACOUSTIC_FILE = Path("word_timestamps.json")
MMS_FILE = Path("mms_word_timestamps.json")

OUTPUT_FILE = Path("final_word_timestamps.json")


# ============================================================
# TEST MODE
# ============================================================

TEST_LINES = 51


# ============================================================
# CONFIDENCE SETTINGS
# ============================================================

HIGH_CONFIDENCE = 0.55
MEDIUM_CONFIDENCE = 0.25


# ============================================================
# TIMING SETTINGS
# ============================================================

MIN_WORD_DURATION = 0.04

# MMS timing that is extremely short is usually unreliable.
MIN_MMS_DURATION = 0.035

# If MMS timing is much longer than acoustic timing,
# it becomes suspicious.
MAX_DURATION_MULTIPLIER = 2.5


# ============================================================
# LOAD JSON
# ============================================================

def load_json(path):

    with open(
        path,
        "r",
        encoding="utf-8"
    ) as f:

        return json.load(f)


lyrics_data = load_json(
    LYRICS_FILE
)

acoustic_data = load_json(
    ACOUSTIC_FILE
)

mms_data = load_json(
    MMS_FILE
)


lyrics_lines = lyrics_data["lines"]
acoustic_lines = acoustic_data["lines"]
mms_lines = mms_data["lines"]


# ============================================================
# HEADER
# ============================================================

print("=" * 60)
print("MUSIC1D - FINAL WORD TIMESTAMP REFINEMENT V2")
print("=" * 60)

print(
    f"Lyric lines:    {len(lyrics_lines)}"
)

print(
    f"Acoustic lines: {len(acoustic_lines)}"
)

print(
    f"MMS lines:      {len(mms_lines)}"
)

print()


# ============================================================
# HELPERS
# ============================================================

def clamp(
    value,
    minimum,
    maximum
):

    return max(
        minimum,
        min(
            value,
            maximum
        )
    )


# ============================================================
# GET WORDS
# ============================================================

def get_words(line):

    return line.get(
        "words",
        []
    )


# ============================================================
# ACOUSTIC LINE BOUNDARY
# ============================================================

def get_acoustic_boundary(
    lyric_line,
    acoustic_line
):

    lyric_start = float(
        lyric_line.get(
            "start",
            0.0
        )
    )

    lyric_end = float(
        lyric_line.get(
            "end",
            lyric_start
        )
    )


    acoustic_start = acoustic_line.get(
        "acoustic_start"
    )

    acoustic_end = acoustic_line.get(
        "acoustic_end"
    )


    # --------------------------------------------------------
    # Explicit acoustic boundaries
    # --------------------------------------------------------

    if (
        acoustic_start is not None
        and
        acoustic_end is not None
    ):

        acoustic_start = float(
            acoustic_start
        )

        acoustic_end = float(
            acoustic_end
        )


    else:

        acoustic_words = get_words(
            acoustic_line
        )


        if acoustic_words:

            acoustic_start = min(
                float(
                    word.get(
                        "start",
                        lyric_start
                    )
                )
                for word in acoustic_words
            )

            acoustic_end = max(
                float(
                    word.get(
                        "end",
                        lyric_end
                    )
                )
                for word in acoustic_words
            )

        else:

            acoustic_start = lyric_start
            acoustic_end = lyric_end


    extended_gap = bool(
        acoustic_line.get(
            "extended_gap",
            False
        )
    )


    # --------------------------------------------------------
    # Extended LRCLIB interval:
    #
    # Use actual vocal region.
    # --------------------------------------------------------

    if extended_gap:

        line_start = acoustic_start
        line_end = acoustic_end

    else:

        line_start = max(
            lyric_start,
            acoustic_start
        )

        line_end = min(
            lyric_end,
            acoustic_end
        )


    if line_end <= line_start:

        line_start = lyric_start
        line_end = lyric_end


    return (
        line_start,
        line_end,
        extended_gap
    )


# ============================================================
# GET ACOUSTIC WORD
# ============================================================

def get_acoustic_word(
    index,
    acoustic_words
):

    if index >= len(
        acoustic_words
    ):

        return None


    return acoustic_words[index]


# ============================================================
# VALIDATE MMS TIMING
# ============================================================

def validate_mms_timing(
    mms_word,
    acoustic_word,
    line_start,
    line_end
):

    if not mms_word:

        return False


    score = float(
        mms_word.get(
            "score",
            0.0
        )
    )


    mms_start = float(
        mms_word.get(
            "start",
            line_start
        )
    )

    mms_end = float(
        mms_word.get(
            "end",
            mms_start
        )
    )


    mms_duration = (
        mms_end
        -
        mms_start
    )


    # --------------------------------------------------------
    # Basic validity
    # --------------------------------------------------------

    if mms_end <= mms_start:

        return False


    if mms_duration < MIN_MMS_DURATION:

        return False


    # --------------------------------------------------------
    # MMS must have some confidence.
    # --------------------------------------------------------

    if score < MEDIUM_CONFIDENCE:

        return False


    # --------------------------------------------------------
    # Acoustic comparison
    # --------------------------------------------------------

    if acoustic_word:

        acoustic_start = float(
            acoustic_word.get(
                "start",
                line_start
            )
        )

        acoustic_end = float(
            acoustic_word.get(
                "end",
                line_end
            )
        )


        acoustic_duration = (
            acoustic_end
            -
            acoustic_start
        )


        if acoustic_duration > 0:

            if (
                mms_duration
                >
                acoustic_duration
                *
                MAX_DURATION_MULTIPLIER
            ):

                return False


    # --------------------------------------------------------
    # MMS cannot be completely outside the acoustic line.
    # --------------------------------------------------------

    if mms_end < line_start:

        return False


    if mms_start > line_end:

        return False


    return True


# ============================================================
# CREATE ACOUSTIC TIMING
# ============================================================

def acoustic_timing(
    acoustic_word,
    line_start,
    line_end
):

    if not acoustic_word:

        return (
            line_start,
            line_end
        )


    start = float(
        acoustic_word.get(
            "start",
            line_start
        )
    )

    end = float(
        acoustic_word.get(
            "end",
            line_end
        )
    )


    start = clamp(
        start,
        line_start,
        line_end
    )

    end = clamp(
        end,
        start,
        line_end
    )


    return (
        start,
        end
    )


# ============================================================
# REFINE WORD
# ============================================================

def refine_word(
    index,
    mms_word,
    acoustic_word,
    line_start,
    line_end
):

    # --------------------------------------------------------
    # Acoustic baseline
    # --------------------------------------------------------

    (
        acoustic_start,
        acoustic_end
    ) = acoustic_timing(
        acoustic_word,
        line_start,
        line_end
    )


    # --------------------------------------------------------
    # MMS data
    # --------------------------------------------------------

    mms_start = float(
        mms_word.get(
            "start",
            acoustic_start
        )
    )

    mms_end = float(
        mms_word.get(
            "end",
            acoustic_end
        )
    )

    score = float(
        mms_word.get(
            "score",
            0.0
        )
    )


    mms_start = clamp(
        mms_start,
        line_start,
        line_end
    )

    mms_end = clamp(
        mms_end,
        mms_start,
        line_end
    )


    valid_mms = validate_mms_timing(
        mms_word,
        acoustic_word,
        line_start,
        line_end
    )


    # ========================================================
    # HIGH CONFIDENCE
    # ========================================================

    if (
        valid_mms
        and
        score >= HIGH_CONFIDENCE
    ):

        # ----------------------------------------------------
        # Mostly trust MMS.
        #
        # But keep a small amount of acoustic influence.
        # ----------------------------------------------------

        final_start = (
            mms_start * 0.80
            +
            acoustic_start * 0.20
        )

        final_end = (
            mms_end * 0.80
            +
            acoustic_end * 0.20
        )

        timing_source = "mms-high"

        confidence_level = "high"


    # ========================================================
    # MEDIUM CONFIDENCE
    # ========================================================

    elif valid_mms:

        final_start = (
            mms_start * 0.55
            +
            acoustic_start * 0.45
        )

        final_end = (
            mms_end * 0.55
            +
            acoustic_end * 0.45
        )

        timing_source = "mms-acoustic"

        confidence_level = "medium"


    # ========================================================
    # LOW CONFIDENCE / INVALID MMS
    # ========================================================

    else:

        final_start = acoustic_start
        final_end = acoustic_end

        timing_source = "acoustic"

        confidence_level = "low"


    # --------------------------------------------------------
    # Clamp
    # --------------------------------------------------------

    final_start = clamp(
        final_start,
        line_start,
        line_end
    )

    final_end = clamp(
        final_end,
        final_start,
        line_end
    )


    # --------------------------------------------------------
    # Minimum duration
    # --------------------------------------------------------

    if (
        final_end
        -
        final_start
        <
        MIN_WORD_DURATION
    ):

        possible_end = (
            final_start
            +
            MIN_WORD_DURATION
        )


        final_end = min(
            possible_end,
            line_end
        )


    return {

        "word":
            mms_word.get(
                "word",
                acoustic_word.get(
                    "word",
                    ""
                )
                if acoustic_word
                else ""
            ),

        "romanized":
            mms_word.get(
                "romanized",
                ""
            ),

        "start":
            round(
                final_start,
                3
            ),

        "end":
            round(
                final_end,
                3
            ),

        "mms_score":
            round(
                score,
                4
            ),

        "timing_source":
            timing_source,

        "confidence_level":
            confidence_level

    }


# ============================================================
# FIX ONLY TRUE OVERLAPS
# ============================================================
#
# IMPORTANT:
#
# We DO NOT remove natural gaps.
#
# If:
#
# word A = 1.0 → 1.5
# word B = 1.8 → 2.2
#
# the 0.3 second gap is preserved.
#
# We only repair:
#
# word A = 1.0 → 2.0
# word B = 1.8 → 2.2
#
# ============================================================

def fix_overlaps(
    words,
    line_start,
    line_end
):

    if not words:

        return words


    for i in range(
        len(words) - 1
    ):

        current = words[i]
        next_word = words[i + 1]


        current_start = float(
            current["start"]
        )

        current_end = float(
            current["end"]
        )

        next_start = float(
            next_word["start"]
        )

        next_end = float(
            next_word["end"]
        )


        if current_end > next_start:

            boundary = (
                current_end
                +
                next_start
            ) / 2


            boundary = clamp(
                boundary,
                current_start,
                next_end
            )


            current["end"] = round(
                boundary,
                3
            )

            next_word["start"] = round(
                boundary,
                3
            )


    # --------------------------------------------------------
    # Final safety
    # --------------------------------------------------------

    for word in words:

        start = clamp(
            float(word["start"]),
            line_start,
            line_end
        )

        end = clamp(
            float(word["end"]),
            start,
            line_end
        )


        word["start"] = round(
            start,
            3
        )

        word["end"] = round(
            end,
            3
        )


    return words


# ============================================================
# PROCESS LINE
# ============================================================

def process_line(
    index,
    lyric_line,
    acoustic_line,
    mms_line
):

    # --------------------------------------------------------
    # Correct line number
    # --------------------------------------------------------

    line_number = index + 1


    text = lyric_line.get(
        "text",
        ""
    )


    lyric_start = float(
        lyric_line.get(
            "start",
            0.0
        )
    )

    lyric_end = float(
        lyric_line.get(
            "end",
            lyric_start
        )
    )


    (
        vocal_start,
        vocal_end,
        extended_gap
    ) = get_acoustic_boundary(
        lyric_line,
        acoustic_line
    )


    acoustic_words = get_words(
        acoustic_line
    )

    mms_words = get_words(
        mms_line
    )


    final_words = []


    # --------------------------------------------------------
    # Use MMS words as the master word list.
    # --------------------------------------------------------

    for word_index, mms_word in enumerate(
        mms_words
    ):

        acoustic_word = get_acoustic_word(
            word_index,
            acoustic_words
        )


        final_word = refine_word(
            word_index,
            mms_word,
            acoustic_word,
            vocal_start,
            vocal_end
        )


        final_words.append(
            final_word
        )


    # --------------------------------------------------------
    # If MMS has no words, fall back to acoustic.
    # --------------------------------------------------------

    if not final_words:

        for acoustic_word in acoustic_words:

            start = clamp(
                float(
                    acoustic_word.get(
                        "start",
                        vocal_start
                    )
                ),
                vocal_start,
                vocal_end
            )

            end = clamp(
                float(
                    acoustic_word.get(
                        "end",
                        vocal_end
                    )
                ),
                start,
                vocal_end
            )


            final_words.append({

                "word":
                    acoustic_word.get(
                        "word",
                        ""
                    ),

                "romanized":
                    "",

                "start":
                    round(
                        start,
                        3
                    ),

                "end":
                    round(
                        end,
                        3
                    ),

                "mms_score":
                    0.0,

                "timing_source":
                    "acoustic",

                "confidence_level":
                    "low"

            })


    # --------------------------------------------------------
    # Repair only real overlaps.
    # --------------------------------------------------------

    final_words = fix_overlaps(
        final_words,
        vocal_start,
        vocal_end
    )


    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    if final_words:

        average_score = (
            sum(
                word["mms_score"]
                for word in final_words
            )
            /
            len(final_words)
        )

    else:

        average_score = 0.0


    source_counts = {

        "mms-high": 0,

        "mms-acoustic": 0,

        "acoustic": 0

    }


    for word in final_words:

        source = word[
            "timing_source"
        ]


        if source in source_counts:

            source_counts[source] += 1


    # --------------------------------------------------------
    # Output
    # --------------------------------------------------------

    return {

        "line_number":
            line_number,

        "text":
            text,

        "start":
            round(
                lyric_start,
                3
            ),

        "end":
            round(
                lyric_end,
                3
            ),

        "vocal_start":
            round(
                vocal_start,
                3
            ),

        "vocal_end":
            round(
                vocal_end,
                3
            ),

        "extended_gap":
            extended_gap,

        "average_mms_score":
            round(
                average_score,
                4
            ),

        "timing_sources":
            source_counts,

        "words":
            final_words

    }


# ============================================================
# PROCESS
# ============================================================

results = []


lines_to_process = min(
    TEST_LINES,
    len(lyrics_lines),
    len(acoustic_lines),
    len(mms_lines)
)


print(
    f"Lines to process: "
    f"{lines_to_process}"
)

print()


for index in range(
    lines_to_process
):

    lyric_line = lyrics_lines[index]

    acoustic_line = acoustic_lines[index]

    mms_line = mms_lines[index]


    result = process_line(
        index,
        lyric_line,
        acoustic_line,
        mms_line
    )


    results.append(
        result
    )


    print(
        f"{result['line_number']:02d}/"
        f"{len(lyrics_lines):02d} "
        f"{result['start']:.2f} → "
        f"{result['end']:.2f}"
    )


    print(
        f"   Words: "
        f"{len(result['words'])}"
    )


    print(
        f"   MMS score: "
        f"{result['average_mms_score']:.3f}"
    )


    print(
        f"   Vocal range: "
        f"{result['vocal_start']:.3f} → "
        f"{result['vocal_end']:.3f}"
    )


    print(
        f"   Sources: "
        f"{result['timing_sources']}"
    )


    for word in result["words"]:

        print(
            f"      "
            f"{word['word']} "
            f"{word['start']:.3f} → "
            f"{word['end']:.3f} "
            f"[{word['timing_source']}]"
        )


    print()


# ============================================================
# FINAL OUTPUT
# ============================================================

output = {

    "song":
        lyrics_data.get(
            "title",
            "Unknown"
        ),

    "artist":
        lyrics_data.get(
            "artist",
            "Unknown"
        ),

    "album":
        lyrics_data.get(
            "album",
            "Unknown"
        ),

    "duration_seconds":
        lyrics_data.get(
            "duration_seconds",
            0
        ),

    "language":
        "hi",

    "method":
        "LRCLIB + acoustic vocal timing + MMS forced alignment + confidence refinement V2",

    "sources": [

        "lyrics.json",

        "word_timestamps.json",

        "mms_word_timestamps.json"

    ],

    "lines_processed":
        lines_to_process,

    "total_lyrics_lines":
        len(lyrics_lines),

    "production_ready":
        False,

    "lines":
        results

}


# ============================================================
# WRITE
# ============================================================

with open(
    OUTPUT_FILE,
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        output,
        f,
        ensure_ascii=False,
        indent=2
    )


# ============================================================
# SUMMARY
# ============================================================

print("=" * 60)

print(
    "REFINEMENT V2 COMPLETE"
)

print("=" * 60)

print(
    f"Lines processed: "
    f"{lines_to_process}"
)

print(
    f"Output: "
    f"{OUTPUT_FILE}"
)

print(
    "Production ready: NO"
)

print("=" * 60)