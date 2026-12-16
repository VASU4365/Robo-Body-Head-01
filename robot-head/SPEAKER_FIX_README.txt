ROBOBUDDY PHYSICAL SPEAKER FIX — READ FIRST

1. Extract this ZIP to a NEW folder so you can compare with your current project.
2. In Arduino IDE, open:
   RoboBuddyHead1/microphone/RoboBuddyVoiceBridge_PhysicalSpeaker/RoboBuddyVoiceBridge_PhysicalSpeaker.ino
   Do not open the old non-speaker sketch for this test.
3. Edit WIFI_SSID, WIFI_PASSWORD, and SERVER_BASE_URL inside that .ino file.
4. Start the corrected FastAPI server from the project root:
   python -m pip install -r requirements.txt
   python -m pip install pyttsx3
   python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
5. Upload to ESP32-S3; open Serial Monitor at 115200.
6. Type t first. This tests speaker wiring without Wi-Fi or AI.
7. Only when t produces sound, type 1, 2, or m to ask a question and hear the answer.
8. If t is silent, check amplifier VIN/GND, common ground, SD/EN, GPIO15/16/17, and speaker terminals. SPK- must NOT be connected to GND.
9. If t works but answer playback does not, check server log for [TTS AUDIO] or [TTS AUDIO ERROR] and Serial Monitor for [TTS] Audio HTTP status.
10. The included firmware has placeholder Wi-Fi credentials for security. Do not paste your actual Wi-Fi password into chat/logs.
