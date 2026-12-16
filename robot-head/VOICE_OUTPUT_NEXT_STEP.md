# RoboBuddy Phase: voice answers through laptop speakers

This archive builds on the working ESP32-S3 dual-microphone bridge and adds optional text-to-speech (TTS) playback for answers received at `POST /api/voice`.

## Important scope
- The ESP32 microphone audio still travels to the laptop.
- Faster-Whisper transcribes the audio; RoboBuddy AI generates the answer.
- The **laptop speakers** speak the answer using Microsoft Edge neural TTS (`en-IN-NeerjaNeural`).
- The ESP32 still prints the answer JSON in Serial Monitor. This does not yet output audio through a speaker physically connected to the ESP32.
- TTS runs in a background thread so the HTTP response does not wait for the entire spoken answer.
- Edge TTS requires internet access. If TTS fails, the text API response should still work.

## Install
1. Back up your existing project.
2. Extract this archive to a separate folder first and review the files.
3. Open PowerShell in the extracted `RoboBuddyHead1` project root.
4. Install the additional dependencies using the project's Python interpreter:

```powershell
python -m pip install edge-tts pygame
```

If you choose to install all project requirements, use `python -m pip install -r requirements.txt` from the project root.

## Start the server
Make sure no other server is using port 8000, then run:

```powershell
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```

Leave the terminal open. Make sure the laptop has internet access and its audio output is set to the speakers/headphones you want to use.

## Test
1. Open Arduino Serial Monitor at 115200 baud, reconnect to the correct COM port if it says `[not connected]`.
2. Enter `2` to record CH1, or `1` for CH0, or `m` for the mixed channel.
3. Ask: `What departments are available in our college?`
4. The Serial Monitor should return HTTP 200 and JSON. Shortly after, the laptop should speak the answer.
5. Watch the PowerShell server terminal for `[TTS]` logs.

## Disable TTS
In PowerShell, stop the server with Ctrl+C, then run:

```powershell
$env:ROBOBUDDY_TTS_ENABLED = '0'
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
```

## If TTS doesn't speak
- Check laptop volume and Windows output device.
- Ensure the laptop is online (Edge neural TTS needs internet).
- Install `edge-tts` and `pygame` in the same Python environment used to start Uvicorn.
- Inspect the server terminal for `[TTS ERROR]`.
- The JSON answer should still be returned even if TTS fails.

## Next milestone after this works
Add a hardware speaker output path. Before choosing wiring/code, identify the exact speaker/amp module (for example, MAX98357A I2S amplifier plus a suitable speaker). Do not connect a bare low-impedance speaker directly to ESP32 GPIO. The current mic pins use GPIO4/5/6; keep this voice sketch separate from the TFT sketch until the shared-pin conflict is resolved.
