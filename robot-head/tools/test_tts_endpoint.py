"""Smoke-test RoboBuddy's physical-speaker TTS endpoint.

Start the FastAPI server first, then run:
  python tools/test_tts_endpoint.py
  python tools/test_tts_endpoint.py --base-url http://192.168.1.100:8000
This downloads a short raw 16 kHz mono signed-16-bit PCM sample and validates
its HTTP headers and byte alignment. It does not test the physical amplifier.
"""
import argparse
import os
import sys
import urllib.error
import urllib.request
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--base-url", default=os.getenv("ROBOBUDDY_SERVER_URL", "http://127.0.0.1:8000"))
parser.add_argument("--text", default="Hello. I am RoboBuddy. How may I help you today?")
parser.add_argument("--output", default="robobuddy_tts_test.pcm")
args = parser.parse_args()

payload = json.dumps({"text": args.text}).encode("utf-8")
headers = {"Content-Type": "application/json"}
token = os.getenv("ROBOBUDDY_DEVICE_TOKEN", "")
if token:
    headers["X-RoboBuddy-Token"] = token

request = urllib.request.Request(
    args.base_url.rstrip("/") + "/api/tts-audio",
    data=payload,
    headers=headers,
    method="POST",
)
print(f"[TEST] Requesting physical-speaker TTS from {args.base_url.rstrip('/')}/api/tts-audio")
try:
    with urllib.request.urlopen(request, timeout=180) as response:
        audio = response.read()
        print("[TEST] HTTP status:", response.status)
        print("[TEST] Content-Type:", response.headers.get("Content-Type"))
        print("[TEST] Voice:", response.headers.get("X-Audio-Voice", "not supplied"))
        print("[TEST] Sample rate:", response.headers.get("X-Audio-Sample-Rate", "not supplied"))
        print("[TEST] Format:", response.headers.get("X-Audio-Format", "not supplied"))
except urllib.error.HTTPError as exc:
    detail = exc.read().decode("utf-8", errors="replace")
    print(f"[FAIL] HTTP {exc.code}: {detail}")
    sys.exit(1)
except Exception as exc:
    print(f"[FAIL] Could not reach TTS endpoint: {type(exc).__name__}: {exc}")
    print("Check that Uvicorn is running and the URL/port is correct.")
    sys.exit(1)

if not audio:
    print("[FAIL] Empty audio response.")
    sys.exit(1)
if len(audio) % 2:
    print(f"[FAIL] PCM length must be even, got {len(audio)} bytes.")
    sys.exit(1)
if response.headers.get("X-Audio-Sample-Rate") != "16000":
    print("[FAIL] Expected 16000 Hz PCM. Check the server endpoint.")
    sys.exit(1)
if response.headers.get("X-Audio-Format") != "s16le-mono":
    print("[FAIL] Expected s16le-mono PCM. Check the server endpoint.")
    sys.exit(1)

output = Path(args.output).resolve()
output.write_bytes(audio)
print(f"[PASS] Valid PCM response: {len(audio)} bytes")
print(f"[PASS] Saved test audio to: {output}")
print("[INFO] This validates server-side audio generation/format only; test actual speaker separately.")
