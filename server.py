"""kokoro-dev — minimal Kokoro TTS server with Apple Silicon MPS acceleration."""

import io
import logging
import os
import time
from pathlib import Path

os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

import torch
import numpy as np
import soundfile as sf
import lameenc
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from kokoro import KPipeline

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="kokoro-dev")

VOICE_DEFAULT = os.environ.get("KOKORO_VOICE", "af_heart")
LANG_CODE = os.environ.get("KOKORO_LANG", "a")
REPO_ID = os.environ.get("KOKORO_REPO_ID", "hexgrad/Kokoro-82M")
WARMUP_ON_STARTUP = os.environ.get("KOKORO_WARMUP_ON_STARTUP", "1") == "1"
SAMPLE_RATE = 24000
SUPPORTED_VOICES = [
    "af_heart",
    "af_bella",
    "af_nicole",
    "af_sarah",
    "af_sky",
    "am_adam",
    "am_michael",
    "bf_emma",
    "bf_isabella",
    "bm_george",
    "bm_lewis",
]

pipeline: KPipeline | None = None
TEST_PAGE_PATH = Path(__file__).resolve().parent / "examples" / "test.html"


def get_pipeline() -> KPipeline:
    global pipeline
    if pipeline is None:
        t0 = time.monotonic()
        logger.info(
            "Initializing Kokoro pipeline repo_id=%s lang=%s. First run may download model files.",
            REPO_ID,
            LANG_CODE,
        )
        pipeline = KPipeline(lang_code=LANG_CODE, repo_id=REPO_ID)
        logger.info("Kokoro pipeline initialized in %.2fs", time.monotonic() - t0)
    return pipeline


def warmup_pipeline() -> None:
    t0 = time.monotonic()
    logger.info(
        "Startup warmup enabled. Preloading default voice=%s. "
        "If this is first run, model download can take 1-3 minutes.",
        VOICE_DEFAULT,
    )
    pipe = get_pipeline()
    with torch.inference_mode():
        for _gs, _ps, audio in pipe(
            text="Warmup sentence for model preload.",
            voice=VOICE_DEFAULT,
            speed=1.0,
            split_pattern=r'(?<=[.!?])\s+',
        ):
            if audio is not None:
                break
    logger.info("Startup warmup complete in %.2fs", time.monotonic() - t0)


class SpeechRequest(BaseModel):
    model: str = "kokoro"
    input: str
    voice: str = VOICE_DEFAULT
    response_format: str = "mp3"
    speed: float = 1.0


AUDIO_CONTENT_TYPES = {
    "wav": "audio/wav",
    "flac": "audio/flac",
    "mp3": "audio/mpeg",
}

SEGMENT_BOUNDARY = "kokoro-segment"


def _encode_wav_chunk(audio: np.ndarray) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV")
    return buf.getvalue()


def _encode_flac_chunk(audio: np.ndarray) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="FLAC")
    return buf.getvalue()


def _encode_mp3_chunk(audio: np.ndarray) -> bytes:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    encoder = lameenc.Encoder()
    encoder.set_bit_rate(128)
    encoder.set_in_sample_rate(SAMPLE_RATE)
    encoder.set_channels(1)
    encoder.set_quality(2)
    return bytes(encoder.encode(pcm.tobytes()) + encoder.flush())


def _validate_speech_request(req: SpeechRequest) -> str:
    if not req.input.strip():
        raise HTTPException(status_code=400, detail="input must not be empty")

    fmt = req.response_format.lower()
    if fmt not in AUDIO_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported format: {fmt}. Use: {list(AUDIO_CONTENT_TYPES)}")
    return fmt


def _iter_encoded_segments(req: SpeechRequest, fmt: str):
    logger.info(
        "Speech request model=%s voice=%s format=%s speed=%.2f chars=%s",
        req.model,
        req.voice,
        fmt,
        req.speed,
        len(req.input),
    )

    pipe = get_pipeline()
    encoders = {"wav": _encode_wav_chunk, "flac": _encode_flac_chunk, "mp3": _encode_mp3_chunk}
    encode = encoders[fmt]

    def generate():
        t0 = time.monotonic()
        seg_count = 0
        with torch.inference_mode():
            for _gs, _ps, audio in pipe(text=req.input, voice=req.voice, speed=req.speed, split_pattern=r'(?<=[.!?])\s+'):
                if audio is None:
                    continue
                if isinstance(audio, torch.Tensor):
                    audio = audio.detach().cpu().numpy()
                seg_count += 1
                duration_sec = len(audio) / SAMPLE_RATE
                logger.info(
                    "Segment %s at %.2fs (%.2fs audio)",
                    seg_count,
                    time.monotonic() - t0,
                    duration_sec,
                )
                yield {
                    "index": seg_count,
                    "duration_sec": duration_sec,
                    "audio": encode(audio),
                }
        logger.info("All %s segments done at %.2fs", seg_count, time.monotonic() - t0)

    return generate()


def _multipart_segment_stream(req: SpeechRequest, fmt: str):
    content_type = AUDIO_CONTENT_TYPES[fmt]
    boundary_bytes = SEGMENT_BOUNDARY.encode("ascii")
    for segment in _iter_encoded_segments(req, fmt):
        audio_bytes = segment["audio"]
        header = (
            b"--" + boundary_bytes + b"\r\n" +
            f"Content-Type: {content_type}\r\n".encode("ascii") +
            f"X-Segment-Index: {segment['index']}\r\n".encode("ascii") +
            f"X-Segment-Duration-Ms: {int(segment['duration_sec'] * 1000)}\r\n".encode("ascii") +
            f"Content-Length: {len(audio_bytes)}\r\n".encode("ascii") +
            b"\r\n"
        )
        yield header
        yield audio_bytes
        yield b"\r\n"
    yield b"--" + boundary_bytes + b"--\r\n"


@app.on_event("startup")
async def startup() -> None:
    if not WARMUP_ON_STARTUP:
        logger.info("Startup warmup disabled (KOKORO_WARMUP_ON_STARTUP=0)")
        return
    try:
        warmup_pipeline()
    except Exception:
        logger.exception("Startup warmup failed; server will continue and lazy-load on request.")


@app.post("/v1/audio/speech")
def create_speech(req: SpeechRequest):
    fmt = _validate_speech_request(req)

    def generate():
        for segment in _iter_encoded_segments(req, fmt):
            yield segment["audio"]

    return StreamingResponse(generate(), media_type=AUDIO_CONTENT_TYPES[fmt])


@app.post("/v1/audio/speech/segments")
def create_speech_segments(req: SpeechRequest):
    fmt = _validate_speech_request(req)
    media_type = f'multipart/mixed; boundary="{SEGMENT_BOUNDARY}"'
    return StreamingResponse(_multipart_segment_stream(req, fmt), media_type=media_type)


@app.get("/v1/audio/voices")
async def list_voices():
    return {"voices": SUPPORTED_VOICES}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/test.html")
async def test_page():
    if not TEST_PAGE_PATH.exists():
        raise HTTPException(status_code=404, detail="test page not found")
    return FileResponse(TEST_PAGE_PATH)


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("KOKORO_HOST", "127.0.0.1")
    port = int(os.environ.get("KOKORO_PORT", "8880"))
    uvicorn.run("server:app", host=host, port=port)
