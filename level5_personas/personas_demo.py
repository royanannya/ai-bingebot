"""Level 5: Personality modes with structured JSON output.

Run:  python -m level5_personas.personas_demo --persona aunty "exam week, brain fried, light, under 45 mins"
      python -m level5_personas.personas_demo --persona roast "something to watch tonight"
Personas: critic, aunty, roast
"""
import argparse
import json

from bingebot import catalogue, personas, rag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("message", nargs="?", default="exam week, brain fried, want something light under 45 mins, Hindi or English")
    ap.add_argument("--persona", default="critic", choices=sorted(personas.PERSONAS))
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both (default: any)")
    args = ap.parse_args()
    data = rag.recommend(args.message, persona=args.persona, kind=args.kind, languages=args.lang)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    print("\n--- rendered ---")
    for i, p in enumerate(data["picks"], 1):
        print(f"{i}. {p['title']}: {p['why']}")
    print(f"\n{personas.PERSONAS[args.persona]['label']} says: {data['commentary']}")


if __name__ == "__main__":
    main()
