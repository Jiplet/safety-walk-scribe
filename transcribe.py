#!/usr/bin/env python3
"""
transcribe.py - turn a voice memo into text, ready for scribe.py.

Optional. Only needed if you're starting from audio rather than typed notes.
Sends the file to the OpenAI Whisper API by default, or shells out to a
local `whisper` CLI if you pass --local (no key or network needed for that
path, but you need whisper installed with a model already downloaded).

Some phone voice recorder apps wrap an older audio container in a modern-
looking file extension (.m4a) that transcription APIs reject outright, even
though the file plays fine locally. This script detects that case by
reading the file's container header rather than trusting the extension, and
re-encodes with ffmpeg before sending it. The same re-encode path also
handles anything over the API's 25MB per-file limit, chunking longer
recordings if a single re-encode still isn't enough.

Usage
    python transcribe.py voicememo.m4a
    python transcribe.py voicememo.m4a --local            # use a local whisper CLI
    python transcribe.py voicememo.m4a --out notes-raw.md

Requires ffmpeg on PATH for the re-encode and chunking paths:
    brew install ffmpeg      (macOS)
    apt install ffmpeg       (Debian/Ubuntu)

Reads OPENAI_API_KEY from the environment or a .env file in the repo root.
"""
import argparse
import glob
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
WHISPER_LIMIT_BYTES = 25 * 1024 * 1024
CHUNK_SECONDS = 3600  # 60 min, ~14MB per chunk at 32kbps mono, safely under the limit


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, val = line.split("=", 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def looks_like_legacy_container(path: str) -> bool:
    """Detect a 3GPP-family container wearing a .m4a extension by reading the
    file's ftyp box directly, rather than trusting the extension or shelling
    out to `file`, which can be unreliable on cloud-synced files that haven't
    been fetched locally yet."""
    try:
        with open(path, "rb") as f:
            header = f.read(12)
        if len(header) < 12 or header[4:8] != b"ftyp":
            return False
        return header[8:10] == b"3g"
    except OSError:
        return False


def reencode(path: str) -> str:
    """Re-encode to mono 16kHz 32kbps MP3 via ffmpeg. Fixes legacy containers
    and shrinks oversized files in one pass. Returns the new file's path, or
    the original path if ffmpeg fails (with a warning)."""
    out = tempfile.mktemp(suffix=".mp3")
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", path, "-ac", "1", "-ar", "16000", "-b:a", "32k",
         "-loglevel", "error", out],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f"WARNING: ffmpeg re-encode failed ({result.stderr.strip()}), "
              "sending the original file", file=sys.stderr)
        return path
    before = Path(path).stat().st_size / 1024 / 1024
    after = Path(out).stat().st_size / 1024 / 1024
    print(f"Re-encoded {before:.1f}MB -> {after:.1f}MB", file=sys.stderr)
    return out


def chunk(path: str, seconds: int = CHUNK_SECONDS) -> list:
    """Split long audio into fixed-length chunks so each one clears the
    API's size limit on its own. Returns a sorted list of chunk paths."""
    tmpdir = tempfile.mkdtemp(prefix="transcribe_chunks_")
    pattern = os.path.join(tmpdir, "chunk_%03d.m4a")
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", path, "-f", "segment", "-segment_time", str(seconds),
         "-c", "copy", "-loglevel", "error", pattern],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"ERROR: ffmpeg chunking failed: {result.stderr}")
    chunks = sorted(glob.glob(os.path.join(tmpdir, "chunk_*.m4a")))
    print(f"Split into {len(chunks)} chunk(s) of up to {seconds // 60} min each",
          file=sys.stderr)
    return chunks


def transcribe_api(path: str, api_key: str) -> str:
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        with open(path, "rb") as f:
            return client.audio.transcriptions.create(
                model="whisper-1", file=f, response_format="text"
            )
    except ImportError:
        import requests

        with open(path, "rb") as f:
            resp = requests.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {api_key}"},
                data={"model": "whisper-1"},
                files={"file": (Path(path).name, f)},
            )
        if resp.status_code != 200:
            sys.exit(f"ERROR {resp.status_code}: {resp.text}")
        return resp.json().get("text", "")


def transcribe_local(path: str) -> str:
    """Shell out to a local `whisper` CLI (openai-whisper or a compatible
    build) on PATH. No API key or network needed, but the tool and a model
    need to already be installed."""
    tmpdir = tempfile.mkdtemp(prefix="transcribe_local_")
    result = subprocess.run(
        ["whisper", path, "--model", "base", "--output_format", "txt", "--output_dir", tmpdir],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"ERROR: local whisper failed: {result.stderr}")
    txt_files = glob.glob(os.path.join(tmpdir, "*.txt"))
    if not txt_files:
        sys.exit("ERROR: local whisper produced no output file")
    return Path(txt_files[0]).read_text()


def main() -> None:
    parser = argparse.ArgumentParser(description="Transcribe a voice memo to text.")
    parser.add_argument("audio_file")
    parser.add_argument("--local", action="store_true", help="use a local whisper CLI instead of the OpenAI API")
    parser.add_argument("--out", default=None, help="write the transcript here (default: stdout)")
    args = parser.parse_args()

    if not Path(args.audio_file).exists():
        sys.exit(f"ERROR: file not found: {args.audio_file}")

    load_env(REPO_ROOT / ".env")

    audio_file = args.audio_file

    if args.local:
        transcript = transcribe_local(audio_file)
    else:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            sys.exit("ERROR: OPENAI_API_KEY not set. Add it to .env, or use --local.")

        if looks_like_legacy_container(audio_file):
            print("Detected a legacy audio container behind the .m4a extension, re-encoding...",
                  file=sys.stderr)
            audio_file = reencode(audio_file)

        if Path(audio_file).stat().st_size > WHISPER_LIMIT_BYTES:
            print("File exceeds the API's 25MB limit, compressing...", file=sys.stderr)
            audio_file = reencode(audio_file)

        if Path(audio_file).stat().st_size > WHISPER_LIMIT_BYTES:
            print("Still over the limit after compression, chunking...", file=sys.stderr)
            parts = []
            for i, part_path in enumerate(chunk(audio_file), 1):
                size_mb = Path(part_path).stat().st_size / 1024 / 1024
                print(f"  Transcribing chunk {i} ({size_mb:.1f}MB)...", file=sys.stderr)
                parts.append(transcribe_api(part_path, api_key).strip())
            transcript = "\n\n".join(parts)
        else:
            transcript = transcribe_api(audio_file, api_key)

    if args.out:
        Path(args.out).write_text(transcript)
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        print(transcript)


if __name__ == "__main__":
    main()
