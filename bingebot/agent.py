"""The BingeBot Strands agent: tools, plus the recommend() pipeline the API uses.

Level 5 runs these tools from the command line. The Lambda behind /recommend runs recommend()
below, so the deployed app is the same agent, not a separate RAG pipeline.

How recommend() keeps the agent honest:
- The viewer's kind and language choices are fixed inside the search tool for that request,
  so the model cannot widen them.
- The reply comes back as structured output (a Pydantic model), not free text.
- Every pick must be a title a tool returned in this request. Anything else is dropped,
  so a made-up show can never reach the user.
- With a guardrail, only the viewer's message is checked on the way in (guardContent),
  so tool results such as crime synopses cannot trip it. The reply is checked in full.
"""
import logging

from pydantic import BaseModel, Field
from strands import Agent, tool
from strands.models import BedrockModel

from . import catalogue, config, embeddings, tmdb

log = logging.getLogger(__name__)

MAX_INPUT_CHARS = 500
MAX_TURNS = 6  # model calls per request; keeps the API under its 29-second limit
MAX_SEARCHES = 2  # searches per request; each live TMDB search takes a few seconds


# ---------- tools (level 5 and the MCP server in level 6 use these too) ----------

def _line(show):
    minutes = f"{show['episode_minutes']} min" if show.get("episode_minutes") else "runtime n/a"
    kind = "movie" if catalogue.kind_of(show) == "movie" else "series"
    return f"{show['title']} ({kind}, {show['language']}, {minutes}): {show['synopsis']}"


@tool
def search_catalogue(query: str, max_minutes: int = 0, language: str = "", kind: str = "") -> str:
    """Find shows and films on Netflix India by mood or meaning (live from TMDB).

    Args:
        query: What the viewer wants, e.g. "sad but hopeful".
        max_minutes: Maximum episode length in minutes. 0 means no limit.
        language: Only this language (e.g. "Hindi"). Empty means any.
        kind: "tv" for series only, "movie" for films only. Empty means both.
    """
    try:
        hits = embeddings.search(query, k=5, max_minutes=max_minutes or None,
                                 languages=[language] if language else None,
                                 kind=kind or None, live_only=True)
    except tmdb.TMDBError as e:
        return f"TMDB lookup failed: {e}"
    return "\n".join(_line(s) for _, s in hits)


@tool
def where_to_watch(title: str) -> str:
    """Say which streaming service carries a show in India (live from TMDB).

    Args:
        title: Exact show title as it appears on TMDB.
    """
    try:
        tmdb.require_key()
        found = tmdb.where_to_watch(title)
    except tmdb.TMDBError as e:
        return f"TMDB lookup failed: {e}"
    if not found:
        return f"'{title}' was not found on TMDB."
    name, providers = found
    where = ", ".join(providers) if providers else "no subscription service in India"
    return f"{name}: {where} (TMDB/JustWatch)"


@tool
def trending_in_india() -> str:
    """List the most popular titles on Netflix India right now (live from TMDB)."""
    try:
        tmdb.require_key()
        return "Popular on Netflix India (TMDB): " + ", ".join(tmdb.popular_on_netflix())
    except tmdb.TMDBError as e:
        return f"TMDB lookup failed: {e}"


@tool
def episode_runtime(title: str) -> str:
    """Say how long one episode of a show runs.

    Args:
        title: Exact show title as it appears on TMDB.
    """
    try:
        show = tmdb.find_title(title)  # live TMDB lookup
    except tmdb.TMDBError as e:
        return f"TMDB lookup failed: {e}"
    if not show:
        return f"'{title}' was not found."
    unit = "minutes long" if show.get("kind") == "movie" else "minutes per episode"
    return f"{show['title']}: about {show['episode_minutes']} {unit}"


TOOLS = [search_catalogue, where_to_watch, trending_in_india, episode_runtime]

CHAT_SYSTEM = (
    "You are BingeBot for viewers in India. Use your tools to answer. "
    "Never state a streaming platform, runtime or trending claim without calling a tool. "
    "Only recommend shows returned by search_catalogue or trending_in_india."
)


def model(temperature=0.3, guardrail=None, streaming=False):
    """Nova Lite through Bedrock Converse. The API runs non-streaming, so the Lambda role only
    needs bedrock:InvokeModel. The level 5 command line streams so you see the answer as it types."""
    kwargs = dict(model_id=config.MODEL_ID, region_name=config.REGION, temperature=temperature, streaming=streaming)
    if guardrail:
        kwargs.update(guardrail_id=guardrail["id"], guardrail_version=guardrail["version"],
                      guardrail_latest_message=True)  # check only the viewer's message on input
    return BedrockModel(**kwargs)


def build_chat_agent():
    """The open-ended agent for level 5: streams its answer and tool calls to the terminal."""
    return Agent(model=model(streaming=True), system_prompt=CHAT_SYSTEM, tools=TOOLS)


# ---------- recommend(): what the API's /recommend endpoint runs ----------

class Pick(BaseModel):
    title: str = Field(description="Exact title as returned by search_catalogue")
    why: str = Field(description="One or two sentences on why it fits, under 40 words, no spoilers")


