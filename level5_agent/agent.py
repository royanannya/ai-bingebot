"""Level 5: AI with hands. A Strands agent that can call tools.
The same agent and tools power the deployed API (/recommend in level 8), from bingebot/agent.py.

Every tool calls TMDB live (set TMDB_API_KEY). There is no local catalogue here.

Run:  python -m level5_agent.agent "What's trending in India, and how long is an episode of the top one?"
      python -m level5_agent.agent --kind movie --lang hindi "something light and short"
"""
import argparse

from bingebot import catalogue
# The tools live in bingebot/agent.py so the deployed API runs the same agent.
# Read them there: search_catalogue, where_to_watch, trending_in_india, episode_runtime.
from bingebot.agent import (TOOLS, build_chat_agent as build_agent, episode_runtime,  # noqa: F401
                            search_catalogue, trending_in_india, where_to_watch)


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
