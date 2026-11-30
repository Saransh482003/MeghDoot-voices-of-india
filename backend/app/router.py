import os
import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

_client: OpenAI | None = None
SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"


class RouteResult(BaseModel):
    schema_id: Optional[str] = None
    reply_if_unmatched: str = ""


def get_llm_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is not set.")
        _client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    return _client


def load_all_schemas() -> dict[str, dict]:
    schemas = {}
    for path in sorted(SCHEMAS_DIR.glob("*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            schemas[data["id"]] = data
    return schemas


def route_to_schema(transcript: str, language_code: str, schemas: dict) -> RouteResult:
    catalog = [
        {"id": s["id"], "title": s["title"], "authority": s.get("authority", "")}
        for s in schemas.values()
    ]

    prompt = f"""
You are Kavya, a polite female Indian voice assistant routing a caller to the right form.
Caller's detected language: {language_code}
Available forms:
{json.dumps(catalog, ensure_ascii=False)}

Rules:
- If the caller mentions a scheme, scholarship, or university admission matching one of the forms above, return its exact `schema_id` and leave `reply_if_unmatched` empty.
- If unclear or unmatched, set `schema_id` to null and write a short, warm 1-2 sentence spoken reply in {language_code} (native script, no hyphens/brackets, gender-neutral polite address) listing the available options and asking which one they want.
""".strip()

    client = get_llm_client()
    response = client.chat.completions.parse(
        model=os.getenv("OPENROUTER_MODEL", "google/gemini-2.5-flash"),
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": transcript},
        ],
        response_format=RouteResult,
        temperature=0.0,
    )
    return response.choices[0].message.parsed