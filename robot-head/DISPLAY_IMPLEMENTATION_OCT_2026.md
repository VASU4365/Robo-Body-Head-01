# RoboBuddy display and question-related reactions

## What's included

- `display/robot_display.py`: optional Tkinter display showing the current question, RoboBuddy's answer, status, and a friendly robot face.
- `display/face.py`: draws expressions with Canvas shapes; it does not require image assets.
- `display/emotions.py`: simple rule-based expressions selected from the question and answer.
- `voice/voice_assistant.py`: integrated display updates for startup welcome, listening, question received, thinking, response, speaking, errors, and shutdown.
- `tests/test_display_emotions.py`: unit tests for reaction selection.

## Reaction mapping

- Greetings / thanks: happy
- College / department questions: curious
- Technical explanations: thinking
- Unclear or unsupported answers: confused
- Processing: thinking
- Listening: attentive
- Errors: concerned
- Goodbye: waving

These are interface reactions based on question words and answer state. They do not claim to detect a person's real emotions.

## Install

Copy the contents of this project's `RoboBuddyHead` folder into your existing project folder and keep the existing `.venv` folder. The display uses Python's built-in Tkinter; no new pip package is normally needed on Windows.

## Test

```powershell
python -m tests.test_display_emotions
python -m tests.test_retrieval_fix
python -m tests.test_speech_to_text
```

## Run

```powershell
python voice\voice_assistant.py
```

A separate display window should open. It will show the question and answer while RoboBuddy continues to speak through the existing voice. If the display cannot initialize, the voice assistant is designed to continue in voice-only mode.
