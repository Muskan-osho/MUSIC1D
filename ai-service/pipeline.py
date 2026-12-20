
import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path

from identify_song import identify_song


BASE_DIR = Path(__file__).resolve().parent
JOBS_DIR = BASE_DIR / "jobs"


def resolve_path(value):
    """Resolve a path relative to the AI service directory."""
    path = Path(value).expanduser()

    if not path.is_absolute():
        path = BASE_DIR / path

    return path.resolve()


def find_vocal_stem(audio_path, supplied_vocals=None):
    """Find an existing vocal stem for this song."""

    configured_vocals = (
        supplied_vocals or os.environ.get("MUSIC1D_VOCALS_FILE")
    )

    if configured_vocals:
        vocals_path = resolve_path(configured_vocals)

        if not vocals_path.is_file():
            raise FileNotFoundError(
                f"Vocal stem not found: {vocals_path}"
            )

        return vocals_path

    # Look for a stem matching the input filename.
    candidates = [
        (
            BASE_DIR
            / "separated"
            / "htdemucs"
            / audio_path.stem
            / "vocals.wav"
        ),
        (
            BASE_DIR
            / "separated_upload_test"
            / "htdemucs"
            / audio_path.stem
            / "vocals.wav"
        ),
    ]

    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()

    raise FileNotFoundError(
        "\nNo matching vocal stem was found.\n"
        f"Song: {audio_path.name}"
    )


def ensure_vocal_stem(audio_path, job_dir, supplied_vocals=None):
    """
    Reuse an existing vocal stem or create one using Demucs.

    Demucs output is stored inside the current job directory so
    different pipeline runs do not overwrite each other's stems.
    """

    # If the caller explicitly supplies a stem, use that exact file.
    if supplied_vocals:
        vocals_path = find_vocal_stem(
            audio_path,
            supplied_vocals,
        )
        print(f"\nUsing supplied vocal stem: {vocals_path}")
        return vocals_path

    # First try to reuse an existing stem.
    try:
        vocals_path = find_vocal_stem(audio_path)

        print("\nExisting vocal stem found.")
        print(f"Reusing vocal stem: {vocals_path}")

        return vocals_path

    except FileNotFoundError:
        # No usable existing stem was found. Run Demucs below.
        pass

    # Keep automatically generated stems inside this job's folder.
    output_dir = job_dir / "separated"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\nNo existing vocal stem found.")
    print("Running Demucs to separate the uploaded song...")
    print("This may take several minutes on a CPU.")
    print(f"Output directory: {output_dir}")

    command = [
        sys.executable,
        "-m",
        "demucs",
        "-n",
        "htdemucs",
        "-o",
        str(output_dir),
        str(audio_path),
    ]

    subprocess.run(
        command,
        cwd=str(BASE_DIR),
        check=True,
    )

    # Demucs normally creates:
    # output_dir/htdemucs/song_name/vocals.wav
    vocals_path = (
        output_dir
        / "htdemucs"
        / audio_path.stem
        / "vocals.wav"
    )

    if not vocals_path.is_file():
        raise FileNotFoundError(
            "Demucs finished, but the vocal stem was not found.\n"
            f"Expected location: {vocals_path}"
        )

    vocals_path = vocals_path.resolve()

    print("\nVocal separation completed successfully.")
    print(f"Vocal stem ready: {vocals_path}")

    return vocals_path


def run_script(script_name, environment):
    """Run one pipeline stage and stop if it fails."""

    script_path = BASE_DIR / script_name

    if not script_path.is_file():
        raise FileNotFoundError(
            f"Pipeline script not found: {script_path}"
        )

    print(f"\n{'=' * 60}")
    print(f"RUNNING: {script_name}")
    print("=" * 60)

    subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(BASE_DIR),
        env=environment,
        check=True,
    )


def require_output(path, stage_name):
    """Confirm a pipeline stage created its expected output."""

    if not path.is_file():
        raise FileNotFoundError(
            f"{stage_name} did not create its expected output:\n"
            f"{path}"
        )

    return path


