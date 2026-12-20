
import os
import json
import time
import subprocess
import requests
import acoustid

from pathlib import Path
from dotenv import load_dotenv


# ============================================================
# MUSIC1D - AUTOMATIC SONG IDENTIFICATION
# AcoustID + MusicBrainz
# Original recording verification
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DEFAULT_AUDIO_FILE = BASE_DIR / "test-audio" / "test-song.mp3"
DEFAULT_FPCALC = BASE_DIR / "tools" / "fpcalc.exe"
DEFAULT_OUTPUT_FILE = BASE_DIR / "song_identification.json"

MUSICBRAINZ_URL = "https://musicbrainz.org/ws/2/recording"
USER_AGENT = "Music1D/1.0 (student project)"

TIMEOUT = 30
MAX_METADATA_ATTEMPTS = 4
RETRY_DELAYS = [3, 6, 10]

MAX_CANDIDATES = 8
TIE_TOLERANCE = 0.005
MUSICBRAINZ_REQUEST_INTERVAL = 1.1

SOURCE = "AcoustID + MusicBrainz"


# ============================================================
# CONFIDENCE HELPER
# ============================================================

def get_confidence_label(score):

    score = float(score or 0)

    if score >= 0.90:
        return "High"
    if score >= 0.70:
        return "Medium"
    if score >= 0.50:
        return "Low"

    return "Very Low"


# ============================================================
# RESULT HELPER
# ============================================================

def make_result(
    audio_file,
    identified=False,
    artist=None,
    title=None,
    album=None,
    recording_id=None,
    match_score=0,
    duration_seconds=None,
    error=None,
    metadata_retrieved=False,
    metadata_source=None,
    acoustid_match_found=False,
    ambiguous=False,
    identification_status="not_identified"
):

    return {
        "identified": identified,
        "acoustid_match_found": acoustid_match_found,
        "metadata_retrieved": metadata_retrieved,
        "metadata_source": metadata_source,
        "identification_status": identification_status,
        "ambiguous": ambiguous,
        "artist": artist,
        "title": title,
        "album": album,
        "recording_id": recording_id,
        "match_score": round(float(match_score or 0), 4),
        "confidence_label": get_confidence_label(match_score),
        "duration_seconds": duration_seconds,
        "source": SOURCE,
        "audio_file": str(audio_file),
        "error": error
    }


# ============================================================
# MUSICBRAINZ METADATA HELPERS
# ============================================================

def get_artist_name(artist_credit):

    parts = []

    for item in artist_credit or []:

        if not isinstance(item, dict):
            continue

        artist = item.get("artist", {})
        name = item.get("name") or artist.get("name")

        if name:
            parts.append(name)

        parts.append(item.get("joinphrase", ""))

    return "".join(parts).strip() or None


def get_album(releases):

    if not releases:
        return None

    official = [
        release for release in releases
        if release.get("status") == "Official"
    ]

    candidates = official or releases

    candidates = sorted(
        candidates,
        key=lambda item: (
            not bool(item.get("date")),
            item.get("date", "9999"),
            item.get("title", "")
        )
    )

    return candidates[0].get("title")


# ============================================================
# FPCALC VALIDATION
# ============================================================

def check_fpcalc(fpcalc_path):

    if not fpcalc_path.is_file():

        raise FileNotFoundError(
            f"fpcalc executable not found: {fpcalc_path}"
        )

    result = subprocess.run(
        [str(fpcalc_path), "-version"],
        capture_output=True,
        text=True,
        timeout=10
    )

    if result.returncode != 0:

        raise RuntimeError(
            result.stderr.strip() or "fpcalc could not run."
        )

    return result.stdout.strip() or result.stderr.strip()


# ============================================================
# MUSICBRAINZ METADATA LOOKUP WITH RETRIES
# ============================================================

