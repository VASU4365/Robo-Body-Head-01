# RoboBuddy Cancel / Stop Button — 19 Nov 2026

Only this feature was added. Recognition, College AI, dataset, TTS and ESP32 firmware are unchanged.

## Files changed (3)
1. `robot-head/dashboard/index.html` – new red **⛔ Cancel / Stop** button next to Start listening.
2. `robot-head/esp32_bridge/server/app.py` – new `POST /api/cancel` endpoint + cancel checks in the live voice session.
3. `college-ai-assistant/static/index.html` – new **Stop ■** button on the chat page while an answer is loading.

## How it behaves
- Robot dashboard: button is enabled while listening, recognizing, waiting for the AI answer, or while the answer is being spoken. Press it and the question is abandoned; status shows "Cancelled" and Start listening works again immediately.
- Closing the live connection makes the ESP32 stop receiving/playing the answer (no firmware change needed). At most a fraction of a second of already-buffered audio may still play.
- Chat page: during "Thinking...", a Stop button appears. It cancels the request, shows "Stopped", and re-enables Send.

## Install
Replace the three files above (keep a backup), restart the bridge server, refresh the dashboard (Ctrl+F5).

## Known limitation
Ollama (gemma3:4b) is not interrupted — it finishes its short reply (max 192 tokens) in the background and the result is discarded. Cancelling does not slow the next question by more than that remaining time.
