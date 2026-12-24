"""Text to speech with edge-tts (free, unofficial online voices from Microsoft)."""
import asyncio
import re

import edge_tts
import streamlit as st

VOICES = {
    "en": {
        "Aria (US, female)": "en-US-AriaNeural",
        "Guy (US, male)": "en-US-GuyNeural",
        "Neerja (India, female)": "en-IN-NeerjaNeural",
        "Prabhat (India, male)": "en-IN-PrabhatNeural",
    },
    "te": {
        "Shruti (female)": "te-IN-ShrutiNeural",
        "Mohan (male)": "te-IN-MohanNeural",
    },
}


class VoiceError(Exception):
    """Shown to the student as a friendly message."""


def speech_text(*parts: str) -> str:
    """Removes markdown symbols so the voice does not read them out."""
    text = "\n".join(parts)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)  # [words](link) -> words
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.M)     # bullet points
    return re.sub(r"[*_`#>]+", "", text).strip()[:6000]


async def _synthesize(text, voice, rate, pitch):
    audio, marks = bytearray(), []
    speech = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="SentenceBoundary")
    async for chunk in speech.stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
        elif chunk["type"] == "SentenceBoundary":  # times are in units of 100 nanoseconds
            start = chunk["offset"] / 1e7
            marks.append({"start": start, "end": start + chunk["duration"] / 1e7, "text": chunk["text"]})
    return bytes(audio), marks


@st.cache_data(max_entries=20, ttl=3600, show_spinner=False)
def synthesize(text: str, voice: str, speed: float, pitch: int):
    """Returns (mp3 bytes, caption marks)."""
    if not text:
        raise VoiceError("There is no text to read.")
    rate, hz = f"{round((speed - 1) * 100):+d}%", f"{pitch:+d}Hz"
    try:
        audio, marks = asyncio.run(asyncio.wait_for(_synthesize(text, voice, rate, hz), 90))
    except Exception:
        raise VoiceError("The voice service did not answer. Check your internet and try again.")
    if not audio:
        raise VoiceError("The voice service returned no sound. Try another voice.")
    return audio, marks
async def _many(texts, voice, rate, pitch):
    gate = asyncio.Semaphore(4)  # a few clips at a time

    async def one(text):
        async with gate:
            audio, _ = await _synthesize(text, voice, rate, pitch)
            if not audio:
                raise VoiceError("No sound returned.")
            return audio

    return await asyncio.gather(*(one(text) for text in texts))


@st.cache_data(max_entries=10, ttl=3600, show_spinner=False)
def synthesize_clips(texts: tuple, voice: str, speed: float, pitch: int) -> list:
    """One mp3 clip per sentence, in order."""
    rate, hz = f"{round((speed - 1) * 100):+d}%", f"{pitch:+d}Hz"
    try:
        return asyncio.run(asyncio.wait_for(_many(texts, voice, rate, hz), 180))
    except Exception:
        raise VoiceError("The voice service did not answer. Check your internet and try again.")