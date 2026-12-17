"""Level 3: Vibe match. Search by meaning with embeddings.

Run:  python -m level3_vibe_match.vibe "sad but hopeful"
      python -m level3_vibe_match.vibe "something light" --max-minutes 30 --lang Hindi
      python -m level3_vibe_match.vibe "feel-good" --kind movie     (--kind tv or movie; default both)
      python -m level3_vibe_match.vibe "sad but hopeful" --keyword   (compare with keyword search)
"""
import argparse

from bingebot import catalogue, config, embeddings, tmdb


def keyword_search(query, k, max_minutes=None, languages=None, kind=None):
    words = set(query.lower().split())
    shows = catalogue.SHOWS
    if config.live_tmdb():  # same live TMDB candidates the embedding search ranks
        shows = tmdb.discover_candidates(languages, max_minutes, pages=config.LIVE_PAGES,
                                         kinds=(kind,) if kind else ("tv", "movie"))
    shows = [s for s in shows if not kind or catalogue.kind_of(s) == kind]
    shows = [s for s in shows if not languages or s["language"] in languages]
    shows = [s for s in shows if not max_minutes or (s.get("episode_minutes") or 0) <= max_minutes]
    scored = []
    for s in shows:
        text = catalogue.document(s).lower()
        scored.append((sum(w in text for w in words), s))
    return sorted(scored, key=lambda r: r[0], reverse=True)[:k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--max-minutes", type=int)
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both")
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--keyword", action="store_true", help="plain keyword matching for comparison")
    args = ap.parse_args()

    if args.keyword:
        results = keyword_search(args.query, args.k, args.max_minutes, args.lang, args.kind)
    else:
        if config.live_tmdb():
            print("(searching TMDB live: Netflix India titles; new titles are embedded and cached)")
        else:
            print("(first run embeds the catalogue and caches it in data/embeddings.json)")
        results = embeddings.search(args.query, k=args.k, max_minutes=args.max_minutes, languages=args.lang, kind=args.kind)
    for score, s in results:
        minutes = f"{s['episode_minutes']} min" if s.get("episode_minutes") else "runtime n/a"
        print(f"{score:.3f}  {s['title']} [{s['language']}, {minutes}]  moods: {s['moods']}")


if __name__ == "__main__":
    main()
