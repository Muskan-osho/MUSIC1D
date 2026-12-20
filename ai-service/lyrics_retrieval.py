
import json
import os
from pathlib import Path

import requests

from language_detector import detect_language


# ============================================================
# MUSIC1D - AUTOMATIC LYRICS RETRIEVAL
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


IDENTIFICATION_FILE = get_configured_path(
    "MUSIC1D_IDENTIFICATION_FILE",
    "song_identification.json"
)

OUTPUT_FILE = get_configured_path(
    "MUSIC1D_LYRICS_FILE",
    "lyrics.json"
)

LRCLIB_URL = "https://lrclib.net/api/get"

USER_AGENT = "Music1D/1.0 (student project)"


def retrieve_lyrics():
    # --------------------------------------------------------
    # CHECK IDENTIFICATION FILE
    # --------------------------------------------------------

    if not IDENTIFICATION_FILE.is_file():
        raise FileNotFoundError(
            f"Identification file not found: {IDENTIFICATION_FILE}"
        )

    # --------------------------------------------------------
    # LOAD SONG INFORMATION
    # --------------------------------------------------------

    with IDENTIFICATION_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:
        song = json.load(file)

    if not song.get("identified"):
        raise RuntimeError("Song has not been identified.")

    artist = song.get("artist")
    title = song.get("title")
    album = song.get("album")
    duration = song.get("duration_seconds")

    if not artist or not title:
        raise RuntimeError(
            "Identification must contain an artist and title."
        )

    try:
        duration = float(duration) if duration is not None else None
    except (TypeError, ValueError):
        duration = None

    # --------------------------------------------------------
    # DISPLAY
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("MUSIC1D - AUTOMATIC LYRICS RETRIEVAL")
    print("=" * 60)
    print()
    print(f"Artist   : {artist}")
    print(f"Title    : {title}")
    print(f"Album    : {album}")
    print(f"Duration : {duration} seconds")
    print()
    print("Searching LRCLIB...")
    print()

    # --------------------------------------------------------
    # CREATE SEARCH ATTEMPTS
    # --------------------------------------------------------

    simplified_artist = artist

    for separator in [",", " & ", " and ", ";"]:
        if separator in simplified_artist:
            simplified_artist = (
                simplified_artist.split(separator)[0].strip()
            )
            break

    rounded_duration = (
        round(duration) if duration is not None else None
    )

    search_attempts = [
        {
            "artist_name": artist,
            "track_name": title,
            "album_name": album,
            "duration": rounded_duration,
        }
    ]

    if simplified_artist != artist:
        search_attempts.append({
            "artist_name": simplified_artist,
            "track_name": title,
            "album_name": album,
            "duration": rounded_duration,
        })

    search_attempts.append({
        "artist_name": simplified_artist,
        "track_name": title,
        "album_name": None,
        "duration": None,
    })

    # --------------------------------------------------------
    # LRCLIB REQUEST
    # --------------------------------------------------------

    headers = {"User-Agent": USER_AGENT}

    data = None
    successful_params = None

    with requests.Session() as session:
        for attempt_number, params in enumerate(
            search_attempts,
            start=1
        ):
            print(
                f"Attempt {attempt_number}: "
                f"{params['artist_name']} - "
                f"{params['track_name']}"
            )

            if params.get("album_name"):
                print(f"Album: {params['album_name']}")

            print()

            try:
                response = session.get(
                    LRCLIB_URL,
                    params=params,
                    headers=headers,
                    timeout=20
                )
            except requests.RequestException as error:
                print(f"Request error: {error}")
                print()
                continue

            if response.status_code == 404:
                print("Not found.")
                print()
                continue

            if response.status_code != 200:
                print(
                    f"LRCLIB returned HTTP "
                    f"{response.status_code}"
                )
                print(response.text[:500])
                print()
                continue

            try:
                candidate = response.json()
            except ValueError:
                print("Invalid JSON received.")
                print()
                continue

            if (
                candidate.get("plainLyrics")
                or candidate.get("syncedLyrics")
            ):
                data = candidate
                successful_params = params

                print("Lyrics found!")
                print()
                break

    # --------------------------------------------------------
    # HANDLE FAILURE
    # --------------------------------------------------------

    if data is None:
        print("=" * 60)
        print("LYRICS NOT FOUND")
        print("=" * 60)
        print()
        print("All LRCLIB search attempts failed.")
        raise RuntimeError("Lyrics not found on LRCLIB.")

    # --------------------------------------------------------
    # PARSE RESPONSE
    # --------------------------------------------------------

    plain_lyrics = data.get("plainLyrics")
    synced_lyrics = data.get("syncedLyrics")
    instrumental = data.get("instrumental", False)
    has_word_sync = data.get("hasWordSync", False)

    # --------------------------------------------------------
    # LANGUAGE DETECTION
    # --------------------------------------------------------

    language_result = detect_language(plain_lyrics or "")

    language_code = language_result.get("language_code")
    language_name = language_result.get("language")
    language_confidence = language_result.get("confidence", 0)

    # --------------------------------------------------------
    # PARSE SYNCHRONIZED LYRICS
    # --------------------------------------------------------

    timed_lines = []

    if synced_lyrics:
        for raw_line in synced_lyrics.splitlines():
            line = raw_line.strip()

            if not line or not line.startswith("["):
                continue

            try:
                closing_bracket = line.find("]")

                if closing_bracket == -1:
                    continue

                timestamp = line[1:closing_bracket]
                parts = timestamp.split(":")

                if len(parts) != 2:
                    continue

                minutes = int(parts[0])
                seconds = float(parts[1])

                start = minutes * 60 + seconds
                text = line[closing_bracket + 1:].strip()

                if not text:
                    continue

                timed_lines.append({
                    "start": round(start, 3),
                    "text": text,
                })

            except (ValueError, IndexError):
                continue

    # --------------------------------------------------------
    # CREATE END TIMES
    # --------------------------------------------------------

    for index, line in enumerate(timed_lines):
        if index + 1 < len(timed_lines):
            end = timed_lines[index + 1]["start"]
        else:
            end = duration or (line["start"] + 5)

        line["end"] = round(end, 3)

    # --------------------------------------------------------
    # FINAL LYRICS DATA
    # --------------------------------------------------------

    output = {
        "artist": data.get(
            "artistName",
            successful_params["artist_name"]
        ),
        "title": data.get("trackName", title),
        "album": data.get("albumName", album),
        "duration_seconds": duration,
        "language": language_code,
        "language_name": language_name,
        "language_confidence": language_confidence,
        "instrumental": instrumental,
        "has_word_sync": has_word_sync,
        "source": "LRCLIB",
        "search_artist": successful_params["artist_name"],
        "search_title": successful_params["track_name"],
        "search_album": successful_params.get("album_name"),
        "plain_lyrics": plain_lyrics,
        "synced": bool(synced_lyrics),
        "lines": timed_lines,
    }

    # --------------------------------------------------------
    # SAVE OUTPUT
    # --------------------------------------------------------

    try:
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

        with OUTPUT_FILE.open("w", encoding="utf-8") as file:
            json.dump(
                output,
                file,
                indent=4,
                ensure_ascii=False
            )
    except OSError as error:
        raise RuntimeError(
            f"Could not save lyrics to {OUTPUT_FILE}: {error}"
        ) from error

    # --------------------------------------------------------
    # RESULT
    # --------------------------------------------------------

    print("=" * 60)
    print("LYRICS FOUND")
    print("=" * 60)
    print()
    print(f"Title       : {output['title']}")
    print(f"Artist      : {output['artist']}")
    print(f"Album       : {output['album']}")
    print("Source      : LRCLIB")
    print(f"Language    : {language_name}")
    print(f"Language Code: {language_code}")
    print(f"Language Confidence: {language_confidence}")
    print(f"Synced      : {bool(synced_lyrics)}")
    print(f"Word Sync   : {has_word_sync}")
    print(f"Lyrics Lines: {len(timed_lines)}")
    print()
    print(f"Matched using: {successful_params['artist_name']}")
    print(f"Saved: {OUTPUT_FILE}")
    print()
    print("=" * 60)
    print("LYRICS RETRIEVAL COMPLETE")
    print("=" * 60)

    return output


if __name__ == "__main__":
    retrieve_lyrics()

