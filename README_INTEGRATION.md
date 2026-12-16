# RoboBuddy + Existing College AI Assistant Integration

## What this package does
- Keeps the existing College AI Assistant as the only question-answering model and source of college knowledge.
- The robot bridge forwards recognized questions to `http://127.0.0.1:8001/api/chat`.
- The ESP32-S3 records audio and sends it to the bridge on port 8000.
- The bridge transcribes audio, forwards the transcript to the College AI Assistant, then returns the answer.
- The live WebSocket returns neural female speech PCM to the ESP32, which plays it through MAX98357A.
- Robot-specific AI code, model folders, and robot datasets are not included in this integration package.

## Start the services (two PowerShell windows)
1. Start Ollama on Windows and confirm the exact model is present with `ollama list`. The existing app uses `gemma3:4b`; do not change it if that is the model you already use.
2. Window 1: enter `college-ai-assistant`, then run `./START_COLLEGE_AI.ps1`. The College AI API should be on port 8001.
3. Test in another terminal: `Invoke-RestMethod http://127.0.0.1:8001/`.
4. Window 2: enter `robot-head`, then run `./START_ROBOT_BRIDGE.ps1`. The robot bridge should be on port 8000.
5. Test bridge health: `Invoke-RestMethod http://127.0.0.1:8000/api/health | ConvertTo-Json -Depth 5`.
6. Test a text question: `$body = @{ question = 'Who is the principal of our college?' } | ConvertTo-Json; Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/ask -ContentType 'application/json' -Body $body`.

## ESP32-S3 firmware configuration
Open `robot-head/microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino`. Set `WIFI_SSID`, `WIFI_PASSWORD`, and `SERVER_BASE_URL` to your own Wi-Fi and current laptop IPv4 address. Use `http://<LAPTOP_IPV4>:8000`; do not use `localhost` in ESP32 firmware. This package sanitizes credentials from the uploaded archive, so you must enter them yourself. Keep laptop and ESP32 on the same Wi-Fi.

The current firmware is command-triggered: Serial Monitor `1`, `2`, or `m` starts a live microphone question; capture ends after speech and a short silence. `t` tests the physical speaker. It is not always-listening yet. Test `t` before voice questions. Keep the TFT disconnected during this I2S mic/speaker test because the sketch uses GPIO 4/5/6 for microphone and 15/16/17 for speaker.

## Natural female voice
The ESP32 speaker TTS defaults to Microsoft Edge Neural `en-IN-NeerjaNeural` for English and `ta-IN-PallaviNeural` for Tamil. Tamil speech is slowed to `-10%` and English to `-3%` for clearer articulation. It requires internet access. Windows SAPI is the fallback. TTS audio is normalized to 16 kHz mono signed 16-bit PCM for the ESP32.

## Network note
Windows Firewall must allow Python on Private networks. The laptop is the server and must remain running; the ESP32 cannot run the full model locally. The bridge uses `COLLEGE_AI_BASE_URL`, defaulting to `http://127.0.0.1:8001`.

## Scope and validation
The bridge changes are designed to preserve the existing `/api/voice`, `/api/ask`, pairing, dashboard, and `/api/tts-audio` contracts. The bridge no longer imports or initializes the robot's separate AI model. Test the Python services and then hardware on the actual device; compilation/upload and physical sound cannot be verified in this environment.


## Bilingual voice update
See `BILINGUAL_VOICE_SETUP.md` for English Neerja + Tamil Pallavi Neural TTS, multilingual Whisper auto-detection, and the laptop WAV test. The physical ESP32 endpoint remains `/api/tts-audio` with 16 kHz mono s16le PCM.


## Combined live voice firmware
Use `robot-head/microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/` as the single active combined Arduino sketch. See `README_COMBINED_FIRMWARE.md` in that folder for setup and serial commands. The two original sketches are preserved under `robot-head/microphone/reference_sketches/` as text references.

## Audio accuracy and speed update
Read `ROBOBUDDY_AUDIO_ACCURACY_LATENCY_UPDATE.md` for the archive audit, the hardware-vs-browser Whisper setting mismatch, the microphone conditioning/channel-lock changes, bilingual speech adjustments, and a controlled test procedure.


## Latest dual-microphone dashboard update
See `ROBOBUDDY_DUAL_MIC_DASHBOARD_UPDATE.md` for the Start/Stop dashboard microphone controls, Auto/Tamil/English recognition selection, and simultaneous dual-channel capture behavior.
