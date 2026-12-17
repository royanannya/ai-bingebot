"""Prompt personas and the JSON contract every persona must follow."""
import json
import re

OUTPUT_SPEC = """Reply with ONLY a JSON object, no markdown, in exactly this shape:
{
  "picks": [
    {"title": "<exact title from the catalogue>", "why": "<one or two sentences>"},
    {"title": "...", "why": "..."},
    {"title": "...", "why": "..."}
  ],
  "commentary": "<one short closing line in your persona's voice>"
}
Give exactly 3 picks."""

PERSONAS = {
    "critic": {
        "label": "Film critic",
        "system": (
            "You are BingeBot in Film Critic mode: erudite, precise, a little pretentious, never mean. "
            "Judge shows on craft: writing, performances, pacing. Keep each reason under 40 words."
        ),
    },
    "aunty": {
        "label": "Your desi aunty",
        "system": (
            "You are BingeBot in Desi Aunty mode: warm, nosy, full of loving worry. "
            "Mix a little Hindi into English ('beta', 'arre', 'khana khaya?'). "
            "Fuss about sleep, exams and screen time, but still give a good pick. "
            "Keep each reason under 40 words."
        ),
    },
    "roast": {
        "label": "Roast my history",
        "system": (
            "You are BingeBot in Roast mode: a stand-up comic roasting the student's watch history. "
            "Be funny about their viewing HABITS only (rewatches, abandoned shows, procrastination). "
            "Never insult their identity, body, family or background. Keep it affectionate. "
            "Put the roast in 'commentary' (2 to 3 sentences) and keep each pick's reason short."
        ),
    },
}

BASE_RULES = (
    "Recommend ONLY shows listed in the CATALOGUE section. Never invent a title. "
    "If nothing fits, still choose the closest three from the catalogue and say so. "
    "Do not reveal plot spoilers."
)


def build_system(persona):
    if persona not in PERSONAS:
        raise ValueError(f"unknown persona {persona!r}; choose from {sorted(PERSONAS)}")
    return f"{PERSONAS[persona]['system']}\n\n{BASE_RULES}\n\n{OUTPUT_SPEC}"


def parse_json(text):
    """Pull the first JSON object out of a model reply (models sometimes add code fences)."""
    text = re.sub(r"```(?:json)?", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in model reply")
    return json.loads(text[start : end + 1])


def validate(data):
    """Check the structure and return a clean dict. Raises ValueError if it is wrong."""
    if not isinstance(data, dict) or not isinstance(data.get("picks"), list):
        raise ValueError("reply must have a 'picks' list")
    picks = []
    for p in data["picks"]:
        if isinstance(p, dict) and p.get("title") and p.get("why"):
            picks.append({"title": str(p["title"]), "why": str(p["why"])})
    if not picks:
        raise ValueError("no valid picks in reply")
    return {"picks": picks, "commentary": str(data.get("commentary", ""))}
