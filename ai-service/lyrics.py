from pathlib import Path


LYRICS_FILE = Path("test-audio/test-song-lyrics.txt")


def load_lyrics(lyrics_file):
    """
    Load lyrics from a text file.
    Empty lines are ignored.
    """

    text = Path(lyrics_file).read_text(
        encoding="utf-8"
    )

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    return lines


if __name__ == "__main__":

    lyrics = load_lyrics(
        LYRICS_FILE
    )

    print()
    print("=" * 60)
    print("MUSIC1D LYRICS")
    print("=" * 60)

    print(
        f"Total lyric lines: {len(lyrics)}"
    )

    print()

    for number, line in enumerate(
        lyrics,
        start=1
    ):
        print(
            f"{number:02d}. {line}"
        )

    print()
    print("=" * 60)