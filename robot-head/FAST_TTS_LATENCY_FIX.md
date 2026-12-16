# RoboBuddy Fast TTS latency fix

## What this fixes
- Removes expensive FFmpeg loudness normalization in favor of a faster volume/limiter filter.
- Caches generated PCM in the laptop server (up to 24 answers) so repeated questions/responses are served immediately.
- Logs synthesis time and cache hits.
- Removes the automatic second TTS request after HTTPClient read timeout, which previously made the user wait through two long attempts.

## Install
1. Extract this ZIP. Open the `RoboBuddyHead1` folder (the folder that contains `esp32_bridge`, `microphone`, and `tools`).
2. Stop the currently running Uvicorn process with Ctrl+C.
3. In PowerShell, from that exact folder run: `python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000`
4. Upload `microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino` to ESP32-S3. Update Wi-Fi SSID/password and laptop IP if needed.
5. Test one question and inspect laptop logs. First new sentence is a cache MISS and includes `generation=...s`; repeated identical sentence should show `CACHE HIT`.

## Expected behavior / limitations
- A first, never-before-spoken answer still requires online Edge Neural TTS generation; its time depends on internet/server response.
- Repeated identical answers are cached only until the server restarts.
- Removing loudnorm trades exact loudness normalization for speed.
- The ESP32 speaks the entire answer, so a 109-character response can naturally take several seconds to finish. This is playback duration, not startup delay.
- If the first response still takes too long, send the laptop `[TTS AUDIO]` lines including `generation=...s`; do not just increase the ESP32 timeout.
