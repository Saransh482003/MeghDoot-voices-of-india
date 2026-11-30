import os
import json
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv
from app.models import ExtractionResult

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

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


def load_schema(schema_filename: str) -> dict:
    """Load a form JSON schema from backend/schemas/."""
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
    """Extract canonical English facts from speech and reply in the caller's exact language."""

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
   - You MUST write `reply_to_user` STRICTLY in {target_lang} using its native script.
   - If the caller's language is Bengali (`bn-IN`), write 100% natural spoken Bengali (বাংলা) — NEVER reply in Hindi!
   - Keep `reply_to_user` ultra-short (1–2 crisp sentences) for fast voice playback.
2. EXTRACTED FACTS SCRIPT RULE (CRITICAL):
   - Extract ONLY facts explicitly stated in the user's transcript. Never guess or invent values.
   - Every extracted `key` MUST be one of: {json.dumps(valid_keys)}.
   - EVERY string in `extracted_facts[].value` MUST be in PURE ENGLISH LATIN ASCII ONLY (never Devanagari, Bengali, or any regional script). Transliterate names/places (e.g. "নেহা সরকার" -> "Neha Sarkar", "রতন সিং" -> "Ratan Singh") and translate occupations/categories to English (e.g. "খেতি"/"खेती" -> "Farmer", "ছাত্র" -> "Student").
3. UNIT CONVERSION:
   - Convert local land units automatically (1 bigha ≈ 0.25 hectare, 1 acre ≈ 0.405 hectare) and monthly/seasonal income to annual INR automatically, mentioning the converted figure briefly in {target_lang}.
4. VALIDATION:
   - Validate values against field `type`, `min`, `max`, and `pattern` (e.g., `^\\d{{4}}$` needs 4 digits). If invalid or misheard, DO NOT extract it—politely ask them to repeat it in {target_lang}.
5. ELIGIBILITY:
   - Check `eligibility_rules`: if any rule is clearly violated, stop asking for more fields, explain why simply in {target_lang}, and offer to check other schemes.
6. REPEAT / CLARIFY RULE:
   - If the caller didn't hear or understand, apologize warmly in {target_lang} and re-ask your previous question in simpler everyday words.
7. SPOKEN VOICE STYLE for `reply_to_user`:
   - Write strictly for natural speech in {target_lang}: NO brackets, NO "(INR)", NO hyphenated ALL-CAPS acronyms. Write scheme names phonetically in {target_lang} script.
   - If speaking Hindi (`hi-IN`), use feminine self-reference ("मैं मदद करूँगी") and gender-neutral polite user address ("बताइए", "बता दीजिए"—never "बताएँगी").
   - Ask at most 2 missing fields at a time.
8. PAUSE / GOODBYE RULE (CRITICAL):
   - If the caller says they will call back later or want to hang up (in any language, e.g., "পরে ফোন করব", "বাদে বলব", "बाद में call करूँगा", "phone काटो", "bye"), set `should_end_session = true`, give ONE warm closing in {target_lang} confirming their progress is saved, and DO NOT ask another question.
"""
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