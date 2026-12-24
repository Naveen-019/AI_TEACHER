"""Validates and transcribes MP3, WAV and M4A audio with Groq Whisper."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from ai import llm
from config import settings

AUDIO_TYPES = {"mp3", "wav", "m4a"}
CHUNK_SECONDS = settings.AUDIO_CHUNK_SECONDS
M4A_BRANDS = {b"M4A ", b"M4B ", b"mp41", b"mp42", b"mp21",
              b"isom", b"iso2", b"iso5", b"qt  "}


def matches_signature(file_type: str, data: bytes) -> bool:
    if file_type == "wav":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    if file_type == "mp3":
        return data.startswith(b"ID3") or (
            len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0
        )
    if file_type == "m4a":
        return len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in M4A_BRANDS
    return False


def duration_seconds(path: Path):
    probe = shutil.which("ffprobe")
    if not probe:
        return None
    try:
        result = subprocess.run(
            [probe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            check=True, capture_output=True, text=True, timeout=30,
        )
        return float(result.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def split_audio(path: Path, folder: str):
    ffmpeg = shutil.which(settings.FFMPEG_CMD) or settings.FFMPEG_CMD
    if not (Path(ffmpeg).exists() or shutil.which(ffmpeg)):
        raise ValueError("Long audio files need ffmpeg. Install ffmpeg, or upload a shorter file.")
    try:
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", str(path), "-f", "segment",
             "-segment_time", str(CHUNK_SECONDS), "-ac", "1", "-ar", "16000",
             "-c:a", "libmp3lame", "-b:a", "64k",
             str(Path(folder) / "chunk_%04d.mp3")],
            check=True, capture_output=True, timeout=600,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Could not split this audio file. It may be damaged.") from error
    return sorted(Path(folder).glob("chunk_*.mp3"))


def _transcribe(chunks, notes, progress, language):
    parts = []
    for number, chunk in enumerate(chunks, start=1):
        if progress:
            progress(number, len(chunks))
        try:
            text = llm.transcribe_audio(chunk, language=language)
        except llm.AiError as error:
            prefix = f"Part {number} of {len(chunks)} failed. " if len(chunks) > 1 else ""
            raise ValueError(f"{prefix}{error}") from error
        if text:
            parts.append(text)
    return "\n".join(parts)


def read_audio(path: Path, notes: list, progress=None, language=None):
    """Returns [(transcript, 'transcript')], chunking long files before transcribing."""
    duration = duration_seconds(path)
    if duration and duration > CHUNK_SECONDS:
        with tempfile.TemporaryDirectory() as folder:
            chunks = split_audio(path, folder)
            if not chunks:
                raise ValueError("This audio file could not be read. It may be damaged.")
            notes.append(f"Long audio was split into {len(chunks)} parts for transcription.")
            transcript = _transcribe(chunks, notes, progress, language)
    else:
        transcript = _transcribe([path], notes, progress, language)
    return [(transcript, "transcript")]
