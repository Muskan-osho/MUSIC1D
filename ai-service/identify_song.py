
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
_last_musicbrainz_request = 0.0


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

def get_audio_duration(audio_file):

    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_file)
        ],
        capture_output=True,
        text=True,
        timeout=20,
        check=True
    )

    return float(result.stdout.strip())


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

            global _last_musicbrainz_request

            elapsed = time.monotonic() - _last_musicbrainz_request
            wait = MUSICBRAINZ_REQUEST_INTERVAL - elapsed

            if wait > 0:
                time.sleep(wait)

            _last_musicbrainz_request = time.monotonic()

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

    try:
        audio_duration = get_audio_duration(audio_file)
        print(f"Uploaded audio duration: {audio_duration:.3f}s", flush=True)
    except Exception as error:
        return make_result(
            audio_file,
            error=f"Could not read audio duration: {error}"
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

    print(
        f"Fingerprint confidence: {get_confidence_label(highest_score)}",
        flush=True
    )

    # Retrieve metadata for every candidate.
    metadata_candidates = []
    last_metadata_error = None

    for candidate in selected_matches:

        print(
            f"\\nChecking recording: {candidate['recording_id']}",
            flush=True
        )

        metadata, metadata_error = retrieve_musicbrainz_metadata(
            candidate["recording_id"]
        )

        if not metadata:
            last_metadata_error = metadata_error
            continue

        title = metadata.get("title")
        artist = get_artist_name(metadata.get("artist-credit"))

        if not title or not artist:
            continue

        album = get_album(metadata.get("releases", []))
        length_ms = metadata.get("length")

        duration_seconds = (
            round(length_ms / 1000, 3)
            if isinstance(length_ms, (int, float))
            else None
        )

        # Normalize punctuation and spacing for metadata comparison.
        normalize = lambda value: "".join(
            char.casefold() for char in value if char.isalnum()
        )

        key = (normalize(title), normalize(artist))

        metadata_candidates.append({
            "key": key,
            "title": title,
            "artist": artist,
            "album": album,
            "duration_seconds": duration_seconds,
            "recording_id": candidate["recording_id"],
            "score": candidate["score"],
            "duration_difference": (
                abs(duration_seconds - audio_duration)
                if duration_seconds is not None
                else None
            )
        })

    if not metadata_candidates:

        return make_result(
            audio_file,
            identified=False,
            match_score=highest_score,
            acoustid_match_found=True,
            identification_status="metadata_unavailable",
            error=(
                "No candidate returned usable MusicBrainz metadata. "
                + str(last_metadata_error or "Metadata unavailable.")
            )
        )

    # Group candidates that agree on title and artist.
    groups = {}

    for candidate in metadata_candidates:
        groups.setdefault(candidate["key"], []).append(candidate)

    def group_duration_difference(group):
        differences = [
            item["duration_difference"]
            for item in group
            if item["duration_difference"] is not None
        ]
        return min(differences) if differences else None

    ranked_groups = sorted(
        groups.values(),
        key=lambda group: (
            len(group),
            group_duration_difference(group) is not None,
            -(group_duration_difference(group) or 0),
            max(item["score"] for item in group)
        ),
        reverse=True
    )

    best_group = ranked_groups[0]

    # Keep ambiguity when the available evidence is still effectively tied.
    if len(ranked_groups) > 1:

        second_group = ranked_groups[1]
        best_duration_diff = group_duration_difference(best_group)
        second_duration_diff = group_duration_difference(second_group)

        duration_is_tied = (
            best_duration_diff is None
            or second_duration_diff is None
            or abs(best_duration_diff - second_duration_diff) <= 5.0
        )

        if (
            len(best_group) == len(second_group)
            and abs(
                max(item["score"] for item in best_group)
                - max(item["score"] for item in second_group)
            ) <= TIE_TOLERANCE
            and duration_is_tied
        ):
            return make_result(
                audio_file,
                identified=False,
                match_score=highest_score,
                acoustid_match_found=True,
                metadata_retrieved=True,
                metadata_source="MusicBrainz",
                ambiguous=True,
                identification_status="needs_review",
                error="Multiple songs have equally strong metadata support."
            )

    # Select the highest-scoring recording within the consensus group.
    best_match = max(best_group, key=lambda item: item["score"])

    print(
        f"\\nIDENTIFIED: {best_match['title']} - {best_match['artist']}",
        flush=True
    )

    return make_result(
        audio_file,
        identified=True,
        artist=best_match["artist"],
        title=best_match["title"],
        album=best_match["album"],
        recording_id=best_match["recording_id"],
        match_score=best_match["score"],
        duration_seconds=best_match["duration_seconds"],
        metadata_retrieved=True,
        metadata_source="MusicBrainz + AcoustID consensus",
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
