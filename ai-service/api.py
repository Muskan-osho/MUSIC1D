
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
import os
import shutil
import uuid

from dotenv import load_dotenv
from fastapi import (
    FastAPI,
    HTTPException,
    UploadFile,
    File,
    BackgroundTasks,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

ENV_FILE = BASE_DIR / ".env"
load_dotenv(ENV_FILE)

# Import after loading environment configuration.
from identify_song import identify_song


# ============================================================
# MUSIC1D API
# ============================================================

app = FastAPI(
    title="Music1D AI Service",
    description=(
        "Music1D AI song identification, lyrics, "
        "karaoke, and background processing service."
    ),
    version="1.1.0",
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# PATHS AND SETTINGS
# ============================================================

KARAOKE_FILE = BASE_DIR / "final_word_timestamps.json"
HYBRID_KARAOKE_FILE = BASE_DIR / "hybrid_karaoke.json"

# Existing test audio used by the current React player.
AUDIO_FILE = BASE_DIR / "test-audio" / "test-song.mp3"

UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Stores uploaded files and status.json for API jobs.
API_JOBS_DIR = BASE_DIR / "api_jobs"
API_JOBS_DIR.mkdir(parents=True, exist_ok=True)

# The pipeline creates its own output folders here.
PIPELINE_JOBS_DIR = BASE_DIR / "jobs"

MAX_UPLOAD_SIZE = 100 * 1024 * 1024

ALLOWED_AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".flac",
    ".m4a",
    ".ogg",
    ".aac",
}

AUDIO_MEDIA_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".aac": "audio/aac",
}

logger = logging.getLogger("music1d.api")


# ============================================================
# COMMON HELPERS
# ============================================================

def utc_now():
    """Return the current UTC time as an ISO timestamp."""
    return datetime.now(timezone.utc).isoformat()


def load_json_file(file_path: Path, description: str):
    """Load JSON data and report useful API errors."""

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"{description} not found.",
        )

    try:
        with file_path.open("r", encoding="utf-8") as file:
            return json.load(file)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail=f"{description} contains invalid JSON.",
        )

    except OSError:
        logger.exception("Could not read %s", description)
        raise HTTPException(
            status_code=500,
            detail=f"Could not read {description}.",
        )


def load_karaoke_data():
    """Load the existing final karaoke timing data."""

    return load_json_file(
        KARAOKE_FILE,
        "final_word_timestamps.json",
    )


def validate_job_id(job_id: str):
    """Reject invalid IDs before using them in filesystem paths."""

    if (
        not job_id.startswith("job_")
        or not all(c.isalnum() or c in "_-" for c in job_id)
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid job ID.",
        )


def save_job_status(job_dir: Path, status_data: dict):
    """Write job status safely using a temporary file."""

    status_file = job_dir / "status.json"
    temporary_file = job_dir / "status.tmp"

    temporary_file.write_text(
        json.dumps(
            status_data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_file.replace(status_file)


def read_job_status(job_id: str):
    """Load status for one API job."""

    validate_job_id(job_id)

    job_dir = API_JOBS_DIR / job_id
    status_file = job_dir / "status.json"

    if not status_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Job not found.",
        )

    try:
        return json.loads(
            status_file.read_text(encoding="utf-8")
        )

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="Job status contains invalid JSON.",
        )

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Could not read job status.",
        )


def get_original_filename(job_dir: Path) -> str:
    """Read the original filename saved with an upload."""

    metadata_file = job_dir / "upload.json"

    if not metadata_file.is_file():
        return "audio"

    try:
        metadata = json.loads(
            metadata_file.read_text(encoding="utf-8")
        )
        return metadata.get("original_filename", "audio")

    except (json.JSONDecodeError, OSError):
        return "audio"


# ============================================================
# BACKGROUND PIPELINE WORKER
# ============================================================

