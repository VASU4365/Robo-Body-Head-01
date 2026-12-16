# RoboBuddy Next Phase — Question Understanding and Reliable Retrieval

Date: 10 October 2026

## Goal

This phase builds on the working speech-to-text recovery implementation. It improves the text question that reaches the answer engine; it does not replace the microphone, Google STT, existing `en-IN-NeerjaNeural` voice, knowledge datasets, or the non-LLM architecture.

## Implemented

- Context-sensitive interpretation of `AI&DS`, `AI and DS`, and the common speech transcript `aids` when the user is asking a department/HOD question.
- Direct department routing for AI&DS, CSE, IT, ECE, EEE, Mechanical, and Science & Humanities.
- Department-specific follow-up handling, such as asking `Who is the HOD of CSE?` and then `What is his email?`.
- Direct email requests for the principal and director, plus a clarification when a pronoun email question has no prior person context.
- Exact multi-word technical-topic matching from the existing knowledge records.
- Guard against a misleading fuzzy match, such as answering `machine learning` with an unrelated `machine translation` definition. If the dataset has no sufficiently specific entry, RoboBuddy now says so instead of pretending it found an answer.
- Cleaner console diagnostics: prints decision, intent, confidence, and source rather than dumping the full result dictionary every time.
- Regression tests for the new behaviors.

## Files updated

- `ai/knowledge_retriever.py`
- `ai/robobuddy_ai.py`
- `voice/voice_assistant.py`
- `tests/test_next_phase.py`

The existing speech-to-text implementation and four-part welcome flow are preserved.

## Apply on Windows

1. Back up your current project folder.
2. Extract this ZIP and copy the contents of the included `RoboBuddyHead` folder into the existing project folder. Allow source files to be replaced.
3. Keep your existing `.venv`; it is intentionally not included in the ZIP.
4. Open PowerShell in your actual project path. The recent terminal showed `D:\RoboBuddyHead1`, so use:

```powershell
cd D:\RoboBuddyHead1
.\.venv\Scripts\Activate.ps1
python -m tests.test_next_phase
python -m tests.test_retrieval_fix
python -m tests.test_speech_to_text
```

5. Start the assistant:

```powershell
python voice\voice_assistant.py
```

## Manual acceptance tests

1. `Who is HOD of aids?` → should answer with Mr. M. MuraliKrishnan (AI&DS).
2. `Who is head of IT?` → should answer with Mr. E. Kamalanathan.
3. `Who is the HOD of CSE?` then `What is his email?` → should answer with `hodcse@ptleecncet.com`.
4. `What is the principal email?` → should answer with `principal@ptleecncet.com`.
5. `What is his email?` with no previous person question → should ask who you mean rather than selecting a random email.
6. `What is deep learning?` → should return the matching dataset definition.
7. `Explain machine learning` → with the current dataset, it should not return an unrelated machine-translation answer. Add a verified machine-learning knowledge entry if you want RoboBuddy to answer that concept.

## Architecture and limitation

RoboBuddy remains a retrieval/rule-based system, not an LLM. It can only answer concepts represented in its knowledge files and rules. This phase prioritizes reliable, relevant answers over confidently returning a nearby but incorrect answer. Google STT still requires internet access.
