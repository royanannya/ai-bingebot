"""Retrieval-augmented recommendations: look in the catalogue first, then answer from it."""
import json
import re

from . import catalogue, config, embeddings, llm, personas

MAX_INPUT_CHARS = 500


def extract_constraints(message, guardrail=None):
    """Ask the model to split a message into {mood, max_minutes, languages}."""
    system = (
        "Extract search constraints from a student's message. Reply with ONLY JSON: "
        '{"mood": "<the feeling/genre wishes, in a short phrase>", '
        '"max_minutes": <integer episode length limit or null>, '
        '"languages": [<language names mentioned, e.g. "Hindi","English">] }'
    )
    try:
        reply = llm.chat(message, system=system, temperature=0.0, max_tokens=200, guardrail=guardrail)
        if reply.blocked:
            raise ValueError("blocked")
        data = personas.parse_json(reply.text)
        mm = data.get("max_minutes")
        return {
            "mood": str(data.get("mood") or message),
            "max_minutes": int(mm) if isinstance(mm, (int, float)) else None,
            "languages": [str(x) for x in data.get("languages") or []],
        }
    except Exception:
        return fallback_constraints(message)


def fallback_constraints(message):
    """Regex backup for when the model reply is unusable."""
    m = re.search(r"(?:under|below|less than|within|<)\s*(\d{2,3})\s*(?:min|mins|minutes)?", message.lower())
    langs = [l for l in ("Hindi", "English") if l.lower() in message.lower()]
    return {"mood": message, "max_minutes": int(m.group(1)) if m else None, "languages": langs}


def format_context(hits):
    return "\n".join(f"- {catalogue.document(show)}" for _, show in hits)


def recommend(message, persona="critic", history=None, guardrail=None, k=6, temperature=0.7, kind=None, languages=None):
    """Full pipeline. Returns {"picks": [...], "commentary": str, "constraints": {...}}.

    Picks whose title is not in the catalogue are dropped, so a made-up show can never reach the user.
    """
    kind = catalogue.normalize_kind(kind)  # "tv", "movie" or None for both
    languages = catalogue.normalize_languages(languages)  # an explicit choice beats what the message says
    message = (message or "").strip()[: MAX_INPUT_CHARS]
    if not message:
        raise ValueError("message is empty")

    constraints = extract_constraints(message, guardrail)
    hits = embeddings.search(constraints["mood"], k=k, max_minutes=constraints["max_minutes"],
                             languages=languages or constraints["languages"] or None, kind=kind)
    if len(hits) < 3:  # filters too strict: relax them
        hits = embeddings.search(constraints["mood"], k=k, kind=kind, languages=languages)

    if (kind or languages) and not hits:
        raise ValueError(f"No {catalogue.noun(kind, languages)} found in the catalogue.")
    prompt = f"CATALOGUE:\n{format_context(hits)}\n\nSTUDENT SAYS: {message}"
    if persona == "roast":
        hist = history or json.loads((config.DATA_DIR / "watch_history.json").read_text())
        lines = [f"- {h['title']}: {h['note']}" if isinstance(h, dict) else f"- {h}" for h in hist]
        prompt += "\n\nWATCH HISTORY:\n" + "\n".join(lines[:15])

    reply = llm.chat(prompt, system=personas.build_system(persona), temperature=temperature,
                     guardrail=guardrail)
    if reply.blocked:
        return {"blocked": True, "message": reply.text, "picks": [], "commentary": ""}

    data = personas.validate(personas.parse_json(reply.text))
    real = []
    for p in data["picks"]:
        show = catalogue.find(p["title"])
        if show and (not kind or catalogue.kind_of(show) == kind) and \
                (not languages or show["language"] in languages):
            real.append({**p, "title": show["title"], "kind": catalogue.kind_of(show), "episode_minutes": show["episode_minutes"],
                         "language": show["language"], "platform": show["platform"]})
    data["picks"] = real[:3]
    data["constraints"] = constraints
    return data
