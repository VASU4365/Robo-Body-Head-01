from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, HTTPException, UploadFile
from faster_whisper import WhisperModel

app = FastAPI(title="RoboBuddy Audio Service")

# Small model to keep resource requirements manageable.
# The model may be downloaded during first startup.
model = WhisperModel(
    "base",
    device="cpu",
    compute_type="int8",
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "RoboBuddy Audio Service",
    }


@app.post("/api/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...)
):
    """
    Receive a WAV recording and return recognized speech.
    """

    if audio.content_type not in (
        "audio/wav",
        "audio/x-wav",
        "application/octet-stream",
    ):
        # Some ESP32 HTTP clients send application/octet-stream.
        # Other clients may use an alternative WAV MIME type.
        if not (audio.filename or "").lower().endswith(".wav"):
            raise HTTPException(
                status_code=415,
                detail="Please upload a WAV audio file.",
            )

    data = await audio.read()

    if not data:
        raise HTTPException(
            status_code=400,
            detail="The uploaded audio is empty.",
        )

    if len(data) > 2_000_000:
        raise HTTPException(
            status_code=413,
            detail="Audio recording is too large.",
        )

    temp_path = None

    try:
        with NamedTemporaryFile(
            suffix=".wav",
            delete=False,
        ) as temp:
            temp.write(data)
            temp_path = Path(temp.name)

        segments, info = model.transcribe(
            str(temp_path),
            beam_size=1,
            vad_filter=True,
        )

        text = " ".join(
            segment.text.strip()
            for segment in segments
            if segment.text.strip()
        ).strip()

        return {
            "success": True,
            "language": info.language,
            "text": text,
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Audio transcription failed: {exc}",
        )

    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)