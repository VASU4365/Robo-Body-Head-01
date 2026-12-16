# RoboBuddy bilingual voice integration (English + Tamil)

## What has been changed

- The bridge still forwards every recognized question to the existing College AI Assistant at `http://127.0.0.1:8001/api/chat`.
- The College AI model, retrieval code and college data are not changed by this voice integration.
- Faster-Whisper is now allowed to auto-detect spoken language instead of forcing `language="en"`; this is required for Tamil questions from the ESP32 microphone.
- TTS chooses `en-IN-NeerjaNeural` for English-script answers and `ta-IN-PallaviNeural` when Tamil Unicode characters are present.
- The `/api/tts-audio` response remains raw 16 kHz, mono, signed 16-bit PCM for the ESP32/MAX98357A firmware.
- Tamil neural TTS does not silently fall back to an English Windows SAPI voice. If the online Tamil voice cannot be reached, the endpoint returns an error so the wrong language is not played.
- The laptop `TextToSpeech` helper also selects the voice automatically for English/Tamil.

## Start services

1. Start Ollama and confirm the configured model is available using `ollama list`.
2. Start the College AI Assistant in its own terminal from `college-ai-assistant` using `./START_COLLEGE_AI.ps1`.
3. Confirm `http://127.0.0.1:8001/` opens.
4. In a second terminal, start the bridge from `robot-head` using `./START_ROBOT_BRIDGE.ps1`.
5. Confirm `http://127.0.0.1:8000/api/health` returns `ok: true`.

## Test both voices before connecting the ESP32

From the `robot-head` folder, with the bridge running:

```powershell
python .	ools	est_bilingual_tts.py
```

Listen to both WAV files in `tools	ts_samples`. Check the response headers printed in the terminal: English should use `en-IN-NeerjaNeural`; Tamil should use `ta-IN-PallaviNeural`.

## ESP32-S3 physical speaker flow

The supplied `RoboBuddyVoiceBridge_PhysicalSpeaker.ino` firmware sends microphone PCM to `/api/voice`, receives the answer text, then requests `/api/tts-audio` and streams PCM to MAX98357A. The audio response format and endpoint contract are preserved.

Before uploading, edit only these firmware settings for your local setup:

- `WIFI_SSID`
- `WIFI_PASSWORD`
- `SERVER_BASE_URL` = `http://<LAPTOP_IPV4>:8000`
- `DEVICE_TOKEN` only if `ROBOBUDDY_DEVICE_TOKEN` is configured on the server

Use `ipconfig` on the laptop to find its Wi-Fi IPv4 address. Laptop and ESP32 must be on the same Wi-Fi. Allow Python through Windows Firewall on Private networks if prompted.

The supplied firmware is command-triggered: Serial Monitor `1`, `2`, or `m` starts a 5-second recording; `t` tests the speaker; `h` prints help. It is not an always-listening wake-word system.

## Important notes

- Both Edge Neural voices require internet access on the laptop.
- Tamil script is detected automatically. Romanized Tanglish is not reliably distinguishable from English; speak Tamil naturally so Whisper can return Tamil script, or add a language selection command in a later phase.
- This archive's `college-ai-assistant/data` folder contains the text files present in the uploaded ZIP. If your live original project has additional data files, keep those in your actual project and do not replace that folder with this archive's subset.
- The uploaded archive does not include the full trained model/cache files; the College AI app may download/load embedding and Ollama models on first startup.
- Python syntax checks do not prove the Edge TTS network service, ESP32 firmware compilation, Wi-Fi, wiring, amplifier or physical speaker works. Those must be tested on your laptop and actual hardware.


## November 2026 performance update

See `ROBOBUDDY_BILINGUAL_SPEED_VOLUME_UPDATE.md` for the faster `base` Whisper default, automatic end-of-speech capture, modest safe audio gain, and Gemma keep-alive settings.