def retrieve_musicbrainz_metadata(recording_id):

    url = f"{MUSICBRAINZ_URL}/{recording_id}"

    params = {
        "fmt": "json",
        "inc": "artists+releases"
    }

    headers = {
        "User-Agent": USER_AGENT
    }

    last_error = None

    for attempt in range(MAX_METADATA_ATTEMPTS):

        print(
            f"Metadata request {attempt + 1}/"
            f"{MAX_METADATA_ATTEMPTS}",
            flush=True
        )

        try:

            response = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=TIMEOUT
            )

            if response.status_code == 200:

                return response.json(), None

            if response.status_code in (429, 502, 503, 504):

                last_error = (
                    f"MusicBrainz HTTP {response.status_code}"
                )

                if attempt < MAX_METADATA_ATTEMPTS - 1:

                    retry_after = response.headers.get(
                        "Retry-After"
                    )

                    try:
                        delay = float(retry_after)
                    except (TypeError, ValueError):
                        delay = RETRY_DELAYS[attempt]

                    delay = min(max(delay, 1), 30)

                    print(
                        f"Temporary error. "
                        f"Retrying in {delay} seconds...",
                        flush=True
                    )

                    time.sleep(delay)
                    continue

                break

            response.raise_for_status()

        except requests.exceptions.Timeout:

            last_error = "MusicBrainz request timed out."

        except requests.exceptions.ConnectionError:

            last_error = "Cannot connect to MusicBrainz."

        except requests.exceptions.HTTPError as error:

            last_error = f"MusicBrainz HTTP error: {error}"
            break

        except ValueError as error:

            last_error = f"Invalid MusicBrainz JSON: {error}"
            break

        except requests.exceptions.RequestException as error:

            last_error = f"MusicBrainz request failed: {error}"

        if attempt < MAX_METADATA_ATTEMPTS - 1:

            delay = RETRY_DELAYS[attempt]

            print(
                f"Retrying in {delay} seconds...",
                flush=True
            )

            time.sleep(delay)

    return None, last_error or "MusicBrainz metadata unavailable."


# ============================================================
# COLLECT AND DEDUPLICATE ACOUSTID MATCHES
# ============================================================

def collect_matches(matches):

    matches_by_id = {}

    for item in matches:

        try:
            score, recording_id, match_title, match_artist = item

        except (ValueError, TypeError):
            continue

        if not recording_id:
            continue

        try:
            score = float(score or 0)

        except (TypeError, ValueError):
            continue

        existing = matches_by_id.get(recording_id)

        if existing is None or score > existing["score"]:

            matches_by_id[recording_id] = {
                "score": score,
                "recording_id": recording_id,
                "title": match_title,
                "artist": match_artist
            }

    return sorted(
        matches_by_id.values(),
        key=lambda item: item["score"],
        reverse=True
    )


# ============================================================
# UNIVERSAL IDENTIFICATION FUNCTION
# ============================================================