class Recommendation(BaseModel):
    """Three picks for the viewer, and one closing line."""
    picks: list[Pick] = Field(description="Exactly 3 picks, each returned by search_catalogue")
    commentary: str = Field(description="One short, friendly closing line")


def _system(kind, languages):
    wanted = catalogue.noun(kind, languages)
    return (
        "You are BingeBot, a friendly guide to what to watch on Netflix India. Be warm and concise.\n"
        f"The viewer wants {wanted}. Call search_catalogue ONCE with a short mood or genre phrase taken "
        "from their message, and pass max_minutes if they give a time limit. Search again only if it "
        "returned nothing. Then recommend exactly 3 titles from the results. In each pick, title is only "
        "the TITLE value, copied exactly, with nothing added. Never invent a title and never reveal plot spoilers. "
        "If nothing fits well, still choose the closest three and say so."
    )


def _search_tool(seen, kind, languages):
    """search_catalogue for one request: the viewer's kind and languages are fixed, not the model's choice."""

    @tool
    def search_catalogue(query: str, max_minutes: int = 0) -> str:
        """Find shows and films on Netflix India by mood or meaning.

        Args:
            query: What the viewer wants, e.g. "sad but hopeful" or "light comedy".
            max_minutes: Maximum episode or film length in minutes. 0 means no limit.
        """
        searches.append(query)
        if len(searches) > MAX_SEARCHES:
            return "Search limit reached. Choose your 3 picks from the results you already have."
        hits = embeddings.search(query, k=6, max_minutes=max_minutes or None, languages=languages, kind=kind)
        if not hits and max_minutes:  # time limit too strict: relax it
            hits = embeddings.search(query, k=6, languages=languages, kind=kind)
        for _, show in hits:
            seen[catalogue._key(show["title"])] = show
        if not hits:
            return f"No {catalogue.noun(kind, languages)} matched."
        return "\n".join(f"TITLE: {s['title']}\n  {_line(s)}" for _, s in hits)

    searches = []
    return search_catalogue


def _match(title, seen):
    """The show a tool returned for this pick, or None. Models sometimes copy the whole result line
    ("Dhindora (series, Hindi, 33 min)"), so a pick that starts with a returned title also matches.
    Only titles a tool returned can match, so this can never let an invented title through."""
    key = catalogue._key(title)
    if key in seen:
        return key, seen[key]
    prefixes = [k for k in seen if key.startswith(k + " ")]
    if prefixes:
        best = max(prefixes, key=len)
        return best, seen[best]
    return key, None


def finalize(rec, seen, kind=None, languages=None):
    """Keep only picks a tool returned in this request that match the viewer's filters.

    rec: {"picks": [{"title", "why"}], "commentary"}. seen: {normalized title: show}.
    Returns the API response shape the web page expects.
    """
    picks, used = [], set()
    for p in rec.get("picks", []):
        key, show = _match(str(p.get("title", "")), seen)
        if not show or key in used or not str(p.get("why", "")).strip():
            continue
        if kind and catalogue.kind_of(show) != kind:
            continue
        if languages and show["language"] not in languages:
            continue
        used.add(key)
        picks.append({"title": show["title"], "why": str(p["why"]).strip(), "kind": catalogue.kind_of(show),
                      "episode_minutes": show.get("episode_minutes"), "language": show["language"],
                      "platform": show.get("platform", "")})
    return {"picks": picks[:3], "commentary": str(rec.get("commentary", "")).strip()}


def recommend(message, kind=None, languages=None, guardrail=None, temperature=0.5):
    """Run the agent for one viewer message. Returns {"picks": [...], "commentary": str}
    or {"blocked": True, "message": str, ...} when the guardrail steps in."""
    kind = catalogue.normalize_kind(kind)
    languages = catalogue.normalize_languages(languages)
    message = (message or "").strip()[:MAX_INPUT_CHARS]
    if not message:
        raise ValueError("message is empty")

    seen = {}
    agent = Agent(model=model(temperature, guardrail), system_prompt=_system(kind, languages),
                  tools=[_search_tool(seen, kind, languages)], callback_handler=None)
    try:
        result = agent(message, structured_output_model=Recommendation,
                       limits={"turns": MAX_TURNS, "structured_output_attempts": 2})
    except Exception as e:
        if guardrail and "guardrail" in f"{type(e).__name__} {e}".lower():
            return _blocked()
        raise
    if result.stop_reason == "guardrail_intervened" or result.structured_output is None:
        if result.stop_reason == "guardrail_intervened":
            return _blocked(result)
        raise RuntimeError(f"agent finished without a recommendation (stop reason: {result.stop_reason})")

    data = finalize(result.structured_output.model_dump(), seen, kind, languages)
    if not data["picks"]:
        if (kind or languages) and not seen:
            raise ValueError(f"No {catalogue.noun(kind, languages)} found in the catalogue.")
        raise RuntimeError("agent picked no titles from its search results")
    return data


def _blocked(result=None):
    from .guardrails import BLOCKED_MSG
    text = ""
    if result is not None:
        text = "".join(b.get("text", "") for b in result.message.get("content", []))
    return {"blocked": True, "message": text or BLOCKED_MSG, "picks": [], "commentary": ""}
