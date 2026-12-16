"""Language detection and speech-text normalization for RoboBuddy.

Tamil Unicode responses use the Indian Tamil neural voice; English responses
use the Indian English neural voice. Roman Tanglish cannot be classified
reliably from spelling alone.
"""
from __future__ import annotations

import os
import re

ENGLISH_VOICE = os.getenv(
    "ROBOBUDDY_TTS_ENGLISH_VOICE",
    "en-IN-NeerjaNeural",
)
TAMIL_VOICE = os.getenv(
    "ROBOBUDDY_TTS_TAMIL_VOICE",
    "ta-IN-PallaviNeural",
)


def detect_text_language(text: str) -> str:
    """Detect Tamil-script output; otherwise use Indian English."""
    value = str(text or "")
    return "ta" if any("\u0B80" <= ch <= "\u0BFF" for ch in value) else "en"


def select_voice(text: str) -> tuple[str, str]:
    language = detect_text_language(text)
    return (language, TAMIL_VOICE if language == "ta" else ENGLISH_VOICE)


def prepare_tts_text(text: str) -> str:
    """Normalize formatting and common college abbreviations for clearer speech.

    This changes only the spoken copy; the API's displayed answer remains intact.
    """
    value = str(text or "").strip()
    value = value.replace("**", "").replace("__", "").replace("`", "")
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"(?i)\bP\.?\s*T\.?\s*Lee\b", "P T Lee", value)
    value = re.sub(
        r"(?i)\bC\.?\s*N\.?\s*C\.?\s*E\.?\s*T\.?\b",
        "C N C E T",
        value,
    )
    value = re.sub(r"(?i)\bAI\s*&\s*DS\b", "AI and Data Science", value)

    # For Tamil answers, render common college names/acronyms in Tamil script.
    if any("\u0B80" <= ch <= "\u0BFF" for ch in value):
        value = re.sub(r"(?i)\bP\s+T\s+Lee\b", "பி டி லீ", value)
        value = re.sub(r"(?i)\bC\s+N\s+C\s+E\s+T\b", "சி என் சி இ டி", value)
        value = re.sub(
            r"(?i)\bAI\s+and\s+Data\s+Science\b",
            "செயற்கை நுண்ணறிவு மற்றும் தரவு அறிவியல்",
            value,
        )

    return value.strip()
