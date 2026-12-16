# RoboBuddy implementation update (9 October 2026)

This update changes the existing rule-based / retrieval-based RoboBuddy. It does **not** add an LLM.

## Changes implemented

1. Replaced the generic startup greeting with four spoken welcome messages:
   - Chairman Thiru Justice P. Kalaiyarasan, including the education listed in the dataset.
   - Director Prof. Dr. M. Arularasu, including qualifications.
   - Principal Dr. P. Palanisamy, including qualifications.
   - RoboBuddy's own welcome as an AI guide for campus information and technical learning.
2. Removed the old "college assistant" wording from RoboBuddy's greeting.
3. Added explicit small-talk handling so "How are you?" does not retrieve an unrelated technical answer such as GRU.
4. Added clarification for the vague request "I need college".
5. Added a concise college overview for "I need college information".
6. Added a readable examination-system answer instead of speaking a raw JSON object.
7. Added leadership answers for chairman, director and principal, including qualifications/education when asked.
8. Added contextual handling for "What is his email?" after asking about the principal or director.
9. Improved formatting of selected structured facts such as opening/closing times and email addresses.
10. Added regression tests for these cases and unsupported questions.

## Install into the existing Windows project

1. Make a backup of your current `D:\RoboBuddyHead` folder first.
2. Extract this ZIP into your existing `D:\RoboBuddyHead` folder and allow source files to be overwritten. The ZIP intentionally excludes `.venv`, so your existing virtual environment is not replaced.
3. Open PowerShell and run:

```powershell
cd D:\RoboBuddyHead
.\.venv\Scripts\Activate.ps1
python -m tests.test_retrieval_fix
```

4. If the regression tests pass, start the voice system as you normally do:

```powershell
python voice\voice_assistant.py
```

The existing `en-IN-NeerjaNeural` voice setup is retained.

## Important limitation

RoboBuddy uses matching rules and retrieved dataset facts; it does not have the open-ended reasoning ability of a large language model. It can answer only when the relevant information exists in its dataset or a safe rule handles the question. When it cannot find reliable evidence, it should ask for clarification or say it does not know rather than invent an answer.

The chairman's education in the dataset is attributed to an institutional biography and should be rechecked periodically. Examination requirements can depend on the student's regulation and batch; confirm exact marks, dates and eligibility against the latest applicable Anna University notification.

## Validation performed

- Python syntax compilation across the included Python files.
- `python -m tests.test_retrieval_fix` passed with the existing regression cases plus new tests for small talk, broad college requests, examinations, leadership and contextual email follow-up.
- These checks were run against the included project copy. Please run the same test command on your Windows machine after extraction.


## Speech-to-text completeness fix (9 October 2026)

- Removed the default 10-second phrase cutoff by setting `phrase_time_limit=None`; listening now ends after a natural pause rather than a fixed duration.
- Increased `pause_threshold` from 0.8 to 1.2 seconds so a brief pause while speaking does not end the question too quickly.
- Kept the `en-IN` Google speech recognizer and the existing `en-IN-NeerjaNeural` voice unchanged.
- Added clearer STT logs showing the complete recognized question.
- Speech recognition still depends on microphone quality, internet access, and Google STT accuracy. Acronyms such as AI&DS may occasionally be transcribed differently; verify the printed `[STT] Complete recognized question` before changing AI retrieval logic.

## Speech-to-text robustness implementation (10 October 2026)

The follow-up update improves handling beyond simply removing the phrase duration cap:

- Listening has no fixed phrase-time limit (`phrase_time_limit=None`). The `listen_timeout` only controls how long RoboBuddy waits for speech to begin.
- A 1.4-second pause threshold gives the speaker more time to pause naturally between words.
- Google STT alternative transcripts are scored, with incomplete endings penalized.
- If the selected transcript looks cut off (for example, `Who is HOD of a`), RoboBuddy does not send that fragment to the answer engine. It asks the user to repeat the full question.
- In a college/HOD/department context only, common speech variants of the AI&DS acronym (such as `aids`) are normalized to `AI&DS`. The word `AIDS` is not globally changed in unrelated questions.
- The voice remains `en-IN-NeerjaNeural`, and the speech-recognition locale remains `en-IN`.

Run offline unit checks:

```powershell
python -m tests.test_speech_to_text
```

These changes improve robustness but cannot guarantee perfect recognition. Microphone quality, room noise, internet connection, and the Google recognition service still affect results. If a complete transcript is displayed but the answer is wrong, troubleshoot the retrieval/knowledge layer separately.
