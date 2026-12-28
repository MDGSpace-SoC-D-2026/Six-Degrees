import os
from typing import Literal, Optional
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

from search import format_snippets, search_connection

load_dotenv()

MODEL_NAME = "gemini-3.5-flash-lite"


class ConnectionVerdict(BaseModel):#Defining the json format gemini must return
    valid: bool = Field(
        description="True ONLY if the snippets prove a direct, real-world interaction matching the claimed relation_type."
    )
    relation_type: Literal["FAMILY", "WORKED_TOGETHER", "MENTOR_TEAM_OPPONENT", "EVENT"]
    context: Optional[str] = Field(
        default=None,
        description="Single most prominent event/work/team/relationship (under 5 words). Null if invalid."
    )
    proof: str = Field(
        description="One concise sentence explaining why the connection is valid or why it failed based strictly on the snippets."
    )
    source_link: Optional[str] = Field(
        default=None,
        description="URL of the best supporting snippet. Null if invalid."
    )
    confidence: float = Field(
        description="Confidence score between 0.0 and 1.0."
    )


SYSTEM_INSTRUCTION = """You are the strict verification judge for the game Degrees of Separation (DOS).
Given two people, a claimed relation_type, and web search snippets, decide if the snippets prove a DIRECT, two-way, real-world interaction matching the claimed relation_type.

Allowed relation types:
- FAMILY: Blood relatives, spouses, adopted family, or in-laws.
- WORKED_TOGETHER: Co-starred, co-authored, co-wrote, co-founded, directed/produced together, or worked in the same organization during the same period.
- MENTOR_TEAM_OPPONENT: Direct mentor/mentee, advisor/student, coach/athlete, teammates (sports/band/crew), or direct opponents/rivals in an official match or debate.
- EVENT: Documented direct interaction at a notable event, meeting, conference, red carpet, or photograph together.

Rules:
1. Rely ONLY on the provided search snippets. Do not use outside knowledge to approve an unsupported claim.
2. Reject one-sided influence/inspiration, attending the same massive event without documented interaction, or playing someone in a biopic.
3. Reject if the snippets show a real connection, but of a DIFFERENT relation_type than the one claimed.
4. If valid, extract a concise `context` (pick the single most prominent event/work/team/relationship, under 5 words) and the best `source_link` from the snippets."""


def evaluate_connection(
    person_a: str,
    person_b: str,
    relation_type: str,
    snippets_text: str,
) -> ConnectionVerdict:
    """Evaluate search snippets with Gemini Flash-Lite and return a validated verdict."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set. Add it to your .env file.")

    client = genai.Client(api_key=api_key)

    prompt = (
        f"Person A: {person_a}\n"
        f"Person B: {person_b}\n"
        f"Claimed relation_type: {relation_type}\n\n"
        f"Search snippets:\n{snippets_text}"
    )

    #Passing everything to Gemini API
    interaction = client.interactions.create(
        model=MODEL_NAME,
        system_instruction=SYSTEM_INSTRUCTION,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": ConnectionVerdict.model_json_schema(),
        },
        generation_config={
            "temperature": 0.0,
        },
    )

    return ConnectionVerdict.model_validate_json(interaction.output_text)


if __name__ == "__main__":
    a, b, r_type = "Albert Einstein", "Marie Curie", "EVENT"
    results = search_connection(a, b, r_type)
    snippets = format_snippets(results)
    verdict = evaluate_connection(a, b, r_type, snippets)
    print(verdict.model_dump_json(indent=2))#printing the json
