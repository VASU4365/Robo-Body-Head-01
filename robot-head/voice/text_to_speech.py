"""RoboBuddy bilingual Microsoft Edge Neural Text-to-Speech.

Tamil-script responses: ta-IN-PallaviNeural
Other responses:       en-IN-NeerjaNeural
This module plays audio through the Windows/laptop audio output. The ESP32
physical speaker uses the bridge /api/tts-audio endpoint instead.
"""
from __future__ import annotations
import asyncio
import os
import re
import tempfile
import time
from pathlib import Path

import edge_tts
import pygame
from voice.language_voice import select_voice, prepare_tts_text


class TextToSpeech:
    def __init__(self, voice=None, rate=None, volume="+0%"):
        # Explicit voice remains supported for backwards compatibility.
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.audio_dir = Path(tempfile.gettempdir()) / "RoboBuddyTTS"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self._initialize_audio()
        print("[TTS] Bilingual Neural Text-to-Speech initialized.")
        print("[TTS] Automatic voice selection:")
        print("[TTS] English:", os.getenv("ROBOBUDDY_TTS_ENGLISH_VOICE", "en-IN-NeerjaNeural"))
        print("[TTS] Tamil:", os.getenv("ROBOBUDDY_TTS_TAMIL_VOICE", "ta-IN-PallaviNeural"))

    def _initialize_audio(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=24000, size=-16, channels=1, buffer=512)
            print("[TTS] Laptop audio system initialized.")
        except Exception as exc:
            print("[TTS ERROR] Audio initialization failed:", exc)

    @staticmethod
    def _clean_text(text):
        if text is None:
            return ""
        text = str(text).strip()
        text = text.replace("**", "").replace("__", "").replace("`", "")
        text = re.sub(r"\s+", " ", text)
        text = text.replace("P.T. Lee CNCET", "P T Lee C N C E T")
        text = text.replace(" / ", " or ")
        return text.strip()

    def _prepare_text(self, text):
        return prepare_tts_text(self._clean_text(text))

    async def _generate_audio(self, text, output_file, voice, rate):
        communicate = edge_tts.Communicate(
            text=text, voice=voice, rate=rate, volume=self.volume
        )
        await communicate.save(str(output_file))

    @staticmethod
    def _wait_until_finished():
        while pygame.mixer.music.get_busy():
            time.sleep(0.05)

    def speak(self, text, on_playback_start=None):
        text = self._prepare_text(text)
        if not text:
            print("[TTS] Empty response.")
            return False

        language, detected_voice = select_voice(text)
        voice = self.voice or detected_voice
        if self.rate is not None:
            rate = self.rate
        elif language == "ta":
            rate = os.getenv("ROBOBUDDY_TTS_TAMIL_RATE", "-10%")
        else:
            rate = os.getenv("ROBOBUDDY_TTS_ENGLISH_RATE", "-3%")
        audio_file = self.audio_dir / f"speech_{time.time_ns()}.mp3"
        print(f"[TTS] Detected language: {language}; selected voice: {voice}; rate: {rate}")
        print("[ROBOBUDDY]", text)
        try:
            self.stop()
            asyncio.run(self._generate_audio(text, audio_file, voice, rate))
            if not audio_file.exists() or audio_file.stat().st_size < 500:
                raise RuntimeError("Neural TTS returned an empty audio file")
            pygame.mixer.music.load(str(audio_file))
            pygame.mixer.music.play()
            if callable(on_playback_start):
                try:
                    on_playback_start()
                except Exception as callback_error:
                    print("[TTS] Playback callback failed:", callback_error)
            self._wait_until_finished()
            print("[TTS] Speech completed.")
            return True
        except Exception as exc:
            print(f"[TTS ERROR] {type(exc).__name__}: {exc}")
            return False
        finally:
            time.sleep(0.15)
            try:
                audio_file.unlink(missing_ok=True)
            except OSError:
                pass

    def stop(self):
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass

    def shutdown(self):
        try:
            self.stop()
            if pygame.mixer.get_init():
                pygame.mixer.quit()
        except Exception:
            pass

    def test(self):
        return self.speak(
            "Hello. I am RoboBuddy. Welcome to P T Lee Chengalvaraya Naicker "
            "College of Engineering and Technology. How can I help you today?"
        )


if __name__ == "__main__":
    tts = TextToSpeech()
    try:
        print("English voice test:")
        tts.speak("Hello. I am RoboBuddy. Welcome to our college.")
        print("Tamil voice test:")
        tts.speak("வணக்கம். நான் ரோபோபடி. நமது கல்லூரிக்கு உங்களை வரவேற்கிறேன்.")
    finally:
        tts.shutdown()
