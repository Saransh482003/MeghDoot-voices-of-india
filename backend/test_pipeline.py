import json
import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write
from app.transcriber import transcribe_audio
from app.extractor import load_schema, extract_form_fields
from app.speaker import speak_text
from app.graph_store import Neo4jGraphStore

SAMPLE_RATE = 16000
DURATION_SEC = 20
TURN_LIMIT = 20


def record_until_silence(
    filename: str = "turn.wav",
    sample_rate: int = 16000,
    silence_threshold: float = 0.015,
    silence_duration: float = 1.5,
    max_duration: float = 20.0,
) -> str:
    """Start recording when speech begins, stop automatically after 1.5s of silence."""
    chunk_sec = 0.1
    chunk_samples = int(sample_rate * chunk_sec)
    frames = []
    speech_started = False
    silent_chunks = 0
    max_silent_chunks = int(silence_duration / chunk_sec)
    max_chunks = int(max_duration / chunk_sec)

    print("Listening... speak now.")
    with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32") as stream:
        for _ in range(max_chunks):
            chunk, _ = stream.read(chunk_samples)
            rms = float(np.sqrt(np.mean(chunk ** 2)))

            if rms > silence_threshold:
                speech_started = True
                silent_chunks = 0
                frames.append(chunk.copy())
            elif speech_started:
                frames.append(chunk.copy())
                silent_chunks += 1
                if silent_chunks >= max_silent_chunks:
                    break

    if not frames:
        audio = np.zeros((sample_rate, 1), dtype="int16")
    else:
        audio = (np.concatenate(frames, axis=0) * 32767).astype("int16")

    write(filename, sample_rate, audio)
    return filename


graph = Neo4jGraphStore()
graph.seed_scheme_graph()

try:
    phone = input("Enter user phone (e.g. +919800000001): ").strip()
    schema_file = input("Schema file [pm_kisan.json]: ").strip() or "pm_kisan.json"

    schema = load_schema(schema_file)
    required_keys = [f["key"] for f in schema["fields"] if f.get("required")]

    known_profile = graph.get_active_profile(phone)
    family_benefits = graph.discover_family_benefits(phone)
    last_ai_reply = ""

    print("Loaded from Neo4j:", json.dumps(known_profile, indent=2, ensure_ascii=False))
    if family_benefits:
        print("Family-unlocked benefits:", json.dumps(family_benefits, indent=2, ensure_ascii=False))

    lang = None
    for turn in range(TURN_LIMIT):
        audio_path = record_until_silence(filename="turn.wav", max_duration=DURATION_SEC)

        stt = transcribe_audio(audio_path)
        transcript = stt["transcription"].strip()
        if not lang:
            lang = stt["language_code"] or "hi-IN"
        # lang = stt["language_code"] or "hi-IN"

        if not transcript:
            print("Didn't catch anything—try speaking closer to the mic.")
            continue

        print(f"You ({lang}): {transcript}")

        result = extract_form_fields(
            transcript=transcript,
            language_code=lang,
            form_schema=schema,
            known_profile=known_profile,
            family_benefits=family_benefits,
            last_ai_reply=last_ai_reply,
        )

        for fact in result.extracted_facts:
            graph.upsert_fact(phone, fact.key, fact.value)
            known_profile[fact.key] = fact.value

        for fam in result.family_mentions:
            if fam.phone:
                graph.link_family(phone, fam.phone, relation=fam.relation)
                family_benefits = graph.discover_family_benefits(phone)

        ready_to_submit = all(k in known_profile for k in required_keys)

        print("Extracted:", [f.model_dump() for f in result.extracted_facts])
        print("Form state so far:", json.dumps(known_profile, indent=2, ensure_ascii=False))
        print("AI Reply:", result.reply_to_user)

        speak_text(result.reply_to_user, language_code=lang)
        last_ai_reply = result.reply_to_user

        if ready_to_submit and result.user_confirmed_submit:
            receipt = graph.record_submission(phone, schema["id"], schema["title"])
            print("SUBMITTED & SAVED IN NEO4J:", json.dumps(receipt, indent=2))
            break

        if result.should_end_session:
            print("Session paused/ended cleanly. Progress saved in Neo4j.")
            break

finally:
    graph.close()