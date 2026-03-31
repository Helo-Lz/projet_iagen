"""
Piper TTS service wrapper.

Downloads and caches a French voice model on first use, then
delegates synthesis to the ``piper`` CLI binary.
"""

import logging
import os
import shutil
import subprocess
import tempfile
import urllib.request

logger = logging.getLogger(__name__)

PIPER_MODELS_DIR = os.getenv("PIPER_MODELS_DIR", "./data/piper-models")
PIPER_VOICE = os.getenv("PIPER_VOICE", "fr_FR-siwis-medium")
PIPER_MODEL_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx"
)
PIPER_CONFIG_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
    "fr/fr_FR/siwis/medium/fr_FR-siwis-medium.onnx.json"
)


class TTSService:
    """Text-to-Speech service using Piper TTS with a French voice."""

    def __init__(self):
        self._model_path: str | None = None
        self._config_path: str | None = None
        self._ensure_model()

    def _ensure_model(self):
        """Download the Piper voice model if it is not already cached."""
        os.makedirs(PIPER_MODELS_DIR, exist_ok=True)
        model_path = os.path.join(PIPER_MODELS_DIR, f"{PIPER_VOICE}.onnx")
        config_path = os.path.join(PIPER_MODELS_DIR, f"{PIPER_VOICE}.onnx.json")

        if not os.path.exists(model_path):
            logger.info("Downloading Piper voice model: %s...", PIPER_VOICE)
            try:
                urllib.request.urlretrieve(PIPER_MODEL_URL, model_path)
                urllib.request.urlretrieve(PIPER_CONFIG_URL, config_path)
                logger.info("Piper voice model downloaded successfully")
            except Exception as e:
                logger.warning(
                    "Could not download Piper model: %s. TTS will be unavailable.", e
                )
                return

        self._model_path = model_path
        self._config_path = config_path

    def synthesize(self, text: str) -> bytes:
        """Convert *text* to WAV audio bytes using Piper."""
        if not self._model_path:
            raise RuntimeError("Piper TTS model not available")

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            piper_cmd = shutil.which("piper") or "piper"

            process = subprocess.run(
                [piper_cmd, "--model", self._model_path, "--output_file", tmp_path],
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=30,
            )

            if process.returncode != 0:
                raise RuntimeError(f"Piper error: {process.stderr.decode()}")

            with open(tmp_path, "rb") as f:
                return f.read()
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


# Singleton instance
tts_service = TTSService()
