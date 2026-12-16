"""LAN bridge from ESP32 head to the existing RoboBuddy Python AI.
Run from project root: python -m uvicorn esp32_bridge.server.app:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations
import hashlib
import asyncio
import os, sys, time, threading, re
from collections import OrderedDict
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Request, Response, WebSocket, WebSocketDisconnect
from pathlib import Path
from tempfile import NamedTemporaryFile
import wave
from pydantic import BaseModel, Field
import requests

app = FastAPI(title="RoboBuddy College AI Bridge", version="2.0.0")
API_TOKEN = os.getenv("ROBOBUDDY_DEVICE_TOKEN", "")
COLLEGE_AI_BASE_URL = os.getenv("COLLEGE_AI_BASE_URL", "http://127.0.0.1:8001").rstrip("/")
MAX_AUDIO_BYTES = 1_280_000  # 20 seconds of 16 kHz stereo 16-bit PCM
_whisper_model = None

# Optional laptop-speaker voice output. Set ROBOBUDDY_TTS_ENABLED=0 to disable.
TTS_ENABLED = os.getenv("ROBOBUDDY_TTS_ENABLED", "0").strip().lower() not in {"0", "false", "no", "off"}
_tts_instance = None
_tts_init_lock = threading.Lock()
_tts_play_lock = threading.Lock()


def _speak_answer_in_background(text: str) -> None:
    """Speak the answer through the laptop speakers without delaying the ESP32 HTTP response."""
    global _tts_instance
    if not TTS_ENABLED or not text.strip():
        return

    def worker():
        global _tts_instance
        # Keep playback serial so overlapping requests do not interrupt one another.
        with _tts_play_lock:
            try:
                if _tts_instance is None:
                    with _tts_init_lock:
                        if _tts_instance is None:
                            from voice.text_to_speech import TextToSpeech
                            _tts_instance = TextToSpeech()
                print("[TTS] Speaking RoboBuddy answer through laptop speakers...")
                ok = _tts_instance.speak(text)
                if not ok:
                    print("[TTS] Speech playback failed; returning text response anyway.")
            except Exception as exc:
                print(f"[TTS ERROR] {type(exc).__name__}: {exc}")
                print("[TTS] Text response is still available in the API response.")

    threading.Thread(target=worker, name="RoboBuddy-TTS", daemon=True).start()

def ask_college_assistant(question: str) -> dict:
    """Forward the recognized question to the user's existing College AI Assistant.

    The college app owns retrieval, its embedding model, college data and Gemma call.
    This hardware bridge does not load or train a second AI model or dataset.
    """
    try:
        response = requests.post(
            f"{COLLEGE_AI_BASE_URL}/api/chat",
            json={"question": question.strip()},
            timeout=(5, 150),
        )
        response.raise_for_status()
        payload = response.json()
        answer = str(payload.get("answer") or "").strip()
        if not answer:
            raise RuntimeError("College AI Assistant returned an empty answer")
        return {"answer": answer, "intent": "COLLEGE_AI_ASSISTANT", "decision": "ANSWERED",
                "confidence": 1.0, "source": "college-ai-assistant", "domain": "college"}
    except requests.RequestException as exc:
        print(f"[COLLEGE AI LINK] Request failed: {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=503,
            detail=("The College AI Assistant is not reachable. Start it on port 8001 "
                    "and check COLLEGE_AI_BASE_URL.")
        ) from exc
    except (ValueError, RuntimeError) as exc:
        print(f"[COLLEGE AI LINK] Invalid response: {exc}")
        raise HTTPException(status_code=502, detail="The College AI Assistant returned an invalid response.") from exc


class _VoiceCancelled(Exception):
    """Raised inside a live voice session when the user presses Cancel on the dashboard."""


def _ask_college_assistant_cancellable(question: str, cancel_event: threading.Event) -> dict:
    """Run ask_college_assistant but return control immediately if the user cancels.

    The HTTP call to the College AI cannot be interrupted mid-flight, so it runs in a
    helper thread; if Cancel is pressed we stop waiting and discard its answer.
    """
    box: dict = {}

    def run():
        try:
            box["result"] = ask_college_assistant(question)
        except BaseException as exc:  # re-raised in the caller below
            box["error"] = exc

    worker = threading.Thread(target=run, name="RoboBuddy-CollegeAI-Call", daemon=True)
    worker.start()
    while worker.is_alive():
        worker.join(0.2)
        if cancel_event.is_set():
            raise _VoiceCancelled()
    if cancel_event.is_set():
        raise _VoiceCancelled()
    if "error" in box:
        raise box["error"]
    return box["result"]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1200)
    device_id: str = Field(default="robobuddy-head", max_length=80)

class AskResponse(BaseModel):
    answer: str
    intent: str = "UNKNOWN"
    decision: str = "UNKNOWN"
    confidence: float = 0.0
    source: Optional[str] = None
    domain: Optional[str] = None
    elapsed_ms: int = 0

@app.get("/api/health")
def health():
    """Liveness and route diagnostics; safe to call from the laptop or ESP32 LAN."""
    route_paths = sorted({getattr(route, "path", "") for route in app.routes})
    return {
        "ok": True,
        "service": "RoboBuddy ESP32 bridge",
        "version": app.version,
        "ai": "proxied to College AI Assistant",
        "college_ai_base_url": COLLEGE_AI_BASE_URL,
        "module_file": str(Path(__file__).resolve()),
        "routes": route_paths,
        "required_routes_present": all(path in route_paths for path in (
            "/api/voice", "/api/tts-audio", "/api/pair/request",
            "/api/pair/status", "/api/device/heartbeat",
        )),
    }

@app.get("/api/debug/routes")
def debug_routes():
    """List registered paths to diagnose stale/wrong server processes."""
    return {"module_file": str(Path(__file__).resolve()),
            "routes": sorted({getattr(route, "path", "") for route in app.routes})}

@app.post("/api/ask", response_model=AskResponse)
def ask(req: AskRequest, x_robobuddy_token: Optional[str] = Header(default=None)):
    if API_TOKEN and x_robobuddy_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid device token")
    started = time.perf_counter()
    result = ask_college_assistant(req.question)
    return AskResponse(
        answer=result["answer"],
        intent=result["intent"],
        decision=result["decision"],
        confidence=result["confidence"],
        source=result["source"],
        domain=result["domain"],
        elapsed_ms=round((time.perf_counter() - started) * 1000),
    )


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1200)


_tts_audio_lock = threading.Lock()
# Small in-memory PCM cache: repeated prompts play immediately without regenerating TTS.
_TTS_PCM_CACHE = OrderedDict()
_TTS_PCM_CACHE_LOCK = threading.Lock()
_TTS_PCM_CACHE_MAX_ITEMS = 24

def _tts_cache_key(text: str, voice: str, rate: str) -> str:
    return hashlib.sha256(f"{voice}\0{rate}\0{text}".encode("utf-8")).hexdigest()

def _tts_cache_get(key: str):
    with _TTS_PCM_CACHE_LOCK:
        value = _TTS_PCM_CACHE.get(key)
        if value is not None:
            _TTS_PCM_CACHE.move_to_end(key)
        return value

def _tts_cache_put(key: str, value: bytes):
    with _TTS_PCM_CACHE_LOCK:
        _TTS_PCM_CACHE[key] = value
        _TTS_PCM_CACHE.move_to_end(key)
        while len(_TTS_PCM_CACHE) > _TTS_PCM_CACHE_MAX_ITEMS:
            _TTS_PCM_CACHE.popitem(last=False)


@app.post("/api/tts-audio")
def tts_audio(
    req: TTSRequest,
    x_robobuddy_token: Optional[str] = Header(default=None),
):
    """Return normalized 16 kHz mono s16le PCM for the ESP32 MAX98357A.

    Primary voices: Neerja (Indian English) and Pallavi (Indian Tamil), selected from answer script.
    Fallback: Windows SAPI/pyttsx3 if internet-based neural TTS is unavailable.
    imageio-ffmpeg decodes the generated audio and normalizes its loudness.
    """
    if API_TOKEN and x_robobuddy_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid device token")

    text = req.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")

    # Keep the displayed AI answer unchanged; normalize only the spoken copy.
    from voice.language_voice import select_voice, prepare_tts_text
    text = prepare_tts_text(text)
    detected_language, voice = select_voice(text)
    if detected_language == "ta":
        rate = os.getenv("ROBOBUDDY_TTS_TAMIL_RATE", "-10%")
    else:
        rate = os.getenv("ROBOBUDDY_TTS_ENGLISH_RATE", "-3%")
    cache_key = _tts_cache_key(text, voice, rate)
    cached_pcm = _tts_cache_get(cache_key)
    if cached_pcm is not None:
        print(f"[TTS AUDIO] CACHE HIT; PCM bytes={len(cached_pcm)}")
        return Response(
            content=cached_pcm,
            media_type="application/octet-stream",
            headers={
                "X-Audio-Sample-Rate": "16000",
                "X-Audio-Format": "s16le-mono",
                "X-Audio-Voice": voice,
                "X-Audio-Language": detected_language,
                "X-TTS-Cache": "HIT",
                "Content-Length": str(len(cached_pcm)),
            },
        )

    started_at = time.perf_counter()
    source_path = None
    output_path = None
    try:
        import subprocess
        import imageio_ffmpeg

        with _tts_audio_lock:
            # Re-check after acquiring lock: another request may have generated the same text.
            cached_pcm = _tts_cache_get(cache_key)
            if cached_pcm is not None:
                print(f"[TTS AUDIO] CACHE HIT after wait; PCM bytes={len(cached_pcm)}")
                return Response(content=cached_pcm, media_type="application/octet-stream", headers={
                    "X-Audio-Sample-Rate": "16000", "X-Audio-Format": "s16le-mono",
                    "X-Audio-Voice": voice, "X-Audio-Language": detected_language,
                    "X-TTS-Cache": "HIT", "Content-Length": str(len(cached_pcm))})
            with NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                source_path = Path(tmp.name)
            with NamedTemporaryFile(suffix=".pcm", delete=False) as tmp:
                output_path = Path(tmp.name)

            generated_by = "Microsoft Edge Neural TTS"
            try:
                import asyncio
                import edge_tts

                async def make_neural_audio():
                    communicate = edge_tts.Communicate(
                        text=text,
                        voice=voice,
                        rate=rate,
                        volume="+0%",
                    )
                    # Edge TTS needs internet access. Bound the wait so the ESP32
                    # is not left waiting until its HTTP timeout expires.
                    await asyncio.wait_for(communicate.save(str(source_path)), timeout=25)

                print(f"[TTS AUDIO] Starting neural TTS for {len(text)} characters...")
                # This endpoint is synchronous, so a private event loop is safe here.
                asyncio.run(make_neural_audio())
                if not source_path.exists() or source_path.stat().st_size < 1000:
                    raise RuntimeError("Neural TTS returned an empty/short audio file")
                print(f"[TTS AUDIO] Neural voice={voice}, rate={rate}; MP3 bytes={source_path.stat().st_size}")
            except Exception as neural_exc:
                # Preserve operation offline when Edge TTS cannot be reached.
                print(f"[TTS AUDIO] Neural TTS unavailable ({type(neural_exc).__name__}: {neural_exc}); using Windows SAPI fallback.")
                # Windows SAPI often lacks a Tamil neural-quality voice. Do not
                # silently speak Tamil text with an English voice: report a clear
                # error and let the caller retry when internet is available.
                if detected_language == "ta":
                    raise RuntimeError(
                        "Tamil Neural TTS is unavailable. Check internet access and "
                        "the ta-IN-PallaviNeural voice service, then retry."
                    ) from neural_exc
                generated_by = "Windows SAPI fallback"
                try:
                    source_path.unlink(missing_ok=True)
                except OSError:
                    pass
                source_path = source_path.with_suffix(".wav")
                import pyttsx3
                engine = pyttsx3.init("sapi5")
                engine.setProperty("rate", 170)
                engine.setProperty("volume", 1.0)
                engine.save_to_file(text, str(source_path))
                engine.runAndWait()
                engine.stop()
                if not source_path.exists() or source_path.stat().st_size < 1000:
                    raise RuntimeError("Windows SAPI returned an empty/short audio file")

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            # Loudness normalization plus a modest gain and limiter helps low-level
            # speech without allowing digital samples to clip.
            cmd = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source_path),
                "-vn", "-ac", "1", "-ar", "16000",
                "-af", "volume=1.45,alimiter=limit=0.92",
                "-f", "s16le", str(output_path),
            ]
            print("[TTS AUDIO] Converting speech to 16 kHz mono PCM...")
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
            if proc.returncode != 0:
                raise RuntimeError(f"FFmpeg conversion failed: {proc.stderr[-1000:]}")
            pcm = output_path.read_bytes()
            if not pcm:
                raise RuntimeError("Audio conversion returned empty PCM")
            _tts_cache_put(cache_key, pcm)

        elapsed = time.perf_counter() - started_at
        print(f"[TTS AUDIO] Generated by {generated_by}; PCM bytes={len(pcm)}, rate=16000 Hz, mono, s16le; generation={elapsed:.2f}s; cached.")
        return Response(
            content=pcm,
            media_type="application/octet-stream",
            headers={
                "X-Audio-Sample-Rate": "16000",
                "X-Audio-Format": "s16le-mono",
                "X-Audio-Voice": voice if generated_by.startswith("Microsoft") else "Windows-SAPI-fallback",
                "X-Audio-Language": detected_language,
                "X-TTS-Cache": "MISS",
                "Content-Length": str(len(pcm)),
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        print(f"[TTS AUDIO ERROR] {type(exc).__name__}: {exc}")
        raise HTTPException(
            status_code=500,
            detail="Could not generate/normalize speech audio. Check edge-tts, imageio-ffmpeg, and Windows SAPI fallback.",
        ) from exc
    finally:
        for path in (source_path, output_path):
            if path is not None:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass


def _get_whisper_model():
    """Load Whisper only when the first voice request arrives."""
    global _whisper_model
    if _whisper_model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail="Voice recognition is unavailable. Install requirements.txt.",
            ) from exc

        model_name = os.getenv("ROBOBUDDY_WHISPER_MODEL", "small").strip() or "base"
        cpu_threads = max(2, min(6, os.cpu_count() or 4))
        print(f"[VOICE] Loading faster-whisper {model_name} on CPU INT8 "
              f"({cpu_threads} threads; first load may take time)...")
        _whisper_model = WhisperModel(
            model_name, device="cpu", compute_type="int8",
            cpu_threads=cpu_threads, num_workers=1,
        )
        print("[VOICE] Speech-recognition model is ready.")
    return _whisper_model


def _transcribe_options(language_hint: str = "auto", mixed_prompt: bool = False) -> dict:
    """Language-aware decoding settings for Tamil, English, or code-switched speech."""
    try:
        beam_size = int(os.getenv("ROBOBUDDY_WHISPER_BEAM_SIZE", "5"))
    except ValueError:
        beam_size = 3
    beam_size = max(1, min(5, beam_size))
    return {
        "beam_size": beam_size,
        "best_of": 2 if beam_size >= 3 else 1,
        "temperature": 0.0,
        "initial_prompt": (
            "கல்லூரி, பி.டி. லீ, சி.என்.சி.இ.டி., முதல்வர், இயக்குநர், "
            "துறை, மாணவர், சேர்க்கை, விடுதி, பேராசிரியர், "
            "கணினி அறிவியல், செயற்கை நுண்ணறிவு, தரவு அறிவியல்"
            if language_hint == "ta" else
            "P T Lee, CNCET, college, principal, director, department, "
            "AI and Data Science, computer science, mechanical engineering"
            if language_hint == "en" else
            (
                "The speaker naturally code-switches between Tamil and English in the same sentence. "
                "Transcribe every spoken word in its original language and script; do not translate, "
                "do not omit English words inside Tamil sentences, and do not transliterate English "
                "words into Tamil. Example style: நான் tomorrow collegeக்கு போகிறேன். "
                "I have a practical exam. Tamil words in Tamil script; English words in Latin script. "
                "P T Lee, CNCET, college, practical exam, department, principal, "
                "கல்லூரி, முதல்வர், மாணவர், சேர்க்கை."
                if mixed_prompt else
                "Tamil and English may both occur in this recording. Preserve each spoken word "
                "in its original language and writing system; do not translate or omit words. "
                "P T Lee, CNCET, college, principal, director, department, AI and Data Science, "
                "கல்லூரி, பி.டி. லீ, முதல்வர், இயக்குநர், துறை, மாணவர், சேர்க்கை."
            )
        ),
        # The dashboard now explicitly ends capture. Do not let VAD trim quiet
        # Tamil syllables or the beginning/end of a manually recorded question.
        "vad_filter": False,
        "condition_on_previous_text": False,
        "word_timestamps": False,
    }


@app.on_event("startup")
def _start_whisper_warmup() -> None:
    """Load Whisper in the background so the first hardware question avoids model-download/load delay."""
    if os.getenv("ROBOBUDDY_WHISPER_WARMUP", "1").strip().lower() in {"0", "false", "no"}:
        print("[VOICE] Background Whisper warm-up disabled.")
        return

    def warmup():
        try:
            _get_whisper_model()
            print("[VOICE] Whisper model warm-up complete.")
        except Exception as exc:
            print(f"[VOICE] Whisper warm-up skipped: {type(exc).__name__}: {exc}")

    threading.Thread(target=warmup, name="RoboBuddy-Whisper-Warmup", daemon=True).start()


@app.post("/api/voice")
async def voice(
    request: Request,
    x_robobuddy_token: Optional[str] = Header(default=None),
    x_robobuddy_language: Optional[str] = Header(default=None),
):
    """
    Receive raw 16 kHz, mono, signed 16-bit PCM from the ESP32.
    Transcribe it, pass the transcript into the existing RoboBuddy AI,
    and return both transcript and answer as JSON.
    """
    if API_TOKEN and x_robobuddy_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid device token")
    voice_started = time.perf_counter()
    with _dashboard_lock:
        _dashboard_state["activity"] = "Receiving audio / recognizing speech"
        _dashboard_state["device"]["connected"] = True
        _dashboard_state["device"]["ip"] = request.client.host if request.client else None
    _event("Voice request received")

    content_type = request.headers.get("content-type", "").lower()
    if "application/octet-stream" not in content_type and "audio/pcm" not in content_type:
        raise HTTPException(
            status_code=415,
            detail="Send raw PCM with Content-Type: application/octet-stream.",
        )

    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > MAX_AUDIO_BYTES:
                raise HTTPException(status_code=413, detail="Audio recording is too large.")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header.")

    # Stream the request with a hard cap, including clients without Content-Length.
    chunks = []
    total_bytes = 0
    async for chunk in request.stream():
        total_bytes += len(chunk)
        if total_bytes > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Audio recording is too large.")
        chunks.append(chunk)
    pcm = b"".join(chunks)
    if not pcm:
        raise HTTPException(status_code=400, detail="Audio recording is empty.")
    if len(pcm) % 2:
        raise HTTPException(
            status_code=400,
            detail="PCM length must be even for 16-bit samples.",
        )

    model = _get_whisper_model()
    temp_path = None
    try:
        # Wrap the ESP32's raw PCM bytes in a standard WAV container.
        with NamedTemporaryFile(suffix=".wav", delete=False) as temp:
            temp_path = Path(temp.name)

        with wave.open(str(temp_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            wav_file.writeframes(pcm)

        language_hint = (x_robobuddy_language or "auto").strip().lower()
        forced_language = language_hint if language_hint in {"ta", "en"} else None
        stt_started = time.perf_counter()
        segments, info = model.transcribe(
            str(temp_path),
            language=forced_language,
            **_transcribe_options(language_hint),
        )
        transcript = " ".join(
            segment.text.strip()
            for segment in segments
            if segment.text.strip()
        ).strip()

        stt_elapsed = round((time.perf_counter() - stt_started) * 1000)
        print(
            f"[VOICE] Transcript: {transcript!r} | "
            f"language={getattr(info, 'language', 'unknown')} "
            f"probability={getattr(info, 'language_probability', 0.0):.2f} "
            f"STT={stt_elapsed} ms"
        )
        with _dashboard_lock:
            _dashboard_state["activity"] = "AI is generating an answer"

        if not transcript:
            raise HTTPException(
                status_code=422,
                detail="No clear speech was detected. Please speak clearly and try again.",
            )

        try:
            result = ask_college_assistant(transcript)
            answer = result["answer"]
        except Exception as exc:
            print(f"[ESP32 VOICE] AI error: {type(exc).__name__}: {exc}")
            raise HTTPException(
                status_code=500,
                detail="RoboBuddy AI could not process the recognized question.",
            ) from exc

        # Voice output is played on the laptop. The ESP32 receives the JSON response
        # immediately; this avoids making the HTTP request wait for full speech playback.
        _speak_answer_in_background(answer)
        elapsed = round((time.perf_counter() - voice_started) * 1000)
        with _dashboard_lock:
            _dashboard_state["activity"] = "Answer ready; speaker playback requested"
            _dashboard_state["last"] = {"transcript": transcript, "answer": answer, "intent": str(result.get("intent", "UNKNOWN")), "confidence": float(result.get("confidence", 0.0) or 0.0), "source": result.get("source"), "elapsed_ms": elapsed}
        _event(f"Answered voice request in {elapsed} ms; intent={result.get('intent', 'UNKNOWN')}")

        return {
            "success": True,
            "transcript": transcript,
            "answer": answer,
            "intent": str(result.get("intent", "UNKNOWN")),
            "decision": str(result.get("decision", "UNKNOWN")),
            "confidence": float(result.get("confidence", 0.0) or 0.0),
            "source": result.get("source"),
            "domain": result.get("domain"),
            "language": getattr(info, "language", "unknown"),
            "elapsed_ms": elapsed,
        }
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)



def _matches_selected_script(transcript: str, selected_language: str) -> bool:
    """Reject clear script/language mismatches before they reach the College AI."""
    letters = [ch for ch in transcript if ch.isalpha()]
    if not letters or selected_language == "auto":
        return bool(letters)
    tamil_letters = sum(0x0B80 <= ord(ch) <= 0x0BFF for ch in letters)
    latin_letters = sum(("a" <= ch.lower() <= "z") for ch in letters)
    if selected_language == "ta":
        return tamil_letters / len(letters) >= 0.35
    if selected_language == "en":
        return latin_letters / len(letters) >= 0.60
    return True


# Live microphone -> AI -> speaker session.
# The ESP32 sends short PCM frames as it records. The server then sends answer
# PCM frames back over this same WebSocket connection (no second TTS HTTP call).
@app.websocket("/api/live")
async def live_voice(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    if API_TOKEN and token != API_TOKEN:
        await websocket.close(code=1008, reason="Invalid device token")
        return
    language_hint = websocket.query_params.get("language", "auto").strip().lower()
    if language_hint not in {"auto", "ta", "en"}:
        language_hint = "auto"

    await websocket.accept()
    # Cancel support: the dashboard Cancel button sets this event and closes the socket.
    session = {"ws": websocket, "cancel": threading.Event()}
    _live_sessions.append(session)
    pcm_chunks = []
    byte_count = 0
    temp_path = None
    try:
        while True:
            if session["cancel"].is_set():
                return
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                return
            data = message.get("bytes")
            if data is not None:
                byte_count += len(data)
                if byte_count > MAX_AUDIO_BYTES:
                    await websocket.send_json({"type": "error", "message": "Audio exceeds the 10-second limit."})
                    await websocket.close(code=1009)
                    return
                if len(data) % 2:
                    await websocket.send_json({"type": "error", "message": "PCM must contain complete 16-bit samples."})
                    return
                pcm_chunks.append(data)
            elif message.get("text") == "END":
                break
            elif message.get("text"):
                await websocket.send_json({"type": "error", "message": "Send binary PCM frames, then END."})
                return

        pcm = b"".join(pcm_chunks)
        # ESP32 sends interleaved CH0/CH1 signed 16-bit samples at 16 kHz.
        if len(pcm) < 16000:
            await websocket.send_json({"type": "error", "message": "Audio is too short. Please speak a complete question."})
            return
        if len(pcm) % 4:
            await websocket.send_json({"type": "error", "message": "Stereo PCM frame is incomplete."})
            return

        await websocket.send_json({"type": "processing"})
        started = time.perf_counter()
        with NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            temp_path = Path(tmp.name)
        # Preserve both microphone channels. Whisper will evaluate each channel
        # independently; this avoids destructive mixing/phase cancellation.
        with wave.open(str(temp_path), "wb") as wav:
            wav.setnchannels(2)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(pcm)

        def transcribe_and_query():
            model = _get_whisper_model()
            forced = language_hint if language_hint in {"ta", "en"} else None
            stt_started = time.perf_counter()
            channel_results = []
            with wave.open(str(temp_path), "rb") as stereo:
                frames = stereo.readframes(stereo.getnframes())
            import array
            interleaved = array.array("h")
            interleaved.frombytes(frames)
            if sys.byteorder != "little":
                interleaved.byteswap()
            ch0 = array.array("h", interleaved[0::2])
            ch1 = array.array("h", interleaved[1::2])

            for channel_index, samples in enumerate((ch0, ch1)):
                channel_path = None
                try:
                    with NamedTemporaryFile(suffix=".wav", delete=False) as channel_file:
                        channel_path = Path(channel_file.name)
                    with wave.open(str(channel_path), "wb") as mono:
                        mono.setnchannels(1)
                        mono.setsampwidth(2)
                        mono.setframerate(16000)
                        mono.writeframes(samples.tobytes())

                    # In Both/Auto mode, evaluate two independent multilingual
                    # decoding prompts for EACH mic channel. This is specifically
                    # for Tamil-English code-switching in one utterance. Tamil-only
                    # and English-only modes retain their original single pass.
                    prompt_variants = (False, True) if language_hint == "auto" else (False,)
                    for mixed_prompt in prompt_variants:
                        if session["cancel"].is_set():
                            raise _VoiceCancelled()
                        segments, info = model.transcribe(
                            str(channel_path), language=forced,
                            **_transcribe_options(language_hint, mixed_prompt=mixed_prompt)
                        )
                        segment_list = list(segments)
                        transcript = " ".join(seg.text.strip() for seg in segment_list if seg.text.strip()).strip()
                        avg_logprob = (sum(float(getattr(seg, "avg_logprob", -2.0)) for seg in segment_list) / len(segment_list)) if segment_list else -2.0
                        no_speech = max((float(getattr(seg, "no_speech_prob", 1.0)) for seg in segment_list), default=1.0)
                        language_probability = float(getattr(info, "language_probability", 0.0) or 0.0)
                        tokens = re.findall(r"[\w\u0B80-\u0BFF]+", transcript.lower())
                        unique_ratio = len(set(tokens)) / len(tokens) if tokens else 0.0
                        repeated_short = len(tokens) >= 4 and unique_ratio <= 0.35 and sum(len(t) <= 2 for t in tokens) >= len(tokens) * 0.6
                        tamil_chars = sum(0x0B80 <= ord(ch) <= 0x0BFF for ch in transcript)
                        english_chars = sum(("a" <= ch.lower() <= "z") for ch in transcript)
                        has_both_scripts = tamil_chars >= 3 and english_chars >= 3
                        # Acoustic confidence remains the main score. A small
                        # bonus prefers a genuinely bilingual-script hypothesis
                        # when both languages are present; it never forces a
                        # single-language utterance to contain both scripts.
                        score = (language_probability * 1.2) + (avg_logprob * 0.8) - (no_speech * 1.0)
                        if language_hint == "auto" and has_both_scripts:
                            score += 0.25
                        if not transcript or repeated_short:
                            score -= 5.0
                        channel_results.append({
                            "channel": channel_index, "transcript": transcript,
                            "language": getattr(info, "language", "unknown"),
                            "language_probability": language_probability,
                            "avg_logprob": avg_logprob, "no_speech": no_speech,
                            "score": score, "repeated_short": repeated_short,
                            "prompt": "mixed" if mixed_prompt else "standard",
                            "has_both_scripts": has_both_scripts,
                        })
                finally:
                    if channel_path:
                        channel_path.unlink(missing_ok=True)

            # A channel with a clean, coherent transcript wins. If both are weak,
            # reject instead of forwarding a guessed sentence to the college AI.
            best = max(channel_results, key=lambda item: item["score"])
            stt_ms = round((time.perf_counter() - stt_started) * 1000)
            for candidate in channel_results:
                print(f"[MIC STT] CH{candidate['channel']} transcript={candidate['transcript']!r} "
                      f"lang={candidate['language']} lang_p={candidate['language_probability']:.2f} "
                      f"avg_logprob={candidate['avg_logprob']:.2f} no_speech={candidate['no_speech']:.2f} "
                      f"score={candidate['score']:.2f} prompt={candidate.get('prompt', 'standard')} "
                      f"both_scripts={candidate.get('has_both_scripts', False)}")
            if session["cancel"].is_set():
                raise _VoiceCancelled()
            transcript = best["transcript"]
            if (not transcript or best["repeated_short"] or best["no_speech"] > 0.75
                    or best["avg_logprob"] < -1.25 or best["score"] < -0.55):
                raise ValueError("I could not confidently recognize your voice from either microphone. Please check the mic position and try again.")
            if not _matches_selected_script(transcript, language_hint):
                expected = {"ta": "Tamil", "en": "English"}.get(language_hint, "selected")
                print(f"[MIC REJECTED] Selected={expected}; detected={best['language']}; "
                      f"transcript={transcript!r}; wrong writing system.")
                raise ValueError(
                    f"The transcript does not look like {expected} text. "
                    f"Please keep {expected} selected, speak clearly, and try again. "
                    "Nothing was sent to the College AI."
                )

            print(f"[LIVE STT SELECTED] CH{best['channel']} {transcript!r} | "
                  f"selected_mode={language_hint} | detected={best['language']} | "
                  f"prompt={best.get('prompt', 'standard')} | "
                  f"both_scripts={best.get('has_both_scripts', False)} | "
                  f"score={best['score']:.2f} | STT={stt_ms} ms")
            if session["cancel"].is_set():
                raise _VoiceCancelled()
            with _dashboard_lock:
                _dashboard_state["last"] = {
                    "transcript": transcript, "answer": "", "intent": "TRANSCRIPT_VALIDATION",
                    "confidence": round(max(0.0, min(1.0, best["score"] + 0.6)), 2),
                    "source": f"INMP441-CH{best['channel']}", "elapsed_ms": stt_ms,
                }
                _dashboard_state["activity"] = "Verified transcript; sending question to College AI"

            ai_started = time.perf_counter()
            result = _ask_college_assistant_cancellable(transcript, session["cancel"])
            ai_ms = round((time.perf_counter() - ai_started) * 1000)
            return transcript, best["language"], result, stt_ms, ai_ms

        try:
            transcript, detected_language, result, stt_ms, ai_ms = await asyncio.to_thread(transcribe_and_query)
        except _VoiceCancelled:
            print("[LIVE] Question cancelled by user during recognition / AI answer.")
            return
        except ValueError as exc:
            if session["cancel"].is_set():
                return
            with _dashboard_lock:
                _dashboard_state["activity"] = "Speech not clear; waiting for another attempt"
                _dashboard_state["last"] = {
                    "transcript": "", "answer": str(exc), "intent": "VOICE_NOT_RECOGNIZED",
                    "confidence": 0.0, "source": "dual-microphone-validation", "elapsed_ms": round((time.perf_counter() - started) * 1000),
                }
            await websocket.send_json({"type": "error", "message": str(exc)})
            return

        if session["cancel"].is_set():
            return
        answer = result["answer"]

        # Reuse the existing neural TTS route/cache; no second HTTP round trip.
        tts_started = time.perf_counter()
        audio_response = await asyncio.to_thread(
            tts_audio, TTSRequest(text=answer), (API_TOKEN or None)
        )
        tts_ms = round((time.perf_counter() - tts_started) * 1000)
        if session["cancel"].is_set():
            return

        audio_pcm = audio_response.body
        if not audio_pcm:
            raise RuntimeError("TTS produced no speaker audio.")

        elapsed_ms = round((time.perf_counter() - started) * 1000)
        print(
            f"[LIVE TIMING] STT={stt_ms} ms | AI={ai_ms} ms | "
            f"TTS={tts_ms} ms | total={elapsed_ms} ms"
        )
        with _dashboard_lock:
            _dashboard_state["device"]["connected"] = True
            _dashboard_state["activity"] = "Live answer audio streaming to ESP32"
            _dashboard_state["last"] = {
                "transcript": transcript, "answer": answer,
                "intent": str(result.get("intent", "UNKNOWN")),
                "confidence": float(result.get("confidence", 0.0) or 0.0),
                "source": result.get("source"), "elapsed_ms": elapsed_ms,
            }
        _event(f"Live WebSocket answered in {elapsed_ms} ms; language={detected_language}")

        await websocket.send_json({
            "type": "answer", "transcript": transcript, "answer": answer,
            "language": detected_language, "elapsed_ms": elapsed_ms,
            "audio_format": "s16le-mono", "sample_rate": 16000,
            "audio_bytes": len(audio_pcm),
            "stt_ms": stt_ms,
            "ai_ms": ai_ms,
            "tts_ms": tts_ms,
        })
        for start in range(0, len(audio_pcm), 2048):
            if session["cancel"].is_set():
                return
            await websocket.send_bytes(audio_pcm[start:start + 2048])
        await websocket.send_json({"type": "done", "elapsed_ms": elapsed_ms})
    except WebSocketDisconnect:
        print("[LIVE] ESP32 disconnected.")
    except Exception as exc:
        if session["cancel"].is_set():
            print("[LIVE] Session cancelled by user.")
            return
        print(f"[LIVE ERROR] {type(exc).__name__}: {exc}")
        try:
            await websocket.send_json({"type": "error", "message": str(exc)[:250]})
        except Exception:
            pass
    finally:
        try:
            _live_sessions.remove(session)
        except ValueError:
            pass
        if temp_path:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
        try:
            await websocket.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Dashboard + persistent pairing + heartbeat API
# ---------------------------------------------------------------------------
from fastapi.responses import HTMLResponse
from datetime import datetime
import json

PAIRING_STATE_FILE = Path(__file__).resolve().parent / "pairing_state.json"
HEARTBEAT_TIMEOUT_SECONDS = 30

_dashboard_state = {
    "pairing": {"status": "NO REQUEST", "device_id": None, "ip": None},
    "device": {"connected": False, "ip": None, "last_heartbeat": None},
    "activity": "Server ready; waiting for device",
    "listening": {"active": False, "processing": False, "language": "auto", "device_connected": False},
    "last": {},
    "events": [],
}
_dashboard_lock = threading.RLock()
_last_heartbeat_monotonic = 0.0


def _event(message: str) -> None:
    with _dashboard_lock:
        _dashboard_state["events"].append(f"{datetime.now().strftime('%H:%M:%S')} {message}")
        _dashboard_state["events"] = _dashboard_state["events"][-100:]


def _save_pairing_state() -> None:
    """Persist approval/rejection; never persist transient online state as online."""
    with _dashboard_lock:
        payload = {
            "status": _dashboard_state["pairing"].get("status", "NO REQUEST"),
            "device_id": _dashboard_state["pairing"].get("device_id"),
            "ip": _dashboard_state["pairing"].get("ip"),
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
    PAIRING_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = PAIRING_STATE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    temp.replace(PAIRING_STATE_FILE)


def _load_pairing_state() -> None:
    global _last_heartbeat_monotonic
    try:
        if not PAIRING_STATE_FILE.exists():
            return
        saved = json.loads(PAIRING_STATE_FILE.read_text(encoding="utf-8"))
        status = str(saved.get("status", "NO REQUEST")).upper()
        if status not in {"NO REQUEST", "PENDING", "APPROVED", "REJECTED"}:
            status = "NO REQUEST"
        # A pending request cannot survive a server restart as a live request.
        if status == "PENDING":
            status = "NO REQUEST"
        with _dashboard_lock:
            _dashboard_state["pairing"] = {
                "status": status,
                "device_id": saved.get("device_id"),
                "ip": saved.get("ip"),
            }
            _dashboard_state["device"] = {"connected": False, "ip": saved.get("ip"), "last_heartbeat": None}
            _dashboard_state["activity"] = "Saved pairing loaded; waiting for device heartbeat"
        _event(f"Loaded saved pairing state: {status}")
    except Exception as exc:
        print(f"[PAIRING] Could not load saved state: {type(exc).__name__}: {exc}")


def _expire_heartbeat_locked() -> None:
    global _last_heartbeat_monotonic
    if _dashboard_state["device"].get("connected") and _last_heartbeat_monotonic:
        if time.monotonic() - _last_heartbeat_monotonic > HEARTBEAT_TIMEOUT_SECONDS:
            _dashboard_state["device"]["connected"] = False
            _dashboard_state["activity"] = "Device offline; saved pairing approval retained"
            _event("Heartbeat timeout; device marked offline")
            _last_heartbeat_monotonic = 0.0


@app.get("/", response_class=HTMLResponse)
def dashboard_home():
    page = Path(__file__).resolve().parents[2] / "dashboard" / "index.html"
    if not page.exists():
        return HTMLResponse("RoboBuddy dashboard file is missing.", status_code=500)
    return HTMLResponse(page.read_text(encoding="utf-8"))


# Persistent control channel: dashboard button -> ESP32-S3 microphone capture.
_control_clients: set[WebSocket] = set()

# Cancel support (dashboard "Cancel" button).
_live_sessions: list = []          # active /api/live sessions
_cancel_quiet_until = 0.0          # briefly ignore stale ESP32 "processing/done/error" after a cancel


@app.websocket("/api/control")
async def device_control(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    device_id = websocket.query_params.get("device_id", "robobuddy-esp32s3")
    if API_TOKEN and token != API_TOKEN:
        await websocket.close(code=1008, reason="Invalid device token")
        return
    with _dashboard_lock:
        pairing = dict(_dashboard_state["pairing"])
    if pairing.get("status") != "APPROVED" or pairing.get("device_id") != device_id:
        await websocket.close(code=1008, reason="Device is not approved")
        return

    await websocket.accept()
    _control_clients.add(websocket)
    with _dashboard_lock:
        _dashboard_state["listening"]["device_connected"] = True
        _dashboard_state["activity"] = "ESP32 control channel connected"
    _event("ESP32 control channel connected")
    try:
        while True:
            raw = await websocket.receive_text()
            try:
                message = json.loads(raw)
            except (TypeError, ValueError):
                continue
            event_name = str(message.get("event", ""))
            if event_name == "status":
                state = str(message.get("state", "")).lower()
                with _dashboard_lock:
                    global _cancel_quiet_until
                    if state == "listening":
                        _cancel_quiet_until = 0.0
                    if state in {"processing", "done", "error"} and time.monotonic() < _cancel_quiet_until:
                        # Late status from the ESP32 for a question the user already cancelled.
                        _dashboard_state["listening"]["active"] = False
                        _dashboard_state["listening"]["processing"] = False
                        _dashboard_state["activity"] = "Cancelled. Ready for the next question"
                    elif state == "listening":
                        _dashboard_state["listening"]["active"] = True
                        _dashboard_state["listening"]["processing"] = False
                        _dashboard_state["activity"] = "Listening through both ESP32 microphones"
                    elif state in {"processing", "done", "error", "idle"}:
                        _dashboard_state["listening"]["active"] = False
                        _dashboard_state["listening"]["processing"] = (state == "processing")
                        _dashboard_state["activity"] = {
                            "processing": "Speech captured; recognizing and preparing answer",
                            "done": "Answer playback completed",
                            "error": "Microphone request failed",
                            "idle": "Ready for the next question",
                        }.get(state, "Ready")
                _event(f"ESP32 voice state: {state or 'unknown'}")
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print(f"[CONTROL WS] {type(exc).__name__}: {exc}")
    finally:
        _control_clients.discard(websocket)
        with _dashboard_lock:
            _dashboard_state["listening"]["device_connected"] = bool(_control_clients)
            _dashboard_state["listening"]["active"] = False
            _dashboard_state["listening"]["processing"] = False
        _event("ESP32 control channel disconnected")


class ListenCommand(BaseModel):
    language: str = Field(default="auto", pattern="^(auto|ta|en)$")


@app.post("/api/listen/{action}")
async def dashboard_listen(action: str, command: ListenCommand):
    if action not in {"start", "stop"}:
        raise HTTPException(status_code=404, detail="Use start or stop")
    if not _control_clients:
        raise HTTPException(
            status_code=409,
            detail="ESP32 control channel is offline. Check Wi-Fi, pairing approval and the ESP32 firmware update.",
        )
    with _dashboard_lock:
        if action == "start" and _dashboard_state["listening"].get("processing"):
            raise HTTPException(status_code=409, detail="RoboBuddy is still preparing or playing the previous answer.")
    payload = {
        "command": "listen_start" if action == "start" else "listen_stop",
        "language": command.language,
    }
    delivered = 0
    stale = []
    for client in list(_control_clients):
        try:
            await client.send_json(payload)
            delivered += 1
        except Exception:
            stale.append(client)
    for client in stale:
        _control_clients.discard(client)
    if not delivered:
        raise HTTPException(status_code=409, detail="Could not send the microphone command to ESP32.")
    with _dashboard_lock:
        _dashboard_state["listening"]["language"] = command.language
        if action == "start":
            global _cancel_quiet_until
            _cancel_quiet_until = 0.0
            _dashboard_state["listening"]["active"] = True
            _dashboard_state["listening"]["processing"] = False
            _dashboard_state["activity"] = "Starting dual-microphone capture"
        else:
            _dashboard_state["activity"] = "Stopping microphone capture"
    _event(f"Dashboard requested microphone {action} (language={command.language})")
    return {"success": True, "action": action, "language": command.language}


@app.post("/api/cancel")
async def dashboard_cancel():
    """Cancel / stop the current question at any stage and get ready for the next one.

    Works while listening, recognizing speech, waiting for the College AI answer,
    generating speech, or while the answer is being played on the ESP32 speaker.
    """
    global _cancel_quiet_until
    sessions = list(_live_sessions)
    for session in sessions:
        session["cancel"].set()
    # Closing the live socket stops the answer stream; the ESP32 firmware treats the
    # disconnect as a failed request, stops sending/playing and returns to idle.
    for session in sessions:
        try:
            await session["ws"].close(code=1000)
        except Exception:
            pass
    # Stop laptop-speaker playback if it is enabled and currently speaking.
    if _tts_instance is not None:
        try:
            _tts_instance.stop()
        except Exception:
            pass
    with _dashboard_lock:
        _cancel_quiet_until = time.monotonic() + 4.0
        _dashboard_state["listening"]["active"] = False
        _dashboard_state["listening"]["processing"] = False
        _dashboard_state["activity"] = "Cancelled. Ready for the next question"
        last = dict(_dashboard_state.get("last") or {})
        last["answer"] = "Cancelled by user."
        last["intent"] = "CANCELLED"
        _dashboard_state["last"] = last
    _event(f"Dashboard cancelled the current question ({len(sessions)} active session(s))")
    return {"success": True, "cancelled_sessions": len(sessions)}


@app.get("/api/dashboard/status")
def dashboard_status():
    with _dashboard_lock:
        _expire_heartbeat_locked()
        snapshot = json.loads(json.dumps(_dashboard_state))
    return {"server": "Online", "heartbeat_timeout_seconds": HEARTBEAT_TIMEOUT_SECONDS, **snapshot}


class PairRequest(BaseModel):
    device_id: str = Field(default="robobuddy-head", min_length=1, max_length=80)


@app.post("/api/pair/request")
def pairing_request(req: PairRequest, request: Request):
    ip = request.client.host if request.client else None
    with _dashboard_lock:
        current = _dashboard_state["pairing"]
        current_id = current.get("device_id")
        status = current.get("status")
        if current_id == req.device_id and status == "APPROVED":
            # Repeated boot/retry requests must never downgrade approval.
            _dashboard_state["device"]["ip"] = ip or _dashboard_state["device"].get("ip")
            response_status = "APPROVED"
        elif current_id == req.device_id and status == "REJECTED":
            response_status = "REJECTED"
        elif status == "APPROVED" and current_id and current_id != req.device_id:
            raise HTTPException(status_code=409, detail="Another device is already approved. Reset pairing first.")
        elif status == "REJECTED" and current_id and current_id != req.device_id:
            raise HTTPException(status_code=403, detail="A device was rejected. Reset pairing deliberately before pairing another device.")
        else:
            _dashboard_state["pairing"] = {"status": "PENDING", "device_id": req.device_id, "ip": ip}
            _dashboard_state["device"] = {"connected": False, "ip": ip, "last_heartbeat": None}
            _dashboard_state["activity"] = "Device is waiting for laptop approval"
            response_status = "PENDING"
    if response_status == "PENDING":
        _save_pairing_state()
        _event(f"Pairing request from {req.device_id} ({ip or 'unknown IP'})")
    return {"success": True, "status": response_status, "message": {
        "PENDING": "Waiting for laptop approval",
        "APPROVED": "Device is already approved",
        "REJECTED": "Device was rejected; administrator reset is required",
    }[response_status]}


@app.get("/api/pair/status")
def pairing_status(device_id: str = "robobuddy-head"):
    with _dashboard_lock:
        pairing = dict(_dashboard_state["pairing"])
    if pairing.get("device_id") not in (None, device_id):
        return {"status": "REJECTED", "device_id": device_id, "message": "This device is not the paired device."}
    return {"status": pairing["status"], "device_id": pairing.get("device_id")}


@app.post("/api/device/heartbeat")
def device_heartbeat(req: PairRequest, request: Request):
    global _last_heartbeat_monotonic
    ip = request.client.host if request.client else None
    with _dashboard_lock:
        pairing = _dashboard_state["pairing"]
        if pairing.get("device_id") != req.device_id or pairing.get("status") != "APPROVED":
            raise HTTPException(status_code=403, detail="Device is not approved")
        _last_heartbeat_monotonic = time.monotonic()
        _dashboard_state["device"] = {"connected": True, "ip": ip, "last_heartbeat": datetime.now().isoformat(timespec="seconds")}
        _dashboard_state["activity"] = "Device connected; heartbeat received"
    return {"success": True, "status": "APPROVED", "connected": True}


@app.post("/api/pair/accept")
def pairing_accept():
    with _dashboard_lock:
        if _dashboard_state["pairing"]["status"] != "PENDING":
            raise HTTPException(status_code=409, detail="There is no pending pairing request")
        _dashboard_state["pairing"]["status"] = "APPROVED"
        _dashboard_state["activity"] = "Device approved; waiting for heartbeat"
    _save_pairing_state()
    _event("Device pairing accepted from dashboard")
    return {"success": True, "status": "APPROVED", "message": "Device approved and saved"}


@app.post("/api/pair/reject")
def pairing_reject():
    with _dashboard_lock:
        if _dashboard_state["pairing"]["status"] not in {"PENDING", "APPROVED"}:
            raise HTTPException(status_code=409, detail="There is no pending/approved device")
        _dashboard_state["pairing"]["status"] = "REJECTED"
        _dashboard_state["device"]["connected"] = False
        _dashboard_state["activity"] = "Device rejected by user"
    _save_pairing_state()
    _event("Device pairing rejected by dashboard")
    return {"success": True, "status": "REJECTED", "message": "Device rejected; reset required to pair again"}


@app.post("/api/pair/reset")
def pairing_reset():
    global _last_heartbeat_monotonic
    with _dashboard_lock:
        _dashboard_state["pairing"] = {"status": "NO REQUEST", "device_id": None, "ip": None}
        _dashboard_state["device"] = {"connected": False, "ip": None, "last_heartbeat": None}
        _dashboard_state["activity"] = "Pairing reset; waiting for a new device request"
        _last_heartbeat_monotonic = 0.0
    try:
        PAIRING_STATE_FILE.unlink(missing_ok=True)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not remove pairing state: {exc}") from exc
    _event("Administrator reset pairing state")
    return {"success": True, "status": "NO REQUEST", "message": "Pairing reset; a new request is required"}


_load_pairing_state()
print(f"[STARTUP] RoboBuddy bridge v{app.version} loaded from: {Path(__file__).resolve()}")
print("[STARTUP] Pair-status route registered:", any(getattr(route, "path", None) == "/api/pair/status" for route in app.routes))
