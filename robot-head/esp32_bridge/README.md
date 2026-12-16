# RoboBuddy ESP32 ↔ existing AI bridge (Milestone 1)

## What this package does
- Keeps your existing `ai.robobuddy_ai.RoboBuddyAI` and college/book datasets on Windows.
- Exposes a small LAN HTTP API (`POST /api/ask`) for the ESP32.
- Provides an ESP32-S3 Arduino sketch that joins Wi-Fi, sends a typed test question, and prints the existing AI's answer.
- The laptop is the **server** for this stage; it must remain on while the head uses this architecture.

This is intentionally the first integration milestone. It does **not yet** drive the separate SPI TFT, read the unidentified microphone module, or stream audio. We must confirm display driver/pins and microphone model before implementing those parts safely. The sketch's Serial Monitor input proves AI connectivity without risking hardware.

## A. Install bridge dependencies (Windows PowerShell)
Run from the project root `RoboBuddyHead1`:

```powershell
python -m venv .venv-bridge
.\.venv-bridge\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-integration.txt
```

If your existing `.venv` already has the original requirements installed, you may instead activate it and run `pip install fastapi "uvicorn[standard]" pydantic`.

## B. Start the AI server
In PowerShell, from the `RoboBuddyHead1` root:

```powershell
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```

Test in a second PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
$body = @{ question = 'Who is the principal?' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/ask -ContentType 'application/json' -Body $body
```

If Windows Firewall asks, allow Python on **Private networks only**. Both laptop and ESP32 must be on the same Wi-Fi/LAN. Avoid guest Wi-Fi/client isolation.

### Optional token
For a simple shared token, set it before starting server:

```powershell
$env:ROBOBUDDY_DEVICE_TOKEN = 'replace-with-a-long-random-token'
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```
Then put the same token in `DEVICE_TOKEN` in the `.ino` sketch. Use a trusted private network; plain HTTP is not encrypted.

## C. Configure Arduino IDE
1. Install Arduino IDE.
2. In Boards Manager install **esp32 by Espressif Systems**.
3. Install library **ArduinoJson** by Benoit Blanchon.
4. Open `firmware/RoboBuddyESP32/RoboBuddyESP32.ino`.
5. Select a suitable **ESP32S3 Dev Module** board and the correct USB/COM port.
6. Replace `WIFI_SSID`, `WIFI_PASSWORD`, and `SERVER_URL`.
7. Find laptop IPv4 address with `ipconfig`. Set server URL to `http://LAPTOP_IPV4:8000/api/ask` (never use `localhost` in ESP32 firmware).
8. Upload; open Serial Monitor at **115200 baud**; type `Who is the principal?` and press Enter.

## D. Acceptance test
Expected sequence:
1. ESP32 reports Wi-Fi connected and its IP.
2. Serial Monitor shows HTTP status 200.
3. Answer matches the existing Python AI's answer for the same question.

If it fails:
- `connection refused`/timeout: check server running, laptop IP, same Wi-Fi, firewall.
- HTTP 401: token mismatch.
- HTTP 500: inspect server terminal.
- HTTP 422: request body is malformed.

## E. Hardware safety and next milestone
Your photo shows a separate red PCB marked `3.5" TFT SPI 480x320 V1.0`, plus a separate ESP32-S3-N16R8 development board. It is not the previously discussed integrated 5-inch board. Do not use generic 5-inch board pin mappings for it.

Before adding TFT or audio wiring, identify the exact TFT controller (likely but not guaranteed ILI9488), touch controller, module pinout, and the round microphone module. Then assign non-conflicting GPIOs and add the correct display/audio libraries. Do not connect the battery or adjustable converter until the battery cell arrangement, polarity, and measured output voltage are verified.

## Architecture limitation
This is a laptop-hosted AI architecture by your latest request. The laptop must be running the Python AI server for answers. The ESP32 head is a separate physical device and can run independently from the laptop physically, but it depends on that server over Wi-Fi. It is not yet fully standalone/cloud-only.
