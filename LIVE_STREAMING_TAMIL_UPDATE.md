# RoboBuddy: live WebSocket voice + Tamil recognition update

## Updated audio path

INMP441 microphone -> ESP32-S3 -> small PCM frames over one WebSocket ->
laptop Faster-Whisper -> existing College AI Assistant -> Edge TTS ->
PCM frames over that same WebSocket -> ESP32-S3 -> MAX98357A speaker.

This removes the old full-recording HTTP upload followed by a separate TTS
download request. The ESP32 sends audio frames while capturing and plays returned
answer frames as they arrive. The server still must recognize the complete
utterance and run AI/TTS. The supplied firmware currently uses a fixed 8.5-second
capture window; it does not yet implement voice-activity end-of-speech detection.
TTS is generated before the first playback frame is sent, then streamed in chunks.

## Preserved components

The existing College AI app, Gemma integration, FAISS index, college data,
existing HTTP endpoints, and original physical-speaker sketch are retained.
A new sketch is added alongside the old one. The bridge's Whisper model becomes
configurable and defaults to `small` for improved multilingual/Tamil recognition.
On a CPU-only laptop this may be slower than `base`; set `ROBOBUDDY_WHISPER_MODEL`
to `base` to prioritize speed.

## 1. Extract safely

Extract the ZIP to a new folder, e.g. `D:\\RoboBuddy_CollegeAI_Integrated_Live`.
Keep your existing working project as a backup.

## 2. Start the laptop services

Terminal 1:
```powershell
cd D:\RoboBuddy_CollegeAI_Integrated_Live\college-ai-assistant
.\START_COLLEGE_AI.ps1
```
Ensure Ollama and the configured Gemma model are running.

Terminal 2:
```powershell
cd D:\RoboBuddy_CollegeAI_Integrated_Live\robot-head
.\.venv\Scripts\Activate.ps1
.\START_ROBOT_BRIDGE.ps1
```
If the new extracted folder has another name, use that actual path. Check
`http://127.0.0.1:8000/api/health` and confirm the bridge is running.

## 3. Arduino libraries and firmware

Install these through Arduino IDE Library Manager:
- WebSockets by Markus Sattler
- ArduinoJson by Benoit Blanchon (v6 or v7)

Open:
`robot-head\\microphone\\RoboBuddyVoiceBridge_PhysicalSpeaker\\RoboBuddyVoiceBridge_LiveStreaming.ino`

Edit `WIFI_SSID`, `WIFI_PASSWORD`, and `SERVER_HOST` (laptop IPv4 from `ipconfig`).
Set `DEVICE_TOKEN` only if you have configured `ROBOBUDDY_DEVICE_TOKEN` on the
bridge. Set `LANGUAGE_HINT` to `auto`, `ta`, or `en`. Use `ta` for a Tamil-only
recognition test; `auto` for mixed Tamil/English questions.

Use the ESP32-S3 board profile/core version compatible with your existing
physical-speaker sketch. The new sketch uses the legacy ESP32 I2S driver API;
compile it for your exact installed board core before flashing. The source ZIP
does not contain a way to verify your physical board/compiler combination.

## 4. Wiring

INMP441: BCLK GPIO4, WS GPIO5, SD GPIO6; L/R=GND for CH0 or 3V3 for CH1.
MAX98357A: BCLK GPIO15, LRC GPIO16, DIN GPIO17.
Connect grounds together. Connect the speaker only to amplifier SPK+ and SPK-.
Never connect SPK- to GND. Disconnect the TFT while testing audio.

## 5. Test

1. Upload the new live sketch.
2. Open Serial Monitor at 115200 baud.
3. Press `t`; confirm the physical speaker plays the test tone.
4. Press `1` for mic CH0, `2` for CH1, or `m` for average channel.
5. Speak during the 8.5-second capture period. The server should return the
   transcript and answer, then the ESP32 should play the answer through MAX98357A.

## 6. Tamil model settings

Default: `small` (more capable than `base` for multilingual speech, but slower
on CPU). To prioritize response time, set this in the bridge PowerShell terminal
before starting the bridge:
```powershell
$env:ROBOBUDDY_WHISPER_MODEL = "base"
```
To return to default:
```powershell
Remove-Item Env:ROBOBUDDY_WHISPER_MODEL -ErrorAction SilentlyContinue
```
The Tamil prompt provides college-related vocabulary but cannot guarantee
perfect transcription. Microphone orientation, gain, noise, distance, and
speaking pace also affect accuracy.

## 7. Troubleshooting

- ESP32 and laptop must be on the same LAN; use the laptop IPv4 in `SERVER_HOST`.
- Allow Python/Uvicorn through Windows Firewall on Private networks.
- WebSocket path is `/api/live`, port 8000.
- If `WebSocketsClient.h` is missing, install WebSockets by Markus Sattler.
- If legacy I2S symbols fail to compile, select the ESP32 Arduino core used by
  the previous working firmware; do not replace your known-good sketch.
- If speaker test is silent, check amplifier power/enable and speaker terminals.
- If Tamil transcription is weak, test `ta` and compare to `auto`.

## Performance note

Streaming removes the separate question-upload transaction and separate
answer-audio-download transaction. It cannot remove the time needed for the
8.5-second capture window, Whisper, the existing Gemma/FAISS response, or TTS.
On the Ryzen 5 CPU-only laptop, `small` can improve recognition at the cost of
inference time; `base` is the faster fallback. No exact latency can be promised
without testing on the actual Wi-Fi, laptop, microphone and ESP32.
