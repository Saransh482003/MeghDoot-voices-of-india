from pydantic import BaseModel, Field

class ExtractedFact(BaseModel):
    key: str = Field(description="Exact canonical key from the form schema, e.g. agri.land_hectares")
    value: str | int | float | bool = Field(
        description="Normalized typed value (e.g. 'ek lakh assi hazaar' -> 180000, 'dedh hectare' -> 1.5). "
        "Canonical value in PURE ENGLISH LATIN ASCII ONLY (never Devanagari or regional script). "
        "Transliterate names/places (e.g. 'रतन सिंह चौहान' -> 'Ratan Singh Chauhan', "
        "'राजस्थान' -> 'Rajasthan', 'उदयपुर' -> 'Udaipur') and translate categories/occupations "
        "(e.g. 'खेती' -> 'Farmer', 'छात्र' -> 'Student')."
    )

class FamilyMention(BaseModel):
    relation: str = Field(description="e.g. FATHER, MOTHER, SPOUSE")
    name: str | None = Field(default=None, description="Relative's name if mentioned")
    phone: str | None = Field(default=None, description="Relative's phone number if mentioned")

class ExtractionResult(BaseModel):
    extracted_facts: list[ExtractedFact] = Field(default_factory=list)
    family_mentions: list[FamilyMention] = Field(default_factory=list)
    user_confirmed_submit: bool = Field(
        default=False,
        description="Set True ONLY if all required fields are already filled and the user explicitly confirms submitting the form."
    )
    should_end_session: bool = Field(
        default=False,
        description="Set True if the user says goodbye, wants to continue later, or cannot provide a required document right now."
    )
    reply_to_user: str = Field(
        description="Short, natural reply in the user's detected language confirming saved fields and asking for 1-2 remaining missing fields."
    )