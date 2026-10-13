from functools import lru_cache
from importlib import import_module


@lru_cache(maxsize=1)
def load_model():
    """Load multilingual Whisper only when the transcription feature is used."""
    try:
        whisper = import_module("whisper")
    except ImportError as exc:
        raise RuntimeError(
            "Voice transcription is optional. Install backend/requirements-voice.txt "
            "to enable Whisper transcription."
        ) from exc
    return whisper.load_model("base")


def transcribe_audio(audio_path: str, language: str = "auto") -> str:
    """
    Convert an audio recording into text.

    language:
        "auto" - detect the language automatically
        "en"   - English
        "te"   - Telugu
    """
    model = load_model()
    selected_language = None if language == "auto" else language
    result = model.transcribe(audio_path, language=selected_language, fp16=False)
    return result["text"].strip()
