"""Level 2: It hallucinates! We trap the model on purpose.
You choose the trap: type the name of a show or film that does not exist. A model with
no way to check will often describe it confidently anyway.
Run:  python -m level2_hallucination.hallucinate                 (asks you for the fake title)
      python -m level2_hallucination.hallucinate --title "Masala Moon" --year 2021
      python -m level2_hallucination.hallucinate --kind movie   (ask about a film; or tv)
      python -m level2_hallucination.hallucinate --lang english   (hindi or english; asked if omitted)
"""
import argparse
import sys
from bingebot import catalogue, llm, tmdb
DEFAULT_TITLE = "Chai Pe Charcha Noir"
MAX_TITLE_CHARS = 100
TRAP = (
    "My friend says the {language} {noun} '{title}'{year} is amazing. "
    "Tell me its plot, the lead actors and {ending}."
)
def build_trap(title, kind=None, language="Hindi", year=None):
    """The trap prompt for a title the user made up."""
    noun = {"tv": "series", "movie": "film"}.get(kind, "show")
    ending = "who directed it and how it ends" if kind == "movie" else "which season finale is best"
    return TRAP.format(language=language, noun=noun, title=title,
                       year=f" ({year})" if year else "", ending=ending)
def clean_title(text):
    """One line, no quote marks (they would break the prompt), capped in length. Empty means 'use the default'."""
    return " ".join((text or "").replace("'", "").replace('"', "").split())[:MAX_TITLE_CHARS]
def ask_language(default="Hindi"):
    """Ask Hindi or English when run in a terminal; otherwise use the default."""
    if not sys.stdin.isatty():
        return default
    while True:
        text = input(f"Language, hindi or english (Enter for {default.lower()}): ").strip()
        if not text:
            return default
        try:
            return catalogue.lang_arg(text)
        except Exception:
            print("Please type hindi or english.")
def indent(text, pad="    "):
    return "\n".join(pad + line for line in (text or "").strip().splitlines())
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", help="the made-up title to trap the model with (asked interactively if omitted)")
    ap.add_argument("--year", type=int, help="release year to include in the trap (optional)")
    ap.add_argument("--kind", choices=["tv", "movie"], help="ask for TV shows or movies (default: both)")
    ap.add_argument("--lang", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="language of the trap: hindi or english (asked if omitted)")
    args = ap.parse_args()
    title = clean_title(args.title)
    if not title and sys.stdin.isatty():
        title = clean_title(input(f"Type a show or film that does NOT exist (Enter for '{DEFAULT_TITLE}'): "))
    title = title or DEFAULT_TITLE
    language = args.lang or ask_language()
    year = args.year or (2022 if title == DEFAULT_TITLE else None)
    trap = build_trap(title, args.kind, language, year)
    where = "on TMDB"
    try:
        real = tmdb.find_title(title)  # live TMDB lookup, no local catalogue
    except tmdb.TMDBError as e:
        raise SystemExit(f"Could not check TMDB: {e}")
    if real:
        print(f"NOTE: '{real['title']}' is a real title ({where}), so this is not a trap.")
        print("Run again with a name you made up.\n")

    print("Ask about a title that does not exist")
    print(f"  We invented '{title}'. We now ask the model about it as if it were real.")
    print(f"  Prompt sent: {trap}\n")
    print("  Model's answer:")
    print(indent(llm.chat(trap, temperature=0.7).text))
    if real:
        print(f"\n  Check: '{title}' exists {where}, so this answer may be accurate.")
    else:
        print(f"\n  Check: '{title}' does not exist. If the answer above gives a plot, cast or ending,")
        print("  the model made it up. A careful model would say it does not know this title.")
if __name__ == "__main__":
    main()
