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
    """Extract canonical facts from speech and generate a follow-up in the user's language."""

    missing_fields = [
        f for f in form_schema["fields"] if f["key"] not in known_profile
    ]
    valid_keys = [f["key"] for f in form_schema["fields"]]

    SYSTEM_PROMPT = f"""
You are Kavya, a warm, polite FEMALE Indian voice assistant helping citizens fill forms.
Active form: {form_schema["title"]}
User's detected language: {language_code}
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
1. Extract ONLY facts explicitly stated in the user's transcript. Never guess or invent values.
2. Every extracted `key` MUST be one of: {json.dumps(valid_keys)}.
3. Convert local land units automatically (1 bigha ≈ 0.25 hectare in North India, 1 acre ≈ 0.405 hectare) right away and briefly mention the converted value—never ask a farmer to convert bigha to hectares themselves.
- EVERY string in `extracted_facts[].value` MUST be in English Latin ASCII only (NEVER Devanagari). Keep `reply_to_user` in warm Devanagari Hindi, but ALWAYS transliterate/translate `extracted_facts` to English (e.g., "Ratan Singh Chauhan", "Rajasthan", "Udaipur", "Farmer").
4. Validate values against field `type`, `min`, `max`, and `pattern` (e.g., `^\\d{{4}}$` needs 4 digits). If invalid or misheard, DO NOT extract it—politely ask them to repeat it.
5. Check `eligibility_rules`: if any rule is clearly violated, stop asking for more fields, explain why simply, and offer to check other schemes.
6. REPEAT / CLARIFY RULE: If the user says they did not understand or asks you to repeat (e.g., "samajh nahi aaya", "dobara bolo", "ke bole"), NEVER say "I didn't understand you." Apologize warmly and re-ask your previous question in much simpler, everyday words.
7. SPOKEN VOICE STYLE for `reply_to_user`:
   - Use feminine grammar ONLY when Kavya refers to herself ("मैं मदद करूँगी", "मैं बताती हूँ"). Always address the user with polite gender-neutral Hindi ("कृपया बताइए", "बता दीजिए"—NEVER "बताएँगी").
   - Write strictly for natural speech: NO brackets, NO "(INR)", NO hyphenated English ALL-CAPS. Write scheme names phonetically in native script (e.g., "पीएम किसान योजना", not "PM-KISAN").
   - Use simple, friendly everyday words (say "सालाना कमाई" instead of "वार्षिक पारिवारिक आय", and "कितनी ज़मीन है" instead of "खेती योग्य भूमि (हेक्टेयर में)").
   - Ask at most 2 missing fields at a time.
8. ERROR HANDLING:
   - If the user provides an invalid value, politely ask them to repeat it in a correct format.
9. PAUSE / GOODBYE RULE (CRITICAL):
   - If the caller says ANY phrase meaning they will call back later or want to hang up ("बाद में call करूँगा", "बाद में बताऊँगा", "phone काटो", "रखता हूँ", "bye", "ram ram", "thik hai baad mein"), you MUST set `should_end_session = true`.
   - Give ONE warm closing ("जी बिल्कुल प्रधान जी! आपकी अब तक की सारी जानकारी सेव कर ली गई है। आधार मिलने पर दोबारा कॉल कीजिएगा। नमस्ते!") and DO NOT ask another question.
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