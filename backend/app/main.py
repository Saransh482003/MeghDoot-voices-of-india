import base64
import tempfile
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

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

graph = Neo4jGraphStore()
graph.seed_scheme_graph()
SCHEMAS = load_all_schemas()

# Active call state per phone number
SESSIONS: dict[str, dict] = {}

class StartSessionRequest(BaseModel):
    phone: str
    schema_id: str | None = None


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


@app.get("/api/schemas")
def list_schemas():
    return {"schemas": list(SCHEMAS.values())}

@app.get("/api/graph/{phone}")
def get_graph(phone: str):
    phone = normalize_phone(phone)
    return {
        "phone": phone,
        "profile": graph.get_active_profile(phone),
        "family_benefits": graph.discover_family_benefits(phone),
        "graph": graph.get_visual_graph(phone),
    }

@app.post("/api/session/start")
def start_session(req: StartSessionRequest):
    phone = normalize_phone(req.phone)
    profile = graph.get_active_profile(phone)
    family_benefits = graph.discover_family_benefits(phone)
    name = profile.get("user.full_name")

    if name:
        greeting = (
            f"नमस्ते {name} जी! मैं मेघदूत एआई से काव्या बोल रही हूँ। "
            "आपकी पिछली जानकारी सुरक्षित है। आज आप किस योजना या कॉलेज फॉर्म के लिए मदद चाहते हैं?"
        )
    else:
        greeting = (
            "नमस्ते! मैं मेघदूत एआई से काव्या बोल रही हूँ। "
            "आप किस सरकारी योजना, छात्रवृत्ति या यूनिवर्सिटी फॉर्म को भरना चाहते हैं?"
        )

    SESSIONS[phone] = {
        "schema_id": req.schema_id,
        "language_code": "unknown",
        "last_ai_reply": greeting,
    }

    audio_b64 = base64.b64encode(synthesize_speech(greeting, "hi-IN")).decode("utf-8")
    active_schema = SCHEMAS.get(req.schema_id) if req.schema_id else None

    return {
        "phone": phone,
        "greeting": greeting,
        "audio_base64": audio_b64,
        "active_schema": active_schema,
        "profile": profile,
        "family_benefits": family_benefits,
        "ready_to_submit": compute_ready(active_schema, profile),
        "graph": graph.get_visual_graph(phone),
    }

@app.post("/api/session/switch-schema")
def switch_schema(req: SwitchSchemaRequest):
    phone = normalize_phone(req.phone)
    if req.schema_id not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Schema not found")

    session = SESSIONS.setdefault(
        phone, {"schema_id": None, "language_code": "hi-IN", "last_ai_reply": ""}
    )
    session["schema_id"] = req.schema_id
    schema = SCHEMAS[req.schema_id]
    profile = graph.get_active_profile(phone)
    ready = compute_ready(schema, profile)

    return {
        "phone": phone,
        "active_schema": schema,
        "profile": profile,
        "family_benefits": graph.discover_family_benefits(phone),
        "ready_to_submit": ready,
        "graph": graph.get_visual_graph(phone),
    }

