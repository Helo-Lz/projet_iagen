"""
faster-whisper Speech-to-Text service.

Lazy-loads the Whisper model on first transcription request to
keep application startup fast.
"""

import logging
import os
import tempfile

logger = logging.getLogger(__name__)

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")


class STTService:
    """Speech-to-Text service using faster-whisper."""

    def __init__(self):
        self._model = None

    def _load_model(self):
        """Lazy-load the Whisper model on first call."""
        if self._model is not None:
            return

        try:
            from faster_whisper import WhisperModel
        except ImportError:
            logger.warning("faster-whisper not installed. STT will be unavailable.")
            raise RuntimeError("faster-whisper not installed")

        logger.info("Loading Whisper model: %s...", WHISPER_MODEL)
        self._model = WhisperModel(
            WHISPER_MODEL,
            device="cpu",
            compute_type="int8",
        )
        logger.info("Whisper model loaded successfully")

    def transcribe(self, audio_bytes: bytes) -> str:
        """Transcribe raw audio bytes to French text."""
        self._load_model()

        # faster-whisper requires a file path, so write to a temp file
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            segments, info = self._model.transcribe(
                tmp_path,
                language="fr",
                beam_size=5,
                vad_filter=True,
            )

            text = " ".join(segment.text.strip() for segment in segments)
            logger.info(
                "Transcribed (%s, %.1fs): %s...",
                info.language,
                info.duration,
                text[:100],
            )
            return text
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


# Singleton instance
stt_service = STTService()
