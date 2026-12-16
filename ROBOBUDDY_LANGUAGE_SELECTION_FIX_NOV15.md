# RoboBuddy language selection and transcript validation update

## Dashboard modes
- **Both (Auto):** Whisper auto-detects Tamil or English.
- **Tamil only:** the bridge forces Whisper language `ta`, uses a Tamil-focused initial prompt, and rejects a transcript that is not predominantly Tamil script.
- **English only:** the bridge forces Whisper language `en`, uses an English-focused initial prompt, and rejects a transcript that is not predominantly Latin/English script.

## Dual microphone behavior
Both INMP441 channels continue to be captured simultaneously and transcribed independently. The existing channel quality comparison remains in place. The selected-language check runs before the question is sent to the College AI.

## Important behavior
A transcript rejected by language/script validation is **not** sent to Gemma or the college knowledge retrieval. The dashboard will show a retry message. Auto mode intentionally permits either script and does not force a single language.

## Installation
1. Extract this ZIP over a separate copy of your RoboBuddy project (keep a backup).
2. Replace the project files with the included files, preserving your `.env` and local virtual environments.
3. Restart the bridge server and reload `http://127.0.0.1:8000/`.
4. Choose a language mode before pressing Start Listening.
5. Test Tamil, English, and Both (Auto) separately.

The ESP32 microphone firmware is not changed in this update. It already forwards the dashboard-selected `ta`, `en`, or `auto` mode to `/api/live` and captures both channels.

## Verification limits
The bridge Python file passed `py_compile`, and the script-validation helper was tested with Tamil, English, mixed, and mismatched-script examples. Physical ESP32 microphone quality and Arduino compilation still require testing on the user's hardware. Script detection is a safeguard against obvious mode mismatch, not a guarantee of perfect speech recognition. It may reject legitimate code-switching in Tamil-only or English-only mode; use Both (Auto) for mixed-language sentences.
