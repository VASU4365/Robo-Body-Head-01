$ErrorActionPreference = 'Stop'
$base = 'http://127.0.0.1:8000'
Write-Host 'Checking RoboBuddy server on port 8000...'
try {
    $health = Invoke-RestMethod "$base/api/health" -TimeoutSec 8
    $health | ConvertTo-Json -Depth 8
    if (-not $health.ok) { throw 'Health endpoint did not return ok=true.' }
    if (-not $health.required_routes_present) {
        Write-Warning 'One or more expected routes are missing. Check module_file above and restart using START_ROBOBUDDY_SERVER.bat.'
    }
    $status = Invoke-RestMethod "$base/api/pair/status?device_id=robobuddy-esp32s3" -TimeoutSec 8
    Write-Host "Pair-status endpoint: OK; status=$($status.status)"
    Write-Host 'Server connectivity and pairing-status route passed.'
} catch {
    Write-Host 'CHECK FAILED:' $_.Exception.Message -ForegroundColor Red
    Write-Host 'Make sure START_ROBOBUDDY_SERVER.bat is running in a separate window and keep it open.'
    Write-Host 'If another process occupies port 8000, inspect it with: Get-NetTCPConnection -LocalPort 8000 -State Listen'
    exit 1
}
