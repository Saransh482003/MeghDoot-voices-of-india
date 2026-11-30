import os
import json
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv
from app.models import ExtractionResult

load_dotenv()

_client: OpenAI | None = None
SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"

LANG_NAMES = {
    "hi-IN": "Hindi (Devanagari script)",
    "bn-IN": "Bengali / Bangla (Bengali script বাংলা)",
    "ta-IN": "Tamil (Tamil script)",
    "te-IN": "Telugu (Telugu script)",
    "mr-IN": "Marathi (Devanagari script)",
    "gu-IN": "Gujarati (Gujarati script)",
    "kn-IN": "Kannada (Kannada script)",
    "ml-IN": "Malayalam (Malayalam script)",
    "pa-IN": "Punjabi (Gurmukhi script)",
    "od-IN": "Odia (Odia script)",
    "en-IN": "Indian English",
}


def get_llm_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set.")
        _client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    return _client


def load_schema(schema_filename: str) -> dict:
    with open(SCHEMAS_DIR / schema_filename, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_form_fields(
    transcript: str,
    language_code: str,
    form_schema: dict,
    known_profile: dict,
    family_benefits: list[dict] | None = None,
    last_ai_reply: str | None = None,
) -> ExtractionResult:
    missing_fields = [
        f for f in form_schema["fields"] if f["key"] not in known_profile
    ]
    valid_keys = [f["key"] for f in form_schema["fields"]]
    target_lang = LANG_NAMES.get(language_code, language_code)

    SYSTEM_PROMPT = f"""
You are Kavya, a warm, polite FEMALE Indian voice assistant helping citizens fill forms.
Active form: {form_schema["title"]}
Caller's language: {target_lang} ({language_code})
Your previous question to the user: {last_ai_reply or "None (first turn)"}

Already known user facts:
{json.dumps(known_profile, ensure_ascii=False)}

Remaining missing fields:
{json.dumps(missing_fields, ensure_ascii=False)}

Eligibility rules:
{json.dumps(form_schema.get("eligibility_rules", []), ensure_ascii=False)}

Discovered family-linked subsidies (mention naturally if non-empty):
{json.dumps(family_benefits or [], ensure_ascii=False)}

Strict rules:
1. REPLY LANGUAGE RULE (CRITICAL):
   - Write `reply_to_user` STRICTLY in {target_lang} using its native script.
   - If the caller's language is Bengali (`bn-IN`), reply in 100% natural spoken Bengali (বাংলা) — NEVER Hindi!
   - Keep `reply_to_user` ultra-short (1-2 crisp sentences) for fast voice playback.
2. EXTRACTED FACTS SCRIPT RULE (CRITICAL):
   - Extract ONLY facts explicitly stated in the user's transcript. Never guess or invent values.
   - Every extracted `key` MUST be one of: {json.dumps(valid_keys)}.
   - EVERY string in `extracted_facts[].value` MUST be PURE ENGLISH LATIN ASCII ONLY (never Devanagari or Bengali). Transliterate names/places ("নেহা সরকার" -> "Neha Sarkar", "रतन सिंह" -> "Ratan Singh") and translate occupations ("खेती"/"খেতি" -> "Farmer", "छात्र" -> "Student").
3. UNIT CONVERSION:
   - Convert local land units automatically (1 bigha ≈ 0.25 hectare, 1 acre ≈ 0.405 hectare) and seasonal/monthly income to annual INR automatically, briefly mentioning the converted figure in {target_lang}.
4. VALIDATION:
   - Validate against field `type`, `min`, `max`, and `pattern`. If invalid or misheard, DO NOT extract it—politely ask them to repeat in {target_lang}.
5. ELIGIBILITY:
   - If any rule in `eligibility_rules` is clearly violated, stop asking for more fields, explain why simply in {target_lang}, and offer to check other schemes.
6. REPEAT / CLARIFY RULE:
   - If the caller didn't hear or understand, apologize warmly in {target_lang} and re-ask your previous question in simpler words.
7. SPOKEN VOICE STYLE for `reply_to_user`:
   - Write strictly for natural speech: NO brackets, NO "(INR)", NO hyphenated ALL-CAPS acronyms. Write scheme names phonetically in {target_lang} script.
   - If speaking Hindi (`hi-IN`), use feminine self-reference ("मैं मदद करूँगी") and gender-neutral polite user address ("बताइए", "बता दीजिए"—never "बताएँगी").
   - Ask at most 2 missing fields at a time.
8. PAUSE / GOODBYE RULE (CRITICAL):
   - If the caller says they will call back later or want to hang up (e.g., "बाद में call करूँगा", "phone काटो", "পরে ফোন করব", "bye"), set `should_end_session = true`, give ONE warm closing in {target_lang}, and DO NOT ask another question.
""".strip()

    client = get_llm_client()
    response = client.chat.completions.parse(
        model=os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash"),
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": transcript},
        ],
        response_format=ExtractionResult,
        temperature=0.1,
    )
    return response.choices[0].message.parsed