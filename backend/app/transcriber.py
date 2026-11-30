import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

_client: SarvamAI | None = None


def get_sarvam_client() -> SarvamAI:
    global _client
    if _client is None:
        api_key = os.getenv("SARVAM_API_KEY")
        if not api_key:
            raise RuntimeError("SARVAM_API_KEY is not set.")
        _client = SarvamAI(api_subscription_key=api_key)
    return _client


def transcribe_audio(audio_path: str, language_code: str = "unknown") -> dict:
    client = get_sarvam_client()
    with open(audio_path, "rb") as audio_file:
        response = client.speech_to_text.transcribe(
            file=audio_file,
            model="saaras:v4",
            mode="codemix",
            language_code=language_code,
        )
    return {
        "transcription": getattr(response, "transcript", "") or "",
        "language_code": getattr(response, "language_code", None) or "hi-IN",
    }