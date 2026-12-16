# RoboBuddy Mixed Tamil + English Recognition Update — 18 Nov 2026

## Goal
Improve the **Both (Auto)** mode for a speaker who naturally mixes Tamil and English in one sentence, for example:

`நான் tomorrow collegeக்கு போகிறேன். I have a practical exam.`

## What changed
- Both microphones (CH0 and CH1) are still captured and evaluated independently.
- In **Both (Auto)** mode, each microphone channel is now transcribed twice using two separate multilingual prompt strategies:
  1. A general Tamil-English prompt.
  2. A code-switch-focused prompt that explicitly asks Whisper to preserve Tamil words in Tamil script and English words in Latin script, without translating or omitting either language.
- The existing acoustic-quality scoring remains the main selection signal. A small preference is added when a candidate contains both Tamil and Latin scripts, which is useful for mixed-language sentences.
- Tamil-only and English-only modes keep their existing single-pass forced-language behavior.
- Existing College AI model, dataset, retrieval, APIs, ESP32 firmware, dashboard controls, and TTS are not changed.

## Performance note
Both (Auto) mode now performs up to four Whisper decoding passes (two prompts × two microphone channels), rather than two. Recognition may take longer. This extra work is limited to Auto mode; Tamil-only and English-only modes are unchanged.

## Install
1. Stop the RoboBuddy bridge server.
2. Back up your current project folder.
3. Extract this ZIP to a temporary folder.
4. Copy the updated project folder over your existing project, or replace only:
   `robot-head/esp32_bridge/server/app.py`
5. Do not replace your college AI data/model folders or ESP32 firmware.
6. Restart the bridge using your normal startup script and refresh the dashboard.
7. Select **Both (Auto)** and test a sentence that mixes Tamil and English naturally.

## Test phrase
`நான் tomorrow collegeக்கு போகிறேன். I have a practical exam.`

Speak naturally at a steady pace, close to the microphones, with a short pause between clauses. Do not read the example too quickly.

## Diagnostic logs
Please collect all `[MIC STT]` lines and the `[LIVE STT SELECTED]` line. The log now includes `prompt=standard` or `prompt=mixed`, plus `both_scripts=True/False`.

## Validation status and limitations
- Python syntax compilation passed for the updated `app.py`.
- The ZIP was rebuilt from the user's latest supplied project archive.
- Physical INMP441 testing and real Whisper recognition tests have not been performed in this environment.
- This is a targeted recognition improvement, not a guarantee of perfect transcription. Whisper can still miss words depending on pronunciation, noise, microphone gain, distance, and speech speed.
