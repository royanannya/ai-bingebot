"""Level 5: AI with hands. A Strands agent that can call tools.

Every tool calls TMDB live (set TMDB_API_KEY). There is no local catalogue here.

Run:  python -m level5_agent.agent "What's trending in India, and how long is an episode of the top one?"
      python -m level5_agent.agent --kind movie --lang hindi "something light and short"
"""
import argparse

from strands import Agent, tool
from strands.models import BedrockModel

from bingebot import catalogue, config, embeddings, tmdb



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
    return "\n".join(f"{s['title']} ({s['language']}, {s['episode_minutes']} min): {s['synopsis']}" for _, s in hits)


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


SYSTEM = (
    "You are BingeBot for viewers in India. Use your tools to answer. "
    "Never state a streaming platform, runtime or trending claim without calling a tool. "
    "Only recommend shows returned by search_catalogue or trending_in_india."
)


def build_agent():
    model = BedrockModel(model_id=config.MODEL_ID, region_name=config.REGION, temperature=0.3)
    return Agent(model=model, system_prompt=SYSTEM,
                 tools=[search_catalogue, where_to_watch, trending_in_india, episode_runtime])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both (default: any)")
    args = ap.parse_args()
    question = " ".join(args.question) or "Find me something light and Hindi under 30 minutes, and tell me where to watch it."
    if args.kind or args.lang:
        question += f" Only suggest {catalogue.noun(args.kind, args.lang)}."
        if args.kind:
            question += f' Use kind="{args.kind}" in search_catalogue.'
        if args.lang and len(args.lang) == 1:
            question += f' Use language="{args.lang[0]}" in search_catalogue.'
    build_agent()(question)  # Strands streams the answer and tool calls to the terminal