def process_pipeline_job(job_id: str, audio_path: Path):
    """
    Run the existing pipeline in a background task.

    pipeline.py continues to create its own output directory
    under BASE_DIR / "jobs". Its job ID is saved in this API
    job's status.json so the correct output can be retrieved.
    """

    job_dir = API_JOBS_DIR / job_id

    status_data = {
        "job_id": job_id,
        "status": "processing",
        "original_filename": get_original_filename(job_dir),
        "created_at": None,
        "started_at": utc_now(),
        "message": "Music1D is processing the uploaded song.",
    }

    # Preserve the original queued timestamp if available.
    try:
        existing_status = json.loads(
            (job_dir / "status.json").read_text(
                encoding="utf-8"
            )
        )
        status_data["created_at"] = existing_status.get(
            "created_at"
        )
    except (OSError, json.JSONDecodeError):
        pass

    try:
        save_job_status(job_dir, status_data)

        # Import only when processing starts.
        from pipeline import run_pipeline

        result = run_pipeline(audio_path)

        pipeline_job_id = result.get("job_id")

        if not pipeline_job_id:
            raise RuntimeError(
                "The pipeline completed without returning a job ID."
            )

        # Confirm that the reported pipeline output folder exists.
        pipeline_output_dir = PIPELINE_JOBS_DIR / pipeline_job_id

        if not pipeline_output_dir.is_dir():
            raise RuntimeError(
                "The pipeline output directory could not be found."
            )

        status_data.update({
            "status": "completed",
            "message": "Pipeline processing finished.",
            "pipeline_job_id": pipeline_job_id,
            "production_ready": result.get(
                "production_ready", False
            ),
            "language": result.get("language"),
            "total_lines": result.get("total_lines"),
            "total_words": result.get("total_words"),
            "completed_at": utc_now(),
        })

    except Exception:
        logger.exception(
            "Music1D pipeline job failed: %s",
            job_id,
        )

        status_data.update({
            "status": "failed",
            "message": (
                "Processing failed. Check the FastAPI terminal "
                "for the detailed error."
            ),
            "failed_at": utc_now(),
        })

    finally:
        try:
            save_job_status(job_dir, status_data)
        except OSError:
            logger.exception(
                "Could not save final status for job %s",
                job_id,
            )


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def root():
    return {
        "service": "Music1D AI Service",
        "status": "running",
        "version": "1.1.0",
    }


# ============================================================
# HEALTH CHECK
# ============================================================

@app.get("/health")
def health():
    """Check service status without exposing credentials."""

    return {
        "status": "healthy",
        "service": "Music1D AI Service",
        "acoustid_configured": bool(
            os.environ.get("ACOUSTID_CLIENT_KEY")
        ),
    }


# ============================================================
# SONG IDENTIFICATION
# ============================================================

