import os
import io
import base64
import sounddevice as sd
from scipy.io import wavfile
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv()

client = SarvamAI(api_subscription_key=os.getenv("SARVAM_API_KEY"))

SUPPORTED_TTS_LANGS = {
    "hi-IN", "en-IN", "bn-IN", "gu-IN", "kn-IN",
    "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN",
}

def synthesize_speech(
    text: str, 
    language_code: str="hi-IN",
    speaker: str = "kavya_hi_conversational",
):
    """Convert AI reply text into WAV bytes using Sarvam bulbul:v4-flash."""

    lang = language_code if language_code in SUPPORTED_TTS_LANGS else "hi-IN"

    response = client.text_to_speech.convert(
        text=text,
        language_code=lang,
        model="bulbul:v4-flash",
        speaker=speaker,
        pace=0.95,
        temperature=0.4,
    )

    return base64.b64decode(response.audios[0])

def speak_text(text: str, language_code: str = "hi-IN") -> None:
    """Synthesize and play speech directly out of your speakers."""
    wav_bytes = synthesize_speech(text, language_code)
    sample_rate, audio_data = wavfile.read(io.BytesIO(wav_bytes))
    sd.play(audio_data, sample_rate)
    sd.wait()