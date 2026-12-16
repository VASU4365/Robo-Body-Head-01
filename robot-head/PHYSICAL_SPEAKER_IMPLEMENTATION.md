# RoboBuddy ESP32-S3 physical speaker phase

This update keeps the tested dual-INMP441 -> laptop Whisper/AI request flow and adds a physical-speaker return path:

1. ESP32 posts microphone PCM to `/api/voice`.
2. Server returns JSON containing the AI answer (no laptop playback by default).
3. ESP32 posts that answer to `/api/tts-audio`.
4. Windows SAPI via `pyttsx3` generates audio; server converts it to raw 16 kHz mono signed 16-bit PCM.
5. ESP32 streams that PCM to I²S output GPIO 15/16/17, duplicated to stereo, and MAX98357A drives the speaker.

## Hardware map

### INMP441 microphones (same tested map)

| Module pin | ESP32-S3 |
|---|---|
| Both VDD | 3V3 |
| Both GND | GND |
| Both SCK/BCLK | GPIO4 |
| Both WS/LRCL | GPIO5 |
| Both SD/DOUT | GPIO6 (only if modules support shared stereo left/right data) |
| Mic 1 L/R | GND |
| Mic 2 L/R | 3V3 |

### MAX98357A

| Amplifier pin | ESP32-S3 / speaker |
|---|---|
| VIN | 5V/VBUS only if your board/module accepts 5V |
| GND | ESP32-S3 GND |
| BCLK | GPIO15 |
| LRC/LRCLK | GPIO16 |
| DIN | GPIO17 |
| SD/EN | 3V3 only after confirming active-high enable for your exact board |
| GAIN | Leave open initially if your module specifies default gain with pin floating |
| SPK+ | Speaker terminal 1 |
| SPK- | Speaker terminal 2 |

**Never connect SPK- to GND.** The speaker connects only between SPK+ and SPK-. Do not power/wire while USB is connected. Check your exact MAX98357A board's VIN and SD/EN documentation before powering it. Use a suitable 4–8 Ω speaker within module power ratings.

GPIO 15/16/17 are proposed output pins. Verify they are exposed and unused on your exact ESP32-S3 board. Keep TFT disconnected: earlier TFT RESET used GPIO4, which conflicts with mic BCLK.

## Laptop software setup

Run PowerShell from the RoboBuddy project root and install the one additional dependency:

```powershell
python -m pip install pyttsx3
```

This endpoint uses Windows SAPI and does not require Edge TTS internet audio. Keep all existing dependencies/working Python environment intact.

Update the ESP32 sketch values before uploading:

```cpp
const char* WIFI_SSID = "your Wi-Fi name";
const char* WIFI_PASSWORD = "your Wi-Fi password";
const char* SERVER_BASE_URL = "http://YOUR_LAPTOP_IPV4:8000";
```

Find laptop IPv4 with `ipconfig`; use the active Wi-Fi adapter's IPv4 address. Do not use `localhost` in the ESP32 sketch. Laptop and ESP32 must be on the same LAN. Allow Python through Windows Firewall on Private networks.

Start server from project root:

```powershell
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```

If port 8000 is already in use, reuse the existing server or stop the old one before starting a new process. Verify `http://127.0.0.1:8000/api/health` from the laptop browser.

## Arduino setup

1. Install **ArduinoJson** by Benoit Blanchon in Arduino IDE Library Manager.
2. Open `microphone/RoboBuddyVoiceBridge/RoboBuddyVoiceBridge_PhysicalSpeaker.ino`.
3. Edit Wi-Fi and laptop IP values.
4. Select **ESP32S3 Dev Module**, COM6 (or the current actual port), baud 115200.
5. Upload; open Serial Monitor at 115200.
6. First test command `1` or `2` to verify mic capture and transcription.
7. On successful HTTP 200, look for `[TTS] Audio HTTP status: 200`, then `[SPK] Playback complete.`

## Troubleshooting

- `TTS AUDIO ERROR` in server console: install pyttsx3 in the same Python environment; check Windows SAPI; the endpoint may report 500.
- `/api/tts-audio` 404: you started an older server or the wrong project directory. Restart the updated server from this extracted project root.
- Audio HTTP 200 but silent speaker: check amplifier VIN/GND, SD/EN level, GPIO15/16/17 mapping, speaker wiring, and speaker rating. Never ground SPK-.
- HTTP status -1: check laptop IPv4, same Wi-Fi, firewall, and server process.
- Compilation fails on `ArduinoJson.h`: install ArduinoJson via Library Manager.
- `I2S_NUM_1` init fails: board package/driver differs; report the exact compile or Serial error rather than changing pins blindly.
- Speaker and mic both use separate I²S ports in this sketch. This is designed for the ESP32-S3 Arduino core using the legacy `driver/i2s.h` API. If your installed core removed that API, report the compile error; don't mix this sketch with a different I²S API.

This is a hardware integration implementation, not a guarantee of correct sound before the actual module labels, wiring, board package, and first playback test are verified. Test at low volume first.
