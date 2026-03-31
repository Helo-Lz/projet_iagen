"""
Text-to-Speech and Speech-to-Text REST endpoints.

TTS uses Piper (local, French voice).
STT uses faster-whisper (local, French language).
"""

import io
import logging

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.services.stt import stt_service
from app.services.tts import tts_service
from app.services.markdown_strip import strip_markdown_for_tts

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/tts")
async def text_to_speech(request: dict):
    """Convert text to speech using Piper TTS and return WAV audio."""
    text = request.get("text", "")
    if not text:
        raise HTTPException(status_code=400, detail="Text is required")

    try:
        clean_text = strip_markdown_for_tts(text)
        logger.debug("TTS input cleaned: %d -> %d chars", len(text), len(clean_text))
        audio_bytes = tts_service.synthesize(clean_text)
        return StreamingResponse(
            io.BytesIO(audio_bytes),
            media_type="audio/wav",
            headers={"Content-Disposition": "inline; filename=speech.wav"},
        )
    except Exception as e:
        logger.error("TTS error: %s", e)
        raise HTTPException(status_code=500, detail=f"TTS error: {e}")


@router.post("/stt")
async def speech_to_text(file: UploadFile = File(...)):
    """Convert uploaded audio to text using faster-whisper."""
    if not file.content_type or not file.content_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="Audio file required")

    try:
        audio_bytes = await file.read()
        text = stt_service.transcribe(audio_bytes)
        return {"text": text}
    except Exception as e:
        logger.error("STT error: %s", e)
        raise HTTPException(status_code=500, detail=f"STT error: {e}")
