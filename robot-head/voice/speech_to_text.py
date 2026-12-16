"""Reliable speech-to-text for RoboBuddy.

Uses SpeechRecognition + Google's free web speech endpoint (internet required).
Ambient noise is calibrated once before the first listening attempt so the
calibration window does not accidentally consume the beginning of every question.
Google's normal single-transcript mode is used as a fallback if its alternatives
response is empty or in an unexpected format.
"""
from __future__ import annotations

import re
from typing import Any

import speech_recognition as sr

_DANGLING_ENDINGS = {
    "a", "an", "the", "of", "to", "for", "with", "about", "and", "or",
    "in", "on", "at", "from", "by", "is", "are", "was", "were", "who",
    "what", "which", "that", "how", "do", "does", "did", "can", "could",
}


class SpeechToText:
    def __init__(
        self,
        energy_threshold: int = 300,
        pause_threshold: float = 1.0,
        phrase_time_limit: float | None = None,
        listen_timeout: float = 12,
        ambient_calibration_seconds: float = 1.0,
        language: str = "en-IN",
    ) -> None:
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = pause_threshold
        self.recognizer.non_speaking_duration = min(0.5, pause_threshold)
        self.phrase_time_limit = phrase_time_limit
        self.listen_timeout = listen_timeout
        self.ambient_calibration_seconds = ambient_calibration_seconds
        self.language = language
        self.last_error: str | None = None
        self.last_alternatives: list[str] = []
        self._calibrated = False

    def _calibrate_once(self, source: Any) -> None:
        if self._calibrated:
            return
        print("[STT] Calibrating microphone noise level. Please stay silent briefly...")
        self.recognizer.adjust_for_ambient_noise(
            source, duration=self.ambient_calibration_seconds
        )
        self._calibrated = True
        print(f"[STT] Microphone calibrated (energy threshold={self.recognizer.energy_threshold:.0f}).")

    def listen(self) -> str | None:
        self.last_error = None
        try:
            with sr.Microphone() as source:
                self._calibrate_once(source)
                print("\n" + "=" * 64)
                print("ROBOBUDDY IS LISTENING")
                print("Speak the whole question naturally, then pause briefly.")
                print("=" * 64)
                try:
                    audio = self.recognizer.listen(
                        source,
                        timeout=self.listen_timeout,
                        phrase_time_limit=self.phrase_time_limit,
                    )
                except sr.WaitTimeoutError:
                    self.last_error = "timeout"
                    print("[STT] No speech started before the listening timeout.")
                    return None
        except (OSError, AttributeError) as error:
            self.last_error = "microphone"
            print(f"[STT] Microphone error: {error}")
            print("[STT] Check Windows Settings > Privacy & security > Microphone, and select the correct input device.")
            return None
        except Exception as error:
            self.last_error = "listening"
            print(f"[STT] Listening error: {error}")
            return None
        return self.recognize(audio)

    @staticmethod
    def _clean(text: str) -> str:
        return " ".join(str(text).strip().split())

    @staticmethod
    def _extract_candidates(response: Any) -> list[tuple[str, float]]:
        """Extract transcript alternatives from common Google response shapes."""
        candidates: list[tuple[str, float]] = []
        if isinstance(response, dict):
            results = response.get("result", []) or []
            # Defensive support for a single-result response shape.
            if not results and response.get("alternative"):
                results = [response]
            for result in results:
                if not isinstance(result, dict):
                    continue
                for alternative in result.get("alternative", []) or []:
                    if not isinstance(alternative, dict):
                        continue
                    transcript = " ".join(str(alternative.get("transcript", "")).split())
                    if not transcript:
                        continue
                    try:
                        confidence = float(alternative.get("confidence", 0.0))
                    except (TypeError, ValueError):
                        confidence = 0.0
                    candidates.append((transcript, confidence))
        elif isinstance(response, list):
            # Defensive handling in case a wrapper returns the result list directly.
            candidates.extend(SpeechToText._extract_candidates({"result": response}))
        return candidates

    @staticmethod
    def _candidate_score(text: str, confidence: float) -> float:
        words = re.findall(r"[\w&'-]+", text.lower())
        score = confidence * 2.0 + min(len(words), 20) * 0.035
        if words and words[-1] in _DANGLING_ENDINGS:
            score -= 0.85
        if len(words) >= 4 and len(words[-1]) == 1:
            score -= 0.65
        if words and words[0] in {"who", "what", "when", "where", "why", "how", "which", "can", "could", "does", "do", "is", "are"}:
            score += 0.08
        return score

    @staticmethod
    def _correct_college_acronyms(text: str) -> str:
        """Correct AI&DS speech variants only when college department context is clear."""
        context = text.lower()
        if not re.search(r"\b(hod|head of (the )?department|department|branch|course)\b", context):
            return text
        patterns = [
            r"\bai\s*(?:and|&)\s*ds\b",
            r"\ba\s+i\s+d\s+s\b",
            r"\baids\b",
            r"\baid\s+s\b",
            r"\baid\s+and\s+s\b",
        ]
        for pattern in patterns:
            text = re.sub(pattern, "AI&DS", text, flags=re.IGNORECASE)
        return text

    @staticmethod
    def is_likely_incomplete(text: str) -> bool:
        words = re.findall(r"[a-z0-9&'-]+", text.lower())
        if not words:
            return True
        if words[-1] in _DANGLING_ENDINGS:
            return True
        if len(words) >= 4 and len(words[-1]) == 1 and words[-2] in {"of", "in", "at", "for", "and"}:
            return True
        return False

    def recognize(self, audio: Any) -> str | None:
        self.last_error = None
        self.last_alternatives = []
        candidates: list[tuple[str, float]] = []

        # First request alternatives so a more complete transcript can win.
        try:
            response = self.recognizer.recognize_google(
                audio, language=self.language, show_all=True
            )
            candidates = self._extract_candidates(response)
        except sr.RequestError as error:
            self.last_error = "service"
            print(f"[STT] Google speech recognition service error: {error}")
            return None
        except sr.UnknownValueError:
            # Continue below with normal mode; it may still return a transcript.
            candidates = []
        except Exception as error:
            print(f"[STT] Alternatives recognition unavailable; trying standard mode ({error}).")
            candidates = []

        # Important fallback: show_all=True can return an empty/unexpected payload.
        # Standard mode is the simpler path that worked in the earlier version.
        if not candidates:
            try:
                plain_text = self.recognizer.recognize_google(
                    audio, language=self.language, show_all=False
                )
                plain_text = self._clean(plain_text)
                if plain_text:
                    candidates = [(plain_text, 0.0)]
            except sr.UnknownValueError:
                self.last_error = "unrecognized"
                print("[STT] Google could not decode this recording. Please speak clearly and try again.")
                return None
            except sr.RequestError as error:
                self.last_error = "service"
                print(f"[STT] Google speech recognition service error: {error}")
                return None
            except Exception as error:
                self.last_error = "recognition"
                print(f"[STT] Speech recognition failed: {error}")
                return None

        if not candidates:
            self.last_error = "unrecognized"
            print("[STT] Speech was captured, but Google returned no transcript.")
            return None

        self.last_alternatives = [text for text, _ in candidates]
        candidates.sort(key=lambda item: self._candidate_score(item[0], item[1]), reverse=True)
        text = self._correct_college_acronyms(self._clean(candidates[0][0]))

        print("[STT] Transcription candidate(s):")
        for index, (candidate, confidence) in enumerate(candidates[:3], start=1):
            print(f"  {index}. {candidate} (confidence={confidence:.2f})")

        if self.is_likely_incomplete(text):
            self.last_error = "incomplete"
            print(f"[STT] Possible incomplete question detected: {text}")
            print("[STT] Please repeat the full question; it will not be sent to the AI yet.")
            return None

        print(f"[STT] Complete recognized question: {text}")
        return text


if __name__ == "__main__":
    print("ROBOBUDDY SPEECH-TO-TEXT LIVE TEST")
    print("Speak one question after the microphone calibration prompt.")
    stt = SpeechToText()
    text = stt.listen()
    print(f"Recognized text: {text}" if text else f"No text recognized (reason={stt.last_error}).")
