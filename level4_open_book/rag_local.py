"""Level 4a: Open-book exam. Retrieve from the catalogue, then answer ONLY from it.

You built retrieval in level 3. Here we paste the retrieved shows into the prompt and
drop any pick that is not in the catalogue.

Run:  python -m level4_open_book.rag_local "exam week, brain fried, light, under 45 mins, Hindi or English"
"""
import argparse
import json

from bingebot import catalogue, rag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("message", nargs="?", default="exam week, brain fried, want something light under 45 mins, Hindi or English")
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both (default: any)")
    args = ap.parse_args()
    print(json.dumps(rag.recommend(args.message, persona="critic", kind=args.kind, languages=args.lang), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
