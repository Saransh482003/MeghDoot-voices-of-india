import sounddevice as sd
from scipy.io.wavfile import write
from app.transcriber import transcribe_audio

SAMPLE_RATE = 16000
DURATION_SEC = 6
OUT_FILE = "test_hindi.wav"

input("Press Enter and speak in Hindi for 6 seconds...")
print("Recording...")
audio = sd.rec(int(DURATION_SEC * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="int16")
sd.wait()
write(OUT_FILE, SAMPLE_RATE, audio)
print("Transcribing...")

result = transcribe_audio(OUT_FILE)
print("Detected Language:", result["language_code"])
print("Transcript:", result["transcription"])