@app.post("/api/identify")
async def identify_uploaded_song(
    file: UploadFile = File(...),
):
    """Identify an uploaded song without running the full pipeline."""

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    original_filename = Path(
        file.filename.replace("\\", "/")
    ).name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported audio format. Supported formats: "
                "MP3, WAV, FLAC, M4A, OGG, AAC."
            ),
        )

    saved_path = UPLOAD_DIR / (
        f"{uuid.uuid4().hex}{extension}"
    )
    total_bytes = 0

    try:
        with saved_path.open("wb") as output_file:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "Uploaded file is too large. "
                            "Maximum allowed size is 100 MB."
                        ),
                    )

                output_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=400,
                detail="The uploaded audio file is empty.",
            )

        result = identify_song(saved_path)

        if not isinstance(result, dict):
            return {
                "success": False,
                "identified": False,
                "message": "Song could not be identified.",
                "result": None,
            }

        result = result.copy()
        result["audio_file"] = original_filename

        identified = bool(result.get("identified"))

        return {
            "success": identified,
            "identified": identified,
            "message": (
                "Song identified successfully."
                if identified
                else result.get(
                    "error",
                    "Song could not be identified.",
                )
            ),
            "result": result,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Song identification failed.")

        raise HTTPException(
            status_code=500,
            detail=(
                "Song identification failed. "
                "Check the FastAPI terminal for details."
            ),
        )

    finally:
        await file.close()

        # Identification-only uploads are temporary.
        try:
            if saved_path.exists():
                saved_path.unlink()
        except OSError:
            logger.warning(
                "Could not remove temporary upload: %s",
                saved_path,
            )


# ============================================================
# EXISTING TEST AUDIO
# ============================================================

@app.get("/api/audio")
def get_audio():
    """Return the existing test audio used by the current player."""

    if not AUDIO_FILE.is_file():
        raise HTTPException(
            status_code=404,
            detail="The existing test audio file was not found.",
        )

    return FileResponse(
        AUDIO_FILE,
        media_type="audio/mpeg",
        filename=AUDIO_FILE.name,
    )


# ============================================================
# EXISTING KARAOKE - FULL DATA
# ============================================================

@app.get("/api/karaoke")
def get_karaoke():
    """Return the existing final karaoke timing dataset."""

    return load_karaoke_data()


# ============================================================
# EXISTING HYBRID KARAOKE
# ============================================================

@app.get("/api/karaoke/hybrid")
def get_hybrid_karaoke():
    """Return hybrid karaoke timings and verification data."""

    data = load_json_file(
        HYBRID_KARAOKE_FILE,
        "hybrid_karaoke.json",
    )

    return {
        "success": True,
        "data": data,
    }


# ============================================================
# EXISTING KARAOKE - SONG INFORMATION
# ============================================================

@app.get("/api/karaoke/info")
def get_karaoke_info():
    """Return metadata and statistics for the existing karaoke."""

    data = load_karaoke_data()

    total_words = sum(
        len(line.get("words", []))
        for line in data.get("lines", [])
    )

    return {
        "artist": data.get("artist"),
        "title": data.get("title") or data.get("song"),
        "album": data.get("album"),
        "duration_seconds": data.get("duration_seconds"),
        "language": data.get("language"),
        "total_lines": len(data.get("lines", [])),
        "total_words": total_words,
        "production_ready": data.get(
            "production_ready", False
        ),
    }


# ============================================================
# EXISTING KARAOKE - SPECIFIC LINE
# ============================================================

@app.get("/api/karaoke/line/{line_number}")
def get_karaoke_line(line_number: int):
    """Return word timings for one lyric line."""

    data = load_karaoke_data()

    for line in data.get("lines", []):
        if line.get("line_number") == line_number:
            return line

    raise HTTPException(
        status_code=404,
        detail=f"Lyric line {line_number} not found.",
    )


# ============================================================
# EXISTING KARAOKE - WORD AT PLAYBACK TIME
# ============================================================

@app.get("/api/karaoke/at/{time}")
def get_karaoke_at_time(time: float):
    """Find the word currently being sung at a playback time."""

    if time < 0:
        raise HTTPException(
            status_code=400,
            detail="Playback time cannot be negative.",
        )

    data = load_karaoke_data()

    for line in data.get("lines", []):
        for word in line.get("words", []):
            start = float(word.get("start", 0))
            end = float(word.get("end", 0))

            if start <= time <= end:
                return {
                    "line_number": line.get("line_number"),
                    "line_text": line.get("text"),
                    "word": word.get("word"),
                    "start": start,
                    "end": end,
                    "active": True,
                }

    return {
        "line_number": None,
        "line_text": None,
        "word": None,
        "start": None,
        "end": None,
        "active": False,
    }


# ============================================================
# EXISTING COMPLETE PIPELINE VIEW
# ============================================================

@app.get("/api/pipeline")
def get_pipeline():
    """Return the existing project-level pipeline results."""

    identification_file = BASE_DIR / "song_identification.json"
    lyrics_file = BASE_DIR / "lyrics.json"
    roman_lyrics_file = (
        BASE_DIR / "lyrics_transliterated.json"
    )
    hybrid_file = BASE_DIR / "hybrid_karaoke.json"

    required_files = {
        "song_identification": identification_file,
        "lyrics": lyrics_file,
        "roman_lyrics": roman_lyrics_file,
        "hybrid_karaoke": hybrid_file,
    }

    missing_files = [
        name
        for name, file_path in required_files.items()
        if not file_path.is_file()
    ]

    if missing_files:
        raise HTTPException(
            status_code=404,
            detail={
                "message": (
                    "One or more project-level pipeline files "
                    "are missing."
                ),
                "missing_files": missing_files,
            },
        )

    identification = load_json_file(
        identification_file,
        "song_identification.json",
    )
    lyrics = load_json_file(
        lyrics_file,
        "lyrics.json",
    )
    roman_lyrics = load_json_file(
        roman_lyrics_file,
        "lyrics_transliterated.json",
    )
    hybrid_karaoke = load_json_file(
        hybrid_file,
        "hybrid_karaoke.json",
    )

    return {
        "success": True,
        "pipeline": {
            "identification": identification,
            "lyrics": lyrics,
            "roman_lyrics": roman_lyrics,
            "karaoke": hybrid_karaoke,
        },
    }


# ============================================================
# UPLOAD AND PROCESS A COMPLETE SONG
# ============================================================

@app.post("/api/jobs", status_code=202)
async def create_pipeline_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """
    Save an uploaded song and queue the existing full pipeline.

    The upload is retained for later playback. The processing
    pipeline creates its own separate output directory.
    """

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="No filename provided.",
        )

    original_filename = Path(
        file.filename.replace("\\", "/")
    ).name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported audio format. Supported formats: "
                "MP3, WAV, FLAC, M4A, OGG, AAC."
            ),
        )

    job_id = f"job_{uuid.uuid4().hex}"
    job_dir = API_JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=False)

    # Keep the user's original filename out of the filesystem path.
    audio_path = job_dir / f"uploaded_audio{extension}"
    total_bytes = 0

    try:
        with audio_path.open("wb") as output_file:
            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "Maximum upload size is 100 MB."
                        ),
                    )

                output_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=400,
                detail="The uploaded audio file is empty.",
            )

        (job_dir / "upload.json").write_text(
            json.dumps(
                {
                    "original_filename": original_filename,
                    "size_bytes": total_bytes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        save_job_status(
            job_dir,
            {
                "job_id": job_id,
                "status": "queued",
                "original_filename": original_filename,
                "size_bytes": total_bytes,
                "created_at": utc_now(),
                "message": (
                    "Upload received. Processing is queued."
                ),
            },
        )

        background_tasks.add_task(
            process_pipeline_job,
            job_id,
            audio_path,
        )

        return {
            "success": True,
            "job_id": job_id,
            "status": "queued",
            "message": (
                "Upload received. Pipeline processing has "
                "been queued."
            ),
            "status_url": f"/api/jobs/{job_id}",
            "karaoke_url": f"/api/jobs/{job_id}/karaoke",
            "audio_url": f"/api/jobs/{job_id}/audio",
        }

    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise

    except Exception:
        logger.exception("Could not save uploaded audio.")

        shutil.rmtree(job_dir, ignore_errors=True)

        raise HTTPException(
            status_code=500,
            detail="Could not save the uploaded audio.",
        )

    finally:
        await file.close()


# ============================================================
# CHECK PIPELINE JOB STATUS
# ============================================================

@app.get("/api/jobs/{job_id}")
def get_pipeline_job_status(job_id: str):
    """Return queued, processing, completed, or failed status."""

    return read_job_status(job_id)


# ============================================================
# GET KARAOKE FOR A SPECIFIC UPLOAD
# ============================================================

@app.get("/api/jobs/{job_id}/karaoke")
def get_pipeline_job_karaoke(job_id: str):
    """Return hybrid karaoke and song metadata for a completed upload."""

    status_data = read_job_status(job_id)

    if status_data.get("status") != "completed":
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Karaoke is not ready yet.",
                "status": status_data.get("status"),
            },
        )

    pipeline_job_id = status_data.get("pipeline_job_id")

    if (
        not isinstance(pipeline_job_id, str)
        or not pipeline_job_id
        or not all(
            c.isalnum() or c in "_-"
            for c in pipeline_job_id
        )
    ):
        raise HTTPException(
            status_code=500,
            detail="Invalid pipeline output reference.",
        )

    output_dir = PIPELINE_JOBS_DIR / pipeline_job_id

    # Load karaoke data.
    karaoke_file = output_dir / "hybrid_karaoke.json"

    data = load_json_file(
        karaoke_file,
        "Processed hybrid karaoke data",
    )

    # Load song identification metadata.
    metadata_file = output_dir / "song_identification.json"

    metadata = {}

    if metadata_file.exists():
        metadata = load_json_file(
            metadata_file,
            "Song identification metadata",
        )

    return {
        "success": True,
        "job_id": job_id,
        "data": data,
        "metadata": metadata,
    }

# ============================================================
# PLAY AUDIO FOR A SPECIFIC UPLOAD
# ============================================================

@app.get("/api/jobs/{job_id}/audio")
def get_pipeline_job_audio(job_id: str):
    """Stream the audio saved for a specific upload."""

    validate_job_id(job_id)

    job_dir = API_JOBS_DIR / job_id

    # A status file proves this job was created by the API.
    read_job_status(job_id)

    audio_candidates = [
        path
        for path in job_dir.glob("uploaded_audio.*")
        if (
            path.is_file()
            and path.suffix.lower() in ALLOWED_AUDIO_EXTENSIONS
        )
    ]

    if not audio_candidates:
        raise HTTPException(
            status_code=404,
            detail="Uploaded audio file not found.",
        )

    audio_path = audio_candidates[0]

    return FileResponse(
        audio_path,
        media_type=AUDIO_MEDIA_TYPES.get(
            audio_path.suffix.lower(),
            "application/octet-stream",
        ),
        filename=audio_path.name,
    )