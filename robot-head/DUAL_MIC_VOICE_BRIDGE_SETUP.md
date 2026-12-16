# RoboBuddy Dual-Microphone Voice Bridge — Integration Guide

This implementation adds a **voice test sketch** and a raw-PCM endpoint to the existing FastAPI AI bridge.

## What works in this milestone

1. ESP32-S3 captures 5 seconds of I²S microphone audio at 16 kHz.
2. The serial command chooses CH0, CH1, or a mix of both channels.
3. ESP32 sends mono, signed 16-bit PCM over Wi-Fi to `POST /api/voice`.
4. The laptop converts the PCM into a temporary WAV file.
5. Faster-Whisper transcribes the English question locally.
6. The transcript is passed to the existing `RoboBuddyAI.ask()` function.
7. The server returns JSON containing both `transcript` and `answer`.

The Whisper model is loaded only on the first voice request. The first request can be slow because the model may need to download. The laptop must stay powered on and the server must remain running.

## A. Back up your current project

Make a copy of your existing `RoboBuddyHead1` folder before replacing files. This ZIP includes your existing datasets and source code. It does not include your `.venv`.

## B. Install/start the laptop server

Open PowerShell in the project root, for example:

```powershell
cd D:\RoboBuddyHead1
python -m venv .venv-bridge
.\.venv-bridge\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install --upgrade -r requirements.txt
```

If you already have a working virtual environment, activate it instead of creating a new one.

Start the API server:

```powershell
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```

Leave this terminal open. In a second PowerShell window, check the server:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Expected: an `ok: true` response.

## C. Find the laptop's IPv4 address

Run:

```powershell
ipconfig
```

Find the IPv4 address for the Wi-Fi adapter that is connected to the same network as the ESP32. Do not use `127.0.0.1` or `localhost` in the ESP32 sketch.

## D. Configure Arduino IDE

Open:

`microphone\RoboBuddyVoiceBridge\RoboBuddyVoiceBridge.ino`

1. Select your ESP32-S3 board and its COM port.
2. In the sketch, set `WIFI_SSID` and `WIFI_PASSWORD`.
3. Set `SERVER_URL` to `http://YOUR_LAPTOP_IPV4:8000/api/voice`.
4. Leave `DEVICE_TOKEN` empty unless you configured `ROBOBUDDY_DEVICE_TOKEN` on the server. If you did, use the same token in both places.
5. Enable PSRAM in the board's Tools menu if that option exists. The sketch also tries internal heap as a fallback.
6. Upload the sketch and open Serial Monitor at **115200 baud**.

## E. Record and test speech

The sketch is command-driven so it does not record unexpectedly:

- Type `1` and press Enter to record CH0 for 5 seconds.
- Type `2` and press Enter to record CH1 for 5 seconds.
- Type `m` and press Enter to average both channels.
- Type `h` for help.

Wait for `RECORDING NOW`, then speak a complete English question, for example:

> Who is the principal of the college?

After the upload, Serial Monitor should print the HTTP status and JSON response, including the recognized transcript and the RoboBuddy answer.

Test `1`, `2`, and `m` separately. Choose the cleanest transcript, not simply the channel with the highest RMS. If the transcript is empty or wrong, move the microphone closer, reduce background noise, and test the other channel.

## F. Troubleshooting

- **HTTP -1 / connection timeout:** Confirm the laptop IP, same Wi-Fi network, server running, and Windows Firewall allows Python on Private networks.
- **HTTP 404:** Confirm the URL ends exactly in `/api/voice` and that the updated `esp32_bridge/server/app.py` is being run.
- **HTTP 401:** The device token is enabled but the token does not match.
- **HTTP 413:** The server rejected a recording that was too large. The supplied sketch records 5 seconds; do not increase duration without increasing the server limit.
- **HTTP 422 / no clear speech:** The upload arrived, but speech recognition did not detect usable words. Try `1`, `2`, or `m` and speak clearly.
- **HTTP 500:** Read the Python server terminal for the error.
- **Model download/load failure:** Check the laptop's internet access on first use and run `pip install -r requirements.txt` in the active environment.
- **`TypeError: open() got an unexpected keyword argument 'metadata_errors'`:** This indicates an incompatible PyAV version is installed. Run `python -m pip install --upgrade -r requirements.txt` in the same Python environment used to start Uvicorn; the requirements constrain PyAV to a version compatible with faster-whisper.
- **No microphone signal:** Return to the existing dual-microphone RMS test and check the wiring before testing Wi-Fi.

## G. Important pin conflict before combining the TFT

The current microphone test uses GPIO4 for I²S BCLK, GPIO5 for WS, and GPIO6 for SD. The older TFT sketch uses GPIO4 as display RESET. **GPIO4 cannot reliably serve both functions at once.**

For this milestone, use the voice bridge sketch by itself. Before merging it with the TFT face firmware, choose a non-conflicting GPIO map based on the actual ESP32-S3 board and the display's printed pin labels, then test the remapped I²S pins. Do not upload this voice-only sketch expecting it to draw the TFT face; it intentionally focuses on audio and the laptop AI round trip.

## Security note

The endpoint uses plain HTTP on your local network. Only use it on a trusted private Wi-Fi network. If you enable `ROBOBUDDY_DEVICE_TOKEN`, configure the same token in the firmware. Do not publish your Wi-Fi password or token in screenshots or public repositories.
