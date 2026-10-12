
from functools import lru_cache

import whisper


@lru_cache(maxsize=1)
def load_model():
    """Load the multilingual Whisper model once."""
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

    result = model.transcribe(
        audio_path,
        language=selected_language,
        fp16=False
    )

    return result["text"].strip()