def run_pipeline(audio_file, vocals_file=None):
    """Run the complete Music1D song-processing pipeline."""

    audio_path = resolve_path(audio_file)

    if not audio_path.is_file():
        raise FileNotFoundError(
            f"Audio file not found: {audio_path}"
        )

    # Give each run its own folder to prevent output collisions.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_id = f"{timestamp}_{uuid.uuid4().hex[:8]}"

    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=False)

    identification_file = job_dir / "song_identification.json"
    lyrics_file = job_dir / "lyrics.json"
    transliterated_file = job_dir / "lyrics_transliterated.json"
    word_timestamps_file = job_dir / "word_timestamps.json"
    mms_file = job_dir / "mms_word_timestamps.json"
    hybrid_file = job_dir / "hybrid_karaoke.json"

    # Every child script receives paths for this specific job.
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"

    environment.update({
        "MUSIC1D_IDENTIFICATION_FILE": str(identification_file),
        "MUSIC1D_LYRICS_FILE": str(lyrics_file),
        "MUSIC1D_TRANSLITERATED_LYRICS_FILE": str(
            transliterated_file
        ),
        "MUSIC1D_WORD_TIMESTAMPS_FILE": str(
            word_timestamps_file
        ),
        "MUSIC1D_MMS_OUTPUT_FILE": str(mms_file),
        "MUSIC1D_HYBRID_OUTPUT_FILE": str(hybrid_file),
    })

    print("\n" + "=" * 60)
    print("MUSIC1D - SONG PROCESSING PIPELINE")
    print("=" * 60)
    print(f"Audio:       {audio_path}")
    print(f"Job ID:      {job_id}")
    print(f"Output:      {job_dir}")

    # Stage 1: identify the song.
    print("\n[1/6] Identifying song...")

    identification = identify_song(audio_path)

    if not isinstance(identification, dict):
        raise RuntimeError(
            "identify_song() did not return a dictionary."
        )

    identification_file.write_text(
        json.dumps(
            identification,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    require_output(
        identification_file,
        "Song identification",
    )

    # Stage 2: retrieve lyrics.
    print("\n[2/6] Retrieving lyrics...")

    run_script(
        "lyrics_retrieval.py",
        environment,
    )

    require_output(
        lyrics_file,
        "Lyrics retrieval",
    )

    # Stage 3: transliterate lyrics.
    print("\n[3/6] Generating transliterated lyrics...")

    run_script(
        "generate_transliterated_lyrics.py",
        environment,
    )

    require_output(
        transliterated_file,
        "Lyrics transliteration",
    )

    # Prepare vocal audio after the earlier stages succeed.
    # This reuses an existing stem or runs Demucs automatically.
    print("\n[4/6] Preparing vocal stem...")

    vocals_path = ensure_vocal_stem(
        audio_path,
        job_dir,
        vocals_file,
    )

    # Supply the correct vocal stem to subsequent stages.
    environment["MUSIC1D_VOCALS_FILE"] = str(vocals_path)

    # Generate acoustic word-timing candidates.
    print("\n[4/6] Generating acoustic word timestamps...")

    run_script(
        "word_alignment.py",
        environment,
    )

    require_output(
        word_timestamps_file,
        "Word alignment",
    )

    # Stage 5: verify timing candidates with MMS.
    print("\n[5/6] Running MMS alignment...")

    run_script(
        "mms_alignment.py",
        environment,
    )

    require_output(
        mms_file,
        "MMS alignment",
    )

    # Stage 6: combine lyrics and timing results.
    print("\n[6/6] Generating hybrid karaoke...")

    run_script(
        "generate_hybrid_karaoke.py",
        environment,
    )

    require_output(
        hybrid_file,
        "Hybrid karaoke generation",
    )

    # Read the results for the final summary.
    lyrics = json.loads(
        lyrics_file.read_text(encoding="utf-8")
    )

    hybrid = json.loads(
        hybrid_file.read_text(encoding="utf-8")
    )

    lines = hybrid.get("lines", [])

    total_words = sum(
        len(line.get("words", []))
        for line in lines
    )

    alignment = hybrid.get("alignment", {})

    production_ready = alignment.get(
        "production_ready",
        hybrid.get("production_ready", False),
    )

    summary = {
        "job_id": job_id,
        "status": "completed",
        "audio_file": str(audio_path),
        "vocal_stem": str(vocals_path),
        "output_directory": str(job_dir),
        "identification_file": str(identification_file),
        "lyrics_file": str(lyrics_file),
        "transliterated_lyrics_file": str(
            transliterated_file
        ),
        "word_timestamps_file": str(
            word_timestamps_file
        ),
        "mms_file": str(mms_file),
        "hybrid_karaoke_file": str(hybrid_file),
        "language": lyrics.get("language"),
        "total_lines": len(lines),
        "total_words": total_words,
        "production_ready": production_ready,
    }

    summary_file = job_dir / "pipeline_summary.json"

    summary_file.write_text(
        json.dumps(
            summary,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("MUSIC1D PIPELINE SUMMARY")
    print("=" * 60)
    print(f"Job ID:           {job_id}")
    print("Status:           COMPLETED")
    print(f"Language:         {summary['language']}")
    print(f"Lyrics lines:     {summary['total_lines']}")
    print(f"Word candidates:  {summary['total_words']}")
    print(f"Production ready: {production_ready}")
    print(f"Vocal stem:       {vocals_path}")
    print(f"Output folder:    {job_dir}")
    print(f"Summary:          {summary_file}")
    print("=" * 60)

    return summary


def main():
    parser = argparse.ArgumentParser(
        description="Run the Music1D song processing pipeline."
    )

    parser.add_argument(
        "audio_file",
        help="Path to the audio file to process.",
    )

    parser.add_argument(
        "--vocals-file",
        default=None,
        help="Optional path to an existing vocal stem WAV file.",
    )

    args = parser.parse_args()

    try:
        run_pipeline(
            audio_file=args.audio_file,
            vocals_file=args.vocals_file,
        )

    except subprocess.CalledProcessError as error:
        print(
            "\nERROR: A pipeline command failed "
            f"(exit code {error.returncode})."
        )
        print(
            "Check the output above to identify the failing stage."
        )
        sys.exit(error.returncode or 1)

    except Exception as error:
        print(f"\nERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()

