# Combined RoboBuddy voice update

## Integrated
- Combined the supplied physical-speaker and live-streaming firmware into one active Arduino sketch.
- Preserved both supplied originals as `.ino.txt` references.
- Removed the duplicate active `.ino` files from the selected sketch folder to avoid Arduino duplicate `setup()` / `loop()` compilation.
- Kept the existing `/api/live` WebSocket audio path and existing College AI/TTS backend.
- Restored dashboard pairing request, approval polling and heartbeat handling from the physical-speaker sketch.
- Added selectable Whisper language hints: auto / Tamil / English.
- Replaced dual-microphone averaging with per-block selection of the stronger channel to avoid possible phase cancellation between independent microphones.
- Added bounds checks for I2S frame counts and PCM block handling.
- Moved speaker I2S writes out of the WebSocket callback into a dedicated FreeRTOS playback task and bounded queue.
- Added a pending playback-block counter so the session does not disconnect in the small interval between a queue receive and the playback task starting.
- Added RMS diagnostics and retained the speaker tone test.
- Replaced embedded Wi-Fi credentials with placeholders in the new active firmware.

## Not changed
- Existing Gemma 3 4B model selection.
- Existing FAISS retrieval and college knowledge base.
- Existing College AI API and RoboBuddy bridge API implementations.
- Existing Python TTS voice selection/cache and server-side speech-recognition pipeline.

## Validation status
The ZIP structure and Python source files were preserved. The new Arduino sketch was checked for integration consistency against the existing `/api/live`, pairing and heartbeat routes. Hardware compilation, microphone channel calibration, Wi-Fi throughput, actual language recognition accuracy, Gemma response latency and speaker loudness still require testing on the user's ESP32-S3 and laptop.
