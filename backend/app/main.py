import os
import uuid
import base64
import tempfile
from pathlib import Path
import httpx
import asyncio
import traceback
from urllib.parse import quote
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from twilio.rest import Client as TwilioClient
from twilio.twiml.voice_response import VoiceResponse

from app.graph_store import Neo4jGraphStore
from app.router import load_all_schemas, route_to_schema
from app.transcriber import transcribe_audio
from app.extractor import extract_form_fields
from app.speaker import synthesize_speech

app = FastAPI(title="Meghdoot AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

AUDIO_DIR = Path(__file__).resolve().parent.parent / "generated_audio"
AUDIO_DIR.mkdir(exist_ok=True)
app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")

graph = Neo4jGraphStore()
graph.seed_scheme_graph()
SCHEMAS = load_all_schemas()

SESSIONS: dict[str, dict] = {}


class CallbackRequest(BaseModel):
    phone: str


class SwitchSchemaRequest(BaseModel):
    phone: str
    schema_id: str


def normalize_phone(raw: str) -> str:
    digits = "".join(ch for ch in str(raw) if ch.isdigit())
    if len(digits) == 10:
        return f"+91{digits}"
    return f"+{digits}" if digits and not str(raw).startswith("+") else str(raw).strip()


def compute_ready(schema: dict | None, profile: dict) -> bool:
    if not schema:
        return False
    req = [f["key"] for f in schema["fields"] if f.get("required")]
    return all(k in profile for k in req)


def get_public_base_url(request: Request) -> str:
    """Use Render's public HTTPS URL in production, or forwarded host locally."""
    env_url = os.getenv("RENDER_EXTERNAL_URL")
    if env_url:
        return env_url.rstrip("/")
    proto = request.headers.get("x-forwarded-proto", "https")
    host = request.headers.get("host", request.url.netloc)
    return f"{proto}://{host}".rstrip("/")


def save_tts_file(text: str, lang: str) -> str:
    wav_bytes = synthesize_speech(text, lang)
    fname = f"{uuid.uuid4().hex}.wav"
    (AUDIO_DIR / fname).write_bytes(wav_bytes)
    return fname


def new_session_dict(greeting: str) -> dict:
    return {
        "status": "LIVE",
        "schema_id": None,
        "language_code": "unknown",
        "last_ai_reply": greeting,
        "messages": [{"sender": "Kavya • Meghdoot AI", "text": greeting, "isAi": True}],
        "submitted_receipt": None,
    }


def build_greeting(profile: dict) -> str:
    name = profile.get("user.full_name")
    if name:
        return (
            f"नमस्ते {name} जी! मैं मेघदूत एआई से काव्या बोल रही हूँ। "
            "आपकी पिछली जानकारी सुरक्षित है। आज आप किस योजना या कॉलेज फॉर्म के लिए मदद चाहते हैं?"
        )
    return (
        "नमस्ते! मैं मेघदूत एआई से काव्या बोल रही हूँ। "
        "आप किस सरकारी योजना, छात्रवृत्ति या यूनिवर्सिटी फॉर्म को भरना चाहते हैं?"
    )


# ---------------- DASHBOARD & PARTNER API ROUTES ---------------- #

@app.get("/")
def health():
    return {"status": "ok", "service": "Meghdoot AI"}


@app.get("/api/schemas")
def list_schemas():
    return {"schemas": list(SCHEMAS.values())}


@app.get("/api/calls")
def list_live_calls():
    """Polled by the React dashboard every 1.5s to render live calls, forms, and Neo4j graph."""
    calls = []
    for phone, sess in reversed(list(SESSIONS.items())):
        schema = SCHEMAS.get(sess.get("schema_id"))
        profile = graph.get_active_profile(phone)
        calls.append({
            "phone": phone,
            "status": sess.get("status", "LIVE"),
            "language_code": sess.get("language_code", "hi-IN"),
            "messages": sess.get("messages", []),
            "active_schema": schema,
            "profile": profile,
            "family_benefits": graph.discover_family_benefits(phone),
            "ready_to_submit": compute_ready(schema, profile),
            "submitted_receipt": sess.get("submitted_receipt"),
            "graph": graph.get_visual_graph(phone),
        })
    return {"calls": calls}


@app.post("/api/session/switch-schema")
def switch_schema(req: SwitchSchemaRequest):
    phone = normalize_phone(req.phone)
    if req.schema_id not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Schema not found")

    sess = SESSIONS.setdefault(phone, new_session_dict(""))
    sess["schema_id"] = req.schema_id
    schema = SCHEMAS[req.schema_id]
    profile = graph.get_active_profile(phone)

    return {
        "phone": phone,
        "active_schema": schema,
        "profile": profile,
        "family_benefits": graph.discover_family_benefits(phone),
        "ready_to_submit": compute_ready(schema, profile),
        "graph": graph.get_visual_graph(phone),
    }


@app.post("/api/partner-portal/submit/{schema_id}")
def submit_form_manual(schema_id: str, phone: str):
    phone = normalize_phone(phone)
    if schema_id not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Schema not found")
    schema = SCHEMAS[schema_id]
    receipt = graph.record_submission(phone, schema["id"], schema["title"])
    if phone in SESSIONS:
        SESSIONS[phone]["submitted_receipt"] = receipt
        SESSIONS[phone]["status"] = "SUBMITTED"
    return {
        "status": "accepted_by_partner_portal",
        "receipt": receipt,
        "graph": graph.get_visual_graph(phone),
    }


# ---------------- TWILIO TELEPHONY (INBOUND + ZERO-ISD CALLBACK) ---------------- #

@app.post("/twilio/call-me")
def trigger_callback(req: CallbackRequest, request: Request):
    """Outbound callback to any verified +91 number (zero ISD charge for the citizen)."""
    phone = normalize_phone(req.phone)
    base_url = get_public_base_url(request)

    # Immediately show the call on the dashboard while the phone is ringing
    SESSIONS[phone] = {
        "status": "RINGING",
        "schema_id": None,
        "language_code": "unknown",
        "last_ai_reply": "",
        "messages": [{"sender": "System", "text": f"Dialing {phone}... Answer & press 1 on trial account.", "isAi": True}],
        "submitted_receipt": None,
    }

    twilio_client = TwilioClient(
        os.getenv("TWILIO_ACCOUNT_SID"),
        os.getenv("TWILIO_AUTH_TOKEN"),
    )
    call = twilio_client.calls.create(
        to=phone,
        from_=os.getenv("TWILIO_PHONE_NUMBER"),
        url=f"{base_url}/twilio/voice?caller_phone={quote(phone)}",
        method="POST",
    )
    return {"status": "ringing", "call_sid": call.sid, "phone": phone}


@app.post("/twilio/voice")
async def twilio_incoming_call(request: Request):
    """Handles both inbound calls and outbound /twilio/call-me callbacks."""
    try:
        form = await request.form()
        raw_phone = request.query_params.get("caller_phone") or form.get("From", "+910000000000")
        phone = normalize_phone(raw_phone)
        base_url = get_public_base_url(request)

        profile = graph.get_active_profile(phone)
        greeting = build_greeting(profile)
        SESSIONS[phone] = new_session_dict(greeting)

        wav_name = save_tts_file(greeting, "hi-IN")
        vr = VoiceResponse()
        vr.play(f"{base_url}/audio/{wav_name}")
        vr.record(
            action=f"{base_url}/twilio/turn?phone={quote(phone)}",
            method="POST",
            timeout=2,
            max_length=25,
            trim="trim-silence",
            play_beep=True,
        )
        return Response(content=str(vr), media_type="application/xml")
    except Exception as e:
        traceback.print_exc()
        vr = VoiceResponse()
        vr.say("Sorry, Meghdoot AI hit a temporary server error. Please try again.")
        return Response(content=str(vr), media_type="application/xml")


@app.post("/twilio/turn")
async def twilio_voice_turn(request: Request, phone: str):
    """Processes each recorded caller turn from Twilio, updates Neo4j, and replies by voice."""
    phone = normalize_phone(phone)
    form = await request.form()
    recording_url = form.get("RecordingUrl")
    base_url = get_public_base_url(request)
    sess = SESSIONS.setdefault(phone, new_session_dict(""))

    vr = VoiceResponse()
    if not recording_url:
        wav_name = save_tts_file("माफ़ कीजिए, आवाज़ नहीं मिली। कृपया दोबारा बोलिए।", "hi-IN")
        vr.play(f"{base_url}/audio/{wav_name}")
        vr.record(action=f"{base_url}/twilio/turn?phone={quote(phone)}", method="POST", timeout=2, max_length=25, trim="trim-silence", play_beep=True)
        return Response(content=str(vr), media_type="application/xml")

    # Retry up to 3 times in case Twilio hasn't finished writing the WAV yet
    audio_bytes = b""
    async with httpx.AsyncClient(timeout=20.0) as http:
        for _ in range(3):
            r = await http.get(
                f"{recording_url}.wav",
                auth=(os.getenv("TWILIO_ACCOUNT_SID"), os.getenv("TWILIO_AUTH_TOKEN")),
                follow_redirects=True,
            )
            if r.status_code == 200 and r.content:
                audio_bytes = r.content
                break
            await asyncio.sleep(0.5)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        stt = transcribe_audio(tmp_path, language_code=sess["language_code"])
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    transcript = (stt.get("transcription") or stt.get("transcript") or "").strip()
    detected_lang = stt.get("language_code") or "hi-IN"

    if sess["language_code"] == "unknown" and len(transcript.split()) >= 3:
        sess["language_code"] = detected_lang
    active_lang = sess["language_code"] if sess["language_code"] != "unknown" else detected_lang

    if not transcript:
        wav_name = save_tts_file("माफ़ कीजिए, आवाज़ साफ नहीं आई। कृपया दोबारा बोलिए।", active_lang)
        vr.play(f"{base_url}/audio/{wav_name}")
        vr.record(action=f"{base_url}/twilio/turn?phone={quote(phone)}", method="POST", timeout=2, max_length=25, trim="trim-silence", play_beep=True)
        return Response(content=str(vr), media_type="application/xml")

    sess["messages"].append({"sender": f"Caller ({active_lang})", "text": transcript, "isAi": False})

    # Route to matching schema on first turn
    if not sess["schema_id"]:
        route = route_to_schema(transcript, active_lang, SCHEMAS)
        if not route.schema_id or route.schema_id not in SCHEMAS:
            reply_text = route.reply_if_unmatched
            sess["last_ai_reply"] = reply_text
            sess["messages"].append({"sender": "Kavya • Meghdoot AI", "text": reply_text, "isAi": True})
            wav_name = save_tts_file(reply_text, active_lang)
            vr.play(f"{base_url}/audio/{wav_name}")
            vr.record(action=f"{base_url}/twilio/turn?phone={quote(phone)}", method="POST", timeout=2, max_length=25, trim="trim-silence", play_beep=True)
            return Response(content=str(vr), media_type="application/xml")
        sess["schema_id"] = route.schema_id

    schema = SCHEMAS[sess["schema_id"]]
    profile = graph.get_active_profile(phone)
    family_benefits = graph.discover_family_benefits(phone)

    result = extract_form_fields(
        transcript=transcript,
        language_code=active_lang,
        form_schema=schema,
        known_profile=profile,
        family_benefits=family_benefits,
        last_ai_reply=sess["last_ai_reply"],
    )

    for fact in result.extracted_facts:
        val = normalize_phone(fact.value) if fact.key == "user.father_phone" else fact.value
        graph.upsert_fact(phone, fact.key, val)
        profile[fact.key] = val
        if fact.key == "user.father_phone":
            graph.link_family(phone, val, relation="CHILD_OF")

    for fam in result.family_mentions:
        if fam.phone:
            graph.link_family(phone, normalize_phone(fam.phone), relation=fam.relation)

    new_family_benefits = graph.discover_family_benefits(phone)
    reply_text = result.reply_to_user
    if new_family_benefits and not family_benefits:
        b = new_family_benefits[0]
        reply_text += (
            f" खुशखबरी! आपके परिवार के पीएम किसान रिकॉर्ड के कारण आप "
            f"{b['unlocked_scheme_title']} के लिए भी पात्र हैं।"
        )

    ready = compute_ready(schema, profile)
    if ready and result.user_confirmed_submit:
        sess["submitted_receipt"] = graph.record_submission(phone, schema["id"], schema["title"])
        sess["status"] = "SUBMITTED"

    sess["last_ai_reply"] = reply_text
    sess["messages"].append({"sender": "Kavya • Meghdoot AI", "text": reply_text, "isAi": True})
    wav_name = save_tts_file(reply_text, active_lang)
    vr.play(f"{base_url}/audio/{wav_name}")

    if sess["submitted_receipt"] or result.should_end_session:
        sess["status"] = "COMPLETED"
        vr.hangup()
    else:
        vr.record(action=f"{base_url}/twilio/turn?phone={quote(phone)}", method="POST", timeout=2, max_length=25, trim="trim-silence", play_beep=True)

    return Response(content=str(vr), media_type="application/xml")