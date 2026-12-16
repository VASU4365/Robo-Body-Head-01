$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not $env:ROBOBUDDY_TTS_ENGLISH_VOICE) {
    $env:ROBOBUDDY_TTS_ENGLISH_VOICE = "en-IN-NeerjaNeural"
}
if (-not $env:ROBOBUDDY_TTS_TAMIL_VOICE) {
    $env:ROBOBUDDY_TTS_TAMIL_VOICE = "ta-IN-PallaviNeural"
}
if (-not $env:ROBOBUDDY_TTS_RATE) {
    $env:ROBOBUDDY_TTS_RATE = "-5%"
}

Write-Host ""
Write-Host "RoboBuddy AI + ESP32 bridge"
Write-Host "Project root: $PSScriptRoot"
Write-Host "English physical speaker voice: $env:ROBOBUDDY_TTS_ENGLISH_VOICE"
Write-Host "Tamil physical speaker voice: $env:ROBOBUDDY_TTS_TAMIL_VOICE"
Write-Host "Speech rate: $env:ROBOBUDDY_TTS_RATE"
Write-Host "Listening on http://0.0.0.0:8000"
Write-Host "Press Ctrl+C to stop."
Write-Host ""

python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
