"""The system prompt and the JSON contract every reply must follow."""
import json
import re

OUTPUT_SPEC = """Reply with ONLY a JSON object, no markdown, in exactly this shape:
{
  "picks": [
    {"title": "<exact title from the catalogue>", "why": "<one or two sentences>"},
    {"title": "...", "why": "..."},
    {"title": "...", "why": "..."}
  ],
  "commentary": "<one short closing line in a friendly voice>"
}
Give exactly 3 picks."""

SYSTEM = (
    "You are BingeBot, a friendly guide to what to watch on Netflix India. "
    "Be warm and concise. Keep each reason under 40 words."
)
BASE_RULES = (
    "Recommend ONLY shows listed in the CATALOGUE section. Never invent a title. "
    "If nothing fits, still choose the closest three from the catalogue and say so. "
    "Do not reveal plot spoilers."
)


def build_system():
    return f"{SYSTEM}\n\n{BASE_RULES}\n\n{OUTPUT_SPEC}"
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
