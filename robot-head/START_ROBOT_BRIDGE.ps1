$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) { py -3.12 -m venv .venv }
. .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-integration.txt
$env:COLLEGE_AI_BASE_URL = "http://127.0.0.1:8001"
$env:ROBOBUDDY_TTS_ENGLISH_VOICE = "en-IN-NeerjaNeural"
$env:ROBOBUDDY_TTS_TAMIL_VOICE = "ta-IN-PallaviNeural"
$env:ROBOBUDDY_TTS_TAMIL_RATE = "-10%"
$env:ROBOBUDDY_TTS_ENGLISH_RATE = "-3%"
$env:ROBOBUDDY_WHISPER_MODEL = "base"
$env:ROBOBUDDY_WHISPER_BEAM_SIZE = "3"
Write-Host "College AI URL: $env:COLLEGE_AI_BASE_URL"
Write-Host "English female neural voice: $env:ROBOBUDDY_TTS_ENGLISH_VOICE"
Write-Host "Tamil female neural voice: $env:ROBOBUDDY_TTS_TAMIL_VOICE"
Write-Host "Whisper model: $env:ROBOBUDDY_WHISPER_MODEL (beam=$env:ROBOBUDDY_WHISPER_BEAM_SIZE)"
Write-Host "Tamil speech rate: $env:ROBOBUDDY_TTS_TAMIL_RATE | English speech rate: $env:ROBOBUDDY_TTS_ENGLISH_RATE"
python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