@app.post("/api/session/turn")
async def voice_turn(phone: str = Form(...), audio: UploadFile = File(...)):
    phone = normalize_phone(phone)
    session = SESSIONS.setdefault(
        phone, {"schema_id": None, "language_code": "unknown", "last_ai_reply": ""}
    )

    # Save uploaded browser/phone audio to a temp file
    suffix = Path(audio.filename or "audio.webm").suffix or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await audio.read())
        tmp_path = tmp.name

    try:
        stt = transcribe_audio(tmp_path, language_code=session["language_code"])
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    transcript = (stt.get("transcription") or stt.get("transcript") or "").strip()
    detected_lang = stt.get("language_code") or "hi-IN"

    # Sticky language lock after first substantive utterance (3+ words)
    if session["language_code"] == "unknown" and len(transcript.split()) >= 3:
        session["language_code"] = detected_lang
    active_lang = session["language_code"] if session["language_code"] != "unknown" else detected_lang

    profile = graph.get_active_profile(phone)
    family_benefits = graph.discover_family_benefits(phone)

    if not transcript:
        return {
            "transcript": "",
            "reply_to_user": "",
            "audio_base64": None,
            "active_schema": SCHEMAS.get(session["schema_id"]),
            "profile": profile,
            "family_benefits": family_benefits,
            "ready_to_submit": compute_ready(SCHEMAS.get(session["schema_id"]), profile),
            "submitted_receipt": None,
            "graph": graph.get_visual_graph(phone),
        }

    # Step A: Auto-route to the right schema if none is active yet
    if not session["schema_id"]:
        route = route_to_schema(transcript, active_lang, SCHEMAS)
        if not route.schema_id or route.schema_id not in SCHEMAS:
            reply = route.reply_if_unmatched
            session["last_ai_reply"] = reply
            audio_b64 = base64.b64encode(synthesize_speech(reply, active_lang)).decode("utf-8")
            return {
                "transcript": transcript,
                "language_code": active_lang,
                "reply_to_user": reply,
                "audio_base64": audio_b64,
                "active_schema": None,
                "profile": profile,
                "family_benefits": family_benefits,
                "ready_to_submit": False,
                "submitted_receipt": None,
                "graph": graph.get_visual_graph(phone),
            }
        session["schema_id"] = route.schema_id

    schema = SCHEMAS[session["schema_id"]]

    # Step B: Extract fields & generate spoken reply
    result = extract_form_fields(
        transcript=transcript,
        language_code=active_lang,
        form_schema=schema,
        known_profile=profile,
        family_benefits=family_benefits,
        last_ai_reply=session["last_ai_reply"],
    )

    # Step C: Persist facts to Neo4j + auto-link father's phone if spoken
    for fact in result.extracted_facts:
        val = normalize_phone(fact.value) if fact.key == "user.father_phone" else fact.value
        graph.upsert_fact(phone, fact.key, val)
        profile[fact.key] = val
        if fact.key == "user.father_phone":
            graph.link_family(phone, val, relation="CHILD_OF")

    for fam in result.family_mentions:
        if fam.phone:
            graph.link_family(phone, normalize_phone(fam.phone), relation=fam.relation)

    # Re-check family benefits right after linking!
    new_family_benefits = graph.discover_family_benefits(phone)
    reply_text = result.reply_to_user

    # If a NEW family benefit was just unlocked on this turn, append an alert in Hindi!
    if new_family_benefits and not family_benefits:
        b = new_family_benefits[0]
        reply_text += (
            f" खुशखबरी! आपके परिवार के पीएम किसान रिकॉर्ड के कारण आप "
            f"{b['unlocked_scheme_title']} के लिए भी पात्र हैं—इसमें आपकी फीस माफ़ हो सकती है।"
        )
    family_benefits = new_family_benefits

    ready = compute_ready(schema, profile)
    receipt = None
    if ready and result.user_confirmed_submit:
        receipt = graph.record_submission(phone, schema["id"], schema["title"])

    session["last_ai_reply"] = reply_text
    audio_b64 = base64.b64encode(synthesize_speech(reply_text, active_lang)).decode("utf-8")

    return {
        "transcript": transcript,
        "language_code": active_lang,
        "extracted_facts": [f.model_dump() for f in result.extracted_facts],
        "reply_to_user": reply_text,
        "audio_base64": audio_b64,
        "active_schema": schema,
        "profile": profile,
        "family_benefits": family_benefits,
        "ready_to_submit": ready,
        "should_end_session": result.should_end_session,
        "submitted_receipt": receipt,
        "graph": graph.get_visual_graph(phone),
    }

@app.post("/api/partner-portal/submit/{schema_id}")
def submit_form_manual(schema_id: str, phone: str):
    """Manual button submit endpoint simulating an official API Setu partner portal."""
    phone = normalize_phone(phone)
    if schema_id not in SCHEMAS:
        raise HTTPException(status_code=404, detail="Schema not found")
    schema = SCHEMAS[schema_id]
    receipt = graph.record_submission(phone, schema["id"], schema["title"])
    return {"status": "accepted_by_partner_portal", "receipt": receipt, "graph": graph.get_visual_graph(phone)}