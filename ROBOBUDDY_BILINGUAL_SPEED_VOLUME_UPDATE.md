# RoboBuddy bilingual voice + speed + speaker update

This update is based on the uploaded project ZIP. The College AI Assistant, Gemma model
(`gemma3:4b`), FAISS retrieval, college text files, and existing HTTP routes are retained.

## What changed

1. **Tamil / English detection**
   - Live Whisper language hint remains `auto` by default.
   - The Whisper prompt now includes Tamil and English college vocabulary.
   - The answer language is still controlled by the existing College AI prompt:
     answer in the same language as the question.
   - TTS voice selection remains script-based: Tamil script -> `ta-IN-PallaviNeural`;
     English -> `en-IN-NeerjaNeural`.
   - Roman Tanglish can be ambiguous for speech-to-text; use normal Tamil or English
     when possible. Set firmware `LANGUAGE_HINT` to `ta` or `en` only for single-language tests.

2. **Shorter microphone wait**
   - ESP32 no longer always records for 8.5 seconds.
   - It stops after about 850 ms of silence after speech has been detected.
   - Maximum capture is 7 seconds; minimum capture is about 1.1 seconds.
   - Adjust `MIC_RMS_THRESHOLD` if it cuts off speech or never detects speech.

3. **Faster transcription**
   - Bridge Whisper default changed from `small` to `base`, CPU INT8.
   - Beam size and best-of changed to 1 for lower CPU latency.
   - Auto language detection is preserved.
   - To override: `$env:ROBOBUDDY_WHISPER_MODEL = "small"` (more accuracy, slower)
     or `"base"` (faster on this CPU).

4. **Faster repeated Gemma requests**
   - Ollama keep-alive set to 10 minutes to reduce model reloads between questions.
   - Response ceiling set to 192 tokens and context to 2048 for concise spoken answers.
   - Temperature set to 0.2.
   - Existing model name remains `gemma3:4b`; no model or dataset replacement.

5. **Louder audio**
   - TTS PCM gain increased moderately to 1.45 with a limiter.
   - ESP32 mic input has a 1.35x software gain.
   - ESP32 speaker output has a 1.25x software gain with 16-bit saturation protection.
   - These are modest software gains, not a substitute for correct MAX98357A power,
     gain configuration, speaker impedance, or wiring. If distortion occurs, lower gains.

## Install safely

1. Extract this ZIP to a NEW folder. Keep the existing working project as backup.
2. Open PowerShell in `RoboBuddy_CollegeAI_Integrated\robot-head`.
3. Run:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements-integration.txt
   ```
4. Start the College AI server in a separate terminal from
   `college-ai-assistant` using `.\START_COLLEGE_AI.ps1`.
5. Start the bridge using `.\START_ROBOT_BRIDGE.ps1`.
6. Upload the updated
   `microphone\RoboBuddyVoiceBridge_PhysicalSpeaker\RoboBuddyVoiceBridge_LiveStreaming.ino`
   to ESP32-S3. Set Wi-Fi credentials and laptop IP in the sketch.
7. Keep the TFT disconnected while testing audio. Test the speaker with serial command `t`,
   then use `1`, `2`, or `m` to test microphone channels.

## Important performance facts

- Auto end-of-speech reduces the fixed recording wait, but it cannot remove Whisper,
  Gemma inference, or neural TTS generation time.
- The first Whisper model load and first Ollama model load can still take longer.
- TTS cache only helps repeated identical answers during the same bridge server session.
- Increasing an HTTP/WebSocket timeout does not make AI faster; it only allows a slow
  request more time before failing.
- Do not expect every Tamil/Tanglish accent or noisy recording to be transcribed perfectly.
  Test in a quiet room, speak close to the INMP441, and check the `[TRANSCRIPT]` line.

## Audio safety

- MAX98357A supply must be within the exact module's rated input voltage.
- Speaker connects only to SPK+ and SPK-. Never connect SPK- to GND.
- Increase amplifier hardware gain only gradually; stop if sound clips, crackles, or
  the amplifier/speaker becomes hot.
