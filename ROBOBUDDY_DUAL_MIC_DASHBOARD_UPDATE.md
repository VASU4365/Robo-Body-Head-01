# RoboBuddy Dual-Microphone Dashboard Update

## What changed
- Added a Start/Stop microphone button to `http://127.0.0.1:8000/`. It controls the ESP32-S3 microphones, not the laptop microphone.
- Added Auto / Tamil / English recognition selection. Use Tamil mode when speaking only Tamil; use Auto for mixed Tamil and English.
- Added a persistent ESP32 control WebSocket. The dashboard sends start/stop commands to the approved device.
- The active firmware samples both INMP441 I2S channels simultaneously and uses short-block dual-microphone diversity selection with hysteresis. It does not electrically combine the two microphone waveforms, which can cause phase cancellation.
- Capture ends on the dashboard Stop command, 650 ms of detected silence, or the 9-second safety limit.
- Added a guard against obvious repeated-vowel / repeated-short-token Whisper hallucinations so these are not sent to the college AI.
- Preserved the existing College AI `/api/chat` call, Gemma model, FAISS index construction, and college data files.

## Install and use
1. Extract this ZIP to a new folder (keep your previous folder as backup).
2. Start the College AI server on port 8001 as before.
3. Start the bridge from `robot-head` using `START_ROBOT_BRIDGE.ps1`.
4. Open `http://127.0.0.1:8000/` in the laptop browser.
5. Ensure the ESP32 is on Wi-Fi and pairing is APPROVED. The dashboard must show `Control channel: Connected`.
6. Select Auto, Tamil, or English. Click **Start listening**, speak, then click **Stop listening**. A short silence also ends capture automatically.
7. The dashboard shows the recognized transcript and final answer.

## Hardware checks
- Both INMP441 microphones share BCLK GPIO4, WS GPIO5, DATA GPIO6.
- Mic 1 L/R must be GND; Mic 2 L/R must be 3V3.
- Both microphones require 3.3V and common GND. Do not connect their SD outputs to separate ESP32 pins; they share the I2S data line and occupy opposite I2S slots.
- During capture, Serial Monitor should show both `CH0 RMS` and `CH1 RMS` changing when you speak. If one stays near zero, check that microphone's power, L/R selection, solder joints and shared clock/data wiring.
- The firmware sketch is `robot-head/microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino`. Update Wi-Fi credentials and laptop IP in that sketch before upload.

## Important validation note
Python syntax and archive integrity were checked. This environment cannot compile the sketch against the user's installed Arduino ESP32 toolchain or test the physical microphones, so upload and hardware validation are still required. If Arduino reports a compile error, share the complete first error block and the selected board/core version.