def identify_song(audio_file, fpcalc_path=None, api_key=None):

    audio_file = Path(audio_file).resolve()

    if fpcalc_path is None:
        fpcalc_path = DEFAULT_FPCALC
    else:
        fpcalc_path = Path(fpcalc_path).resolve()

    # --------------------------------------------------------
    # CHECK AUDIO
    # --------------------------------------------------------

    if not audio_file.is_file():

        return make_result(
            audio_file,
            error="Audio file does not exist."
        )

    if audio_file.stat().st_size == 0:

        return make_result(
            audio_file,
            error="Audio file is empty."
        )

    # --------------------------------------------------------
    # CHECK API KEY
    # --------------------------------------------------------

    api_key = api_key or os.getenv("ACOUSTID_CLIENT_KEY")

    if not api_key:

        return make_result(
            audio_file,
            error="ACOUSTID_CLIENT_KEY is missing from .env."
        )

    # --------------------------------------------------------
    # CHECK FPCALC
    # --------------------------------------------------------

    try:

        version = check_fpcalc(fpcalc_path)

        print(
            f"fpcalc available: {version}",
            flush=True
        )

    except Exception as error:

        return make_result(
            audio_file,
            error=f"Fingerprint tool error: {error}"
        )

    os.environ["FPCALC"] = str(fpcalc_path)

    # --------------------------------------------------------
    # ACOUSTID LOOKUP
    # --------------------------------------------------------

    print(
        "\nGenerating acoustic fingerprint and searching...",
        flush=True
    )

    try:

        matches = list(
            acoustid.match(
                api_key,
                str(audio_file),
                meta=["recordings", "recordingids"],
                force_fpcalc=True
            )
        )

    except Exception as error:

        return make_result(
            audio_file,
            error=f"AcoustID lookup failed: {error}"
        )

    # --------------------------------------------------------
    # COLLECT MATCHES
    # --------------------------------------------------------

    all_matches = collect_matches(matches)

    if not all_matches:

        return make_result(
            audio_file,
            error="No matching recording was found in AcoustID."
        )

    print(
        f"\nUnique fingerprint matches: {len(all_matches)}",
        flush=True
    )

    selected_matches = all_matches[:MAX_CANDIDATES]

    highest_score = selected_matches[0]["score"]

    top_matches = [
        item for item in selected_matches
        if highest_score - item["score"] <= TIE_TOLERANCE
    ]

    ambiguous = len(top_matches) > 1

    print(
        f"Fingerprint confidence: "
        f"{get_confidence_label(highest_score)}",
        flush=True
    )

    # --------------------------------------------------------
    # AMBIGUOUS MATCH
    # Do not select or display any alternative recording.
    # --------------------------------------------------------

    if ambiguous:

        print(
            "\nSONG NOT IDENTIFIED",
            flush=True
        )

        return make_result(
            audio_file,
            identified=False,
            match_score=0,
            acoustid_match_found=True,
            ambiguous=True,
            identification_status="needs_review",
            error=(
                "The original recording could not be verified. "
                "Multiple recordings have similar fingerprint "
                "scores. Additional audio verification is required."
            )
        )

    # --------------------------------------------------------
    # UNIQUE TOP MATCH
    # --------------------------------------------------------

    best_match = selected_matches[0]

    print(
        "\nVerifying original recording metadata...",
        flush=True
    )

    metadata, metadata_error = retrieve_musicbrainz_metadata(
        best_match["recording_id"]
    )

    # --------------------------------------------------------
    # REQUIRE MUSICBRAINZ METADATA
    # --------------------------------------------------------

    if not metadata:

        return make_result(
            audio_file,
            identified=False,
            match_score=0,
            acoustid_match_found=True,
            identification_status="metadata_unavailable",
            error=(
                "The original recording could not be verified "
                "because MusicBrainz metadata is unavailable. "
                + str(metadata_error)
            )
        )

    title = metadata.get("title")

    artist = get_artist_name(
        metadata.get("artist-credit")
    )

    album = get_album(
        metadata.get("releases", [])
    )

    length_ms = metadata.get("length")

    duration_seconds = None

    if isinstance(length_ms, (int, float)):

        duration_seconds = round(
            length_ms / 1000,
            3
        )

    # Require at least title and artist.
    if not title or not artist:

        return make_result(
            audio_file,
            identified=False,
            match_score=0,
            acoustid_match_found=True,
            metadata_retrieved=True,
            metadata_source="MusicBrainz",
            identification_status="incomplete_metadata",
            error=(
                "The recording metadata is incomplete. "
                "The original song cannot be verified."
            )
        )

    # --------------------------------------------------------
    # SUCCESSFUL METADATA MATCH
    # --------------------------------------------------------

    print(
        "\nORIGINAL RECORDING METADATA RETRIEVED",
        flush=True
    )

    return make_result(
        audio_file,
        identified=True,
        artist=artist,
        title=title,
        album=album,
        recording_id=best_match["recording_id"],
        match_score=best_match["score"],
        duration_seconds=duration_seconds,
        metadata_retrieved=True,
        metadata_source="MusicBrainz + AcoustID",
        acoustid_match_found=True,
        ambiguous=False,
        identification_status="identified",
        error=None
    )


# ============================================================
# COMMAND-LINE TEST
# ============================================================

if __name__ == "__main__":

    print()
    print("=" * 65)
    print("MUSIC1D - AUTOMATIC SONG IDENTIFICATION")
    print("=" * 65)

    print(
        f"\nAudio: {DEFAULT_AUDIO_FILE}",
        flush=True
    )

    result = identify_song(
        DEFAULT_AUDIO_FILE,
        DEFAULT_FPCALC
    )

    print("\n" + "=" * 65)

    if result["identified"]:

        print("ORIGINAL SONG IDENTIFIED")

    elif result["ambiguous"]:

        print("SONG NOT IDENTIFIED")

    else:

        print("SONG NOT IDENTIFIED")

    print("=" * 65)

    print(f"Artist             : {result['artist']}")
    print(f"Title              : {result['title']}")
    print(f"Album              : {result['album']}")
    print(f"Recording ID       : {result['recording_id']}")
    print(f"Match Score        : {result['match_score']}")
    print(f"Confidence         : {result['confidence_label']}")
    print(f"Duration           : {result['duration_seconds']}")
    print(f"Metadata Retrieved : {result['metadata_retrieved']}")
    print(f"Metadata Source    : {result['metadata_source']}")
    print(f"Identification     : {result['identification_status']}")
    print(f"Ambiguous          : {result['ambiguous']}")

    if result["error"]:

        print(
            f"\nNotice: {result['error']}"
        )

    # --------------------------------------------------------
    # SAVE RESULT
    # --------------------------------------------------------

    with open(
        DEFAULT_OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
            ensure_ascii=False
        )

    print(
        f"\nSaved result: {DEFAULT_OUTPUT_FILE}"
    )

    print("\nIDENTIFICATION TEST COMPLETE")
    print("=" * 65)
