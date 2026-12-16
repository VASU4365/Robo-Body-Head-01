"""Generate and save English + Tamil TTS samples through the running bridge."""
from pathlib import Path
import wave
import requests

BASE = "http://127.0.0.1:8000"
SAMPLES = [
    ("english", "Hello. I am RoboBuddy. Welcome to our college."),
    ("tamil", "வணக்கம். நான் ரோபோபடி. நமது கல்லூரிக்கு உங்களை வரவேற்கிறேன்."),
]
OUT = Path(__file__).resolve().parent / "tts_samples"
OUT.mkdir(exist_ok=True)

for label, text in SAMPLES:
    print(f"[TEST] Requesting {label} voice...")
    response = requests.post(f"{BASE}/api/tts-audio", json={"text": text}, timeout=90)
    if response.status_code != 200:
        print(f"[FAILED] {label}: HTTP {response.status_code}: {response.text}")
        continue
    voice = response.headers.get("X-Audio-Voice", "unknown")
    language = response.headers.get("X-Audio-Language", "unknown")
    pcm = response.content
    output = OUT / f"{label}_{voice}.wav"
    with wave.open(str(output), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(pcm)
    print(f"[SUCCESS] language={language}, voice={voice}, bytes={len(pcm)}")
    print(f"[SAVED] {output}")
print("Open the two WAV files in the tts_samples folder and listen.")
