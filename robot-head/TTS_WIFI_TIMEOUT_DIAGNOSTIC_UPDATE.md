# RoboBuddy TTS / Wi-Fi timeout diagnostic update

This update disables ESP32 Wi-Fi modem sleep, enables auto-reconnect, logs Wi-Fi disconnect reason/IP events, logs RSSI and Wi-Fi status when TTS fails, and retries the TTS request once. It does not claim to fix a physical power-supply drop by software alone.

## Required diagnosis

1. Stop all running Uvicorn servers with Ctrl+C.
2. From the project root, start exactly one server: `python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000`.
3. Run `python tools/test_tts_endpoint.py --base-url http://127.0.0.1:8000` on the laptop. It must report HTTP 200 and valid 16 kHz mono s16le PCM.
4. Upload the updated `microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino`.
5. Keep the laptop server terminal visible, ask a short question, and compare the server logs with ESP32 serial logs.

## Interpreting the result

- If the server never logs `[TTS AUDIO] Starting neural TTS`, the ESP32 is not reaching this route or the wrong/stale server process is running. Check `/api/debug/routes`, server IP, Windows Firewall, and network isolation.
- If the server logs TTS generation/conversion but the ESP32 gets `-11`, the response is taking too long or the TCP connection is being interrupted. Use the timestamped logs to locate the stage.
- If `[WIFI EVENT] Disconnected` appears during speaker playback, check power first: use a stable regulated supply suitable for the MAX98357A, common GND, short power wires, and do not power the amplifier/speaker from the ESP32 3V3 pin. A speaker amplifier current transient can cause voltage dips or RF/ground noise; firmware cannot correct a physical supply problem.
- If HTTP 200 arrives and `[SPK] Playback complete` appears but there is no sound, inspect amplifier power, EN/SD pin requirements, I2S GPIOs, and SPK+/SPK- wiring. Never connect SPK- to GND.

The current mode remains serial-triggered (`1`, `2`, `m`); this update does not add hands-free VAD.
