# RoboBuddy physical speaker timeout fix

## Why the previous request failed
The ESP32 received the AI JSON answer, then its separate `/api/tts-audio` request ended with HTTPClient error `-11` (read timeout). That means the audio response did not arrive before the client timed out; it is not evidence that the microphone failed.

## Install
1. Stop the existing Uvicorn server with Ctrl+C.
2. Replace the extracted project's `esp32_bridge/server/app.py` and physical-speaker `.ino` with the versions in this ZIP. Keep a backup first.
3. Install dependencies in the same Python environment: `python -m pip install numpy pyttsx3`.
4. Restart from the project root: `python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000`.
5. Upload the physical-speaker sketch.

## Test in order
- In Arduino Serial Monitor at 115200 baud, type `t`. This plays a local 440 Hz test tone without Wi-Fi or AI.
- If tone works, type `1` and say a short question.
- Watch the laptop server terminal. It should print `[TTS AUDIO] Starting...`, `WAV ready...`, and `Sending ... PCM bytes`.
- If ESP32 still prints `-11`, check whether the server printed those messages or an error. If there is no `[TTS AUDIO] Starting...`, the ESP32 may be pointing to the wrong laptop IP/port or a different server instance.

## Safety
Confirm the MAX98357A board's supported VIN voltage. Common boards accept 5V, but check the specific module. Speaker terminals connect only to SPK+ and SPK-; do not connect SPK- to ground.
