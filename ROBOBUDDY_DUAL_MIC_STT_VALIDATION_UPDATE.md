# RoboBuddy dual-microphone speech capture update — 15 November 2026

## What changed

- ESP32-S3 now streams interleaved 16 kHz, signed 16-bit stereo PCM from both INMP441 channels to the laptop. It does not mix the microphones, because mixing can cancel speech when the microphone signals have different phase/placement.
- The bridge splits the stereo recording and runs the existing faster-whisper model independently on CH0 and CH1. It compares language probability, average log probability, no-speech probability and repetition indicators, then chooses the better transcript.
- Weak, repetitive or likely hallucinated transcripts are rejected. The bridge does not call `/api/chat` for rejected audio.
- Dashboard Start/Stop is push-to-talk. Silence no longer ends recording; Stop finalizes the audio. Firmware retains a 20-second safety limit.
- Whisper VAD trimming is disabled for this manually bounded recording so quiet Tamil syllables are less likely to be cut off. The default model is upgraded from `base` to `small`, with beam size 5, prioritizing recognition quality over CPU latency. `ROBOBUDDY_WHISPER_MODEL` and `ROBOBUDDY_WHISPER_BEAM_SIZE` can override these defaults.
- The selected channel, both candidate transcripts, and acoustic-quality metrics are logged as `[MIC STT]` and `[LIVE STT SELECTED]`.
- Existing College AI `app.py`, college data, Gemma integration, embedding model and FAISS retrieval were not modified.

## Hardware wiring (unchanged)

- Both INMP441 microphones: BCLK GPIO 4, WS GPIO 5, DATA GPIO 6.
- Mic 1 L/R -> GND (one I2S slot); Mic 2 L/R -> 3V3 (the other I2S slot).
- MAX98357A: BCLK GPIO 15, LRC GPIO 16, DIN GPIO 17.
- Common ground is required. Power INMP441 modules from 3V3, not 5V.

## Install / run

No new Python package is required. The first run may download the Whisper `small` model (internet required); after download it is cached locally. Since both channels are checked separately, recognition can take longer than the old single-channel `base` configuration. Keep the two existing virtual environments separate and install their respective requirements files only if dependencies are missing:

1. `robot-head`: `python -m pip install -r requirements.txt`
2. `college-ai-assistant`: `python -m pip install -r requirements.txt`
3. In each environment run `python -m pip check`.
4. Start the College AI on port 8001, then the bridge on port 8000.
5. Compile and upload `robot-head/microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino` to the ESP32-S3. Preserve the configured Wi-Fi SSID/password and laptop IP in the sketch.
6. Open `http://127.0.0.1:8000/`, approve the device if prompted, choose Auto/Tamil/English, press Start, speak, then press Stop.

## Diagnostic acceptance test

Run three tests in a quiet room, holding the robot at normal speaking distance:

1. Tamil-only question with language set to Tamil.
2. English-only question with language set to English.
3. Repeat each question with Auto selected.

For each attempt, confirm Serial Monitor reports non-zero RMS for both channels (where both microphones are connected), and bridge logs show two `[MIC STT]` candidate lines followed by one `[LIVE STT SELECTED]` line. Confirm the dashboard transcript matches the spoken question before the answer is produced.

If one channel RMS remains near zero, that is a wiring/slot/microphone fault and cannot be fixed by changing Whisper. If both channels have healthy RMS but both transcripts are wrong, capture a short sample and tune the I2S slot alignment, gain and Whisper model based on the measurements.

## Validation status

Python syntax is checked locally. The ESP32 firmware has not been compiled with the user's exact Arduino toolchain or physically tested with their microphone boards in this environment. Perform the upload and acceptance tests above before treating hardware behavior as verified.
