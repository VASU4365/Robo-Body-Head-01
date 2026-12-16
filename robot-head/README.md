# RoboBuddy Unified AI

This version combines the existing **college knowledge** and the new **book/technical knowledge** into one non-LLM AI.

## Data
- `data/college/` -> your existing college JSON files
- `data/books/` -> book Q&A/concepts/relationships
- `data/training/` -> intents and question variations
- `data/knowledge/` -> optional normalized knowledge

## Pipeline
Microphone/STT
-> RoboBuddyAI.ask()
-> normalization
-> synonyms/concepts
-> question type
-> entities
-> ML intent
-> hybrid question matching
-> unified knowledge retrieval
-> confidence/evidence gate
-> answer

## Install
```powershell
pip install -r requirements.txt
```

## Train
```powershell
python train_model.py
```

## Test
```powershell
python test_ai.py
```

## Important
Do not put unverified claims into the dataset. If no sufficiently supported evidence is found, RoboBuddy returns an unknown response instead of inventing an answer.

## October 2026 next-phase update

See `NEXT_PHASE_IMPLEMENTATION_OCT_2026.md` for the question-understanding/retrieval improvements and Windows install/test instructions. The update preserves the existing speech-to-text recovery code and voice settings.


## Interactive display (October 2026)

The voice assistant now opens an optional Tkinter window showing the recognized question, answer, listening/thinking/speaking status, and a robot face whose expression responds to question type and answer state. See `DISPLAY_IMPLEMENTATION_OCT_2026.md`.

Run the display emotion tests with `python -m tests.test_display_emotions`.

## Cute mascot and talking-mouth animation (October 2026)

The display now draws a rounded, cute RoboBuddy face with context-selected expressions, blinking, rosy cheeks, and an animated mouth while TTS is speaking. It uses Tkinter Canvas and needs no extra image assets. See `CUTE_FACE_MOUTH_ANIMATION_OCT_2026.md`.

Test with:
```powershell
python -m tests.test_cute_face_animation
python -m tests.test_display_emotions
```

## ESP32-S3 dual-microphone voice bridge

See `DUAL_MIC_VOICE_BRIDGE_SETUP.md` and open `microphone/RoboBuddyVoiceBridge/RoboBuddyVoiceBridge.ino` for the next hardware milestone. The voice sketch records 5-second audio samples and sends them to the laptop `/api/voice` endpoint; it is intentionally separate from the TFT sketch until the GPIO4 pin conflict is resolved.

## Latest physical-speaker voice update

See `ROBOBUDDY_FINAL_VOICE_SETUP.md` for the current dual-INMP441/MAX98357A wiring, Windows server launcher, natural female neural voice settings, and TTS endpoint test. Run `python tools/test_tts_endpoint.py` after starting the API server.
