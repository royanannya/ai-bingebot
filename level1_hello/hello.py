"""Level 1: Hello BingeBot. A prompt, a system prompt and a temperature knob.

Run:  python -m level1_hello.hello "exam week, brain fried, want something light under 45 mins"
      --kind movie   (or tv; default is both)
      --lang hindi   (or english; repeat for both; default is any)
Try:  --temperature 0.0  versus  --temperature 1.0  and run the same prompt 3 times.
"""
import argparse

from bingebot import catalogue, llm

SYSTEM = (
    "You are BingeBot, a friendly assistant for college students in India. "
    "Suggest exactly three {kind} for the mood they describe. "
    "For each, give the title and a one-sentence reason. Keep it short and casual."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mood", nargs="?", default="exam week, brain fried, want something light under 45 mins, Hindi or English")
    ap.add_argument("--temperature", type=float, default=0.7, help="0 = predictable, 1 = adventurous")
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both (default: any)")
    ap.add_argument("--system", default=None, help="Replace the system prompt to change the personality")
    args = ap.parse_args()
    system = args.system or SYSTEM.format(kind=catalogue.noun(args.kind, args.lang))
    print(llm.chat(args.mood, system=system, temperature=args.temperature).text)


if __name__ == "__main__":
    main()
