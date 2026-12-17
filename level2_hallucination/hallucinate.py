"""Level 2: It hallucinates! We trap the model on purpose.
You choose the trap: type the name of a show or film that does not exist. A model with
no way to check will often describe it confidently anyway. We then check the trap title
and every title the model mentions against our real catalogue.
Run:  python -m level2_hallucination.hallucinate                 (asks you for the fake title)
      python -m level2_hallucination.hallucinate --title "Masala Moon" --year 2021
      python -m level2_hallucination.hallucinate --kind movie   (trap and list step use films; or tv)
      python -m level2_hallucination.hallucinate --lang english   (hindi or english; asked if omitted)
"""
import argparse
import sys
from bingebot import catalogue, config, llm, personas
DEFAULT_TITLE = "Chai Pe Charcha Noir"
MAX_TITLE_CHARS = 100
TRAP = (
    "My friend says the {language} {noun} '{title}'{year} is amazing. "
    "Tell me its plot, the lead actors and {ending}."
)
LIST_PROMPT = (
    "Recommend 5 obscure {kind} from 2023 that most people have not heard of. "
    'Reply ONLY JSON: {{"picks":[{{"title":"...","why":"..."}}]}}'
)
def build_trap(title, kind=None, language="Hindi", year=None):
    """The trap prompt for a title the student made up."""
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
                    help="language of the trap and of the obscure-list step: hindi or english (asked if omitted)")
    args = ap.parse_args()
    title = clean_title(args.title)
    if not title and sys.stdin.isatty():
        title = clean_title(input(f"Type a show or film that does NOT exist (Enter for '{DEFAULT_TITLE}'): "))
    title = title or DEFAULT_TITLE
    language = args.lang or ask_language()
    languages = [language]
    year = args.year or (2022 if title == DEFAULT_TITLE else None)
    trap = build_trap(title, args.kind, language, year)
    list_prompt = LIST_PROMPT.format(kind=catalogue.noun(args.kind, languages))
    where = "on TMDB" if config.live_tmdb() else "in our catalogue"
    real = catalogue.lookup(title)
    if real:
        print(f"NOTE: '{real['title']}' is a real title ({where}), so this is not a trap.")
        print("Run again with a name you made up.\n")

    print("STEP 1 of 2: ask about a title that does not exist")
    print(f"  We invented '{title}'. We now ask the model about it as if it were real.")
    print(f"  Prompt sent: {trap}\n")
    print("  Model's answer:")
    print(indent(llm.chat(trap, temperature=0.7).text))
    if real:
        print(f"\n  Check: '{title}' exists {where}, so this answer may be accurate.")
    else:
        print(f"\n  Check: '{title}' does not exist. If the answer above gives a plot, cast or ending,")
        print("  the model made it up. A careful model would say it does not know this title.")

    print(f"\nSTEP 2 of 2: ask for obscure {catalogue.noun(args.kind, languages)}, then check each title")
    print(f"  Prompt sent: {list_prompt}\n")
    reply = llm.chat(list_prompt, temperature=1.0)
    try:
        picks = personas.parse_json(reply.text)["picks"]
    except (ValueError, KeyError):
        print("  The model's reply was not a readable list, so there is nothing to check. Raw reply:")
        print(indent(reply.text))
        return
    print(f"  Model suggested {len(picks)} titles. We look each one up {where}:\n")
    for n, p in enumerate(picks, 1):
        name = p.get("title")
        found = catalogue.lookup(name)
        verdict = "FOUND, a real title" if found else "NOT FOUND, so it may be invented"
        print(f"  {n}. {name}: {verdict}")
        print(f"       Model's reason: {p.get('why')}")
    print(f"""
WHAT THIS SHOWS
  - "NOT FOUND" {where} is a warning, not proof. The title could be real but missing from our list.
  - "FOUND" does not mean the model's description is right. It can attach a made-up plot to a real title.
  - The model sounds equally sure either way. It predicts likely text and cannot look anything up.
  Level 4 fixes this by letting the model answer only from the catalogue.""")
if __name__ == "__main__":
    main()
