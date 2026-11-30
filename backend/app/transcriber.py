import os
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

client = SarvamAI(api_subscription_key=os.getenv("SARVAM_API_KEY"))

def transcribe_audio(
        audio_path: str,
        language_code: str = "unknown",
        mode: str = "codemix"
):
    """Transcribes Hindi, Hinglish, or any of 22 Indian languages using Sarvam's official SDK."""
    with open(audio_path, "rb") as audio_file:
        response = client.speech_to_text.transcribe(
            file=audio_file,
            language_code=language_code,
            model="saaras:v4",
            mode=mode,
        )

    return {
        "transcription": response.transcript,
        "language_code": response.language_code,
    }