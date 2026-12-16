# RoboBuddy Combined Live Voice Firmware

This folder now contains **one active Arduino sketch**:

`RoboBuddyVoiceBridge_PhysicalSpeaker.ino`

It combines the physical-speaker and live-WebSocket versions. The two uploaded source sketches have been preserved as `.ino.txt` reference copies under:

`robot-head/microphone/reference_sketches/`

## Why one sketch?

Arduino IDE compiles every `.ino` file in the selected sketch folder. Keeping both previous sketches in the same folder can create duplicate `setup()` / `loop()` definitions. This folder therefore contains only the combined active `.ino`.

## Features

- Dual INMP441 microphone input on GPIO 4/5/6.
- Manual channel selection (CH0 / CH1) and automatic stronger-channel selection.
- Live WebSocket audio transfer to the existing `/api/live` endpoint.
- Existing laptop College AI Assistant and TTS pipeline are retained.
- Physical MAX98357A speaker output on GPIO 15/16/17.
- Dedicated FreeRTOS speaker playback task with a bounded queue.
- Existing dashboard device-pairing request/status/heartbeat flow.
- Selectable Whisper language hint: automatic, Tamil, or English.
- RMS diagnostics and a 440 Hz speaker test.

## Required Arduino libraries

- WebSockets by Markus Sattler
- ArduinoJson by Benoit Blanchon (v6 or v7)
- Espressif ESP32 board package

## Before uploading

1. Open `RoboBuddyVoiceBridge_PhysicalSpeaker.ino` in Arduino IDE.
2. Set `WIFI_SSID`, `WIFI_PASSWORD`, and `SERVER_HOST` at the top.
3. Set `DEVICE_TOKEN` only if `ROBOBUDDY_DEVICE_TOKEN` is configured on the laptop.
4. Select **ESP32S3 Dev Module** and the correct COM port.
5. Upload and open Serial Monitor at **115200 baud**.
6. Start the RoboBuddy bridge on port 8000 and the College AI server on port 8001.
7. Approve the device in the laptop dashboard.

## Serial commands

- `1`: use INMP441 CH0 (L/R=GND)
- `2`: use INMP441 CH1 (L/R=3V3)
- `m`: automatically select the stronger microphone channel per audio block
- `l`: cycle language hint `auto -> ta -> en -> auto`
- `t`: play the speaker test tone
- `h`: help

## Language recognition note

`auto` lets the existing Whisper model detect the spoken language. If a short Tamil or English utterance is misdetected, use `l` to force `ta` or `en` for the next question. This is a selectable hint, not a separate language-identification model. Mixed Tamil-English/Tanglish speech can still be ambiguous to speech recognizers.

## Audio tuning

The sketch logs CH0, CH1 and selected-channel RMS values. If the microphone is too quiet, first verify wiring, microphone orientation, L/R pin levels and 3V3/GND. Do not keep increasing software gain blindly: it also amplifies noise and may clip.

The firmware applies only mild speaker gain and clipping protection. Software gain cannot increase the physical output power of the MAX98357A. For more volume, verify the amplifier supply, speaker impedance/rating, module GAIN configuration and wiring. Never connect SPK- to GND.

## Important limitations

- The firmware source has been integrated and statically reviewed, but it has **not** been compiled with your exact Arduino board package/libraries or tested on your physical ESP32/microphones/amplifier in this environment.
- The live server endpoint performs speech recognition, College AI inference and TTS after it receives the complete utterance. WebSocket streaming reduces the extra HTTP round trip for audio playback, but it does not make Gemma inference instantaneous.
- Existing Gemma 3 4B, FAISS retrieval, College AI knowledge files and server APIs have not been replaced by this firmware update.
