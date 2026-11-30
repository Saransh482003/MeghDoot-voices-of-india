import os
import json
from pathlib import Path
from pydantic import BaseModel, Field
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=os.getenv("OPENROUTER_API_KEY"),
)

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"

class RouterDecision(BaseModel):
    schema_id: str | None = Field(
        default=None,
        description="Matched schema `id` from available schemas, or null if the user is just browsing/asking what schemes exist.",
    )
    reply_if_unmatched: str = Field(
        default="",
        description="If schema_id is null, a warm reply in the user's language listing the available schemes and asking which one they want.",
    )

def load_all_schemas() -> dict[str, dict]:
    schemas = {}
    for path in SCHEMAS_DIR.glob("*.json"):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            schemas[data["id"]] = data
    return schemas

def route_to_schema(transcript: str, language_code: str, schemas: dict[str, dict]) -> RouterDecision:
    catalog = [
        {"id": s["id"], "title": s["title"], "domain": s["domain"]} 
        for s in schemas.values()
    ]
    system_prompt = f"""
You are Kavya, a warm female Indian voice assistant.
Available forms: {json.dumps(catalog, ensure_ascii=False)}
User's language: {language_code}

Match the user's request to ONE `schema_id` if they clearly named or implied a scheme or college form.
If they are just asking what schemes exist or haven't picked one yet, set `schema_id = null` and write a short, friendly spoken reply in `{language_code}` (feminine self-reference, gender-neutral user address, no English acronyms) listing the options and asking which one they'd like to start.
"""
    response = client.chat.completions.parse(
        model=os.getenv("OPENROUTER_MODEL"),
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": transcript},
        ],
        response_format=RouterDecision,
        temperature=0.0,
    )
    return response.choices[0].message.parsed