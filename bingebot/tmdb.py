"""TMDB client: live lookups of what is on Netflix in India, plus an optional offline snapshot.

Needs a free TMDB key in the TMDB_API_KEY environment variable. Either the v3 API key or the
v4 "API Read Access Token" works. Streaming availability data comes from JustWatch via TMDB,
so show "Data from TMDB / JustWatch" wherever you display it.

With TMDB_API_KEY set, every search asks TMDB live (see bingebot.embeddings.live_search).
Optional snapshot, used only when TMDB is unreachable or no key is set:
    python -m bingebot.tmdb --pages 3     (writes data/netflix_catalogue.json)
"""
import argparse
import http.client
import json
import os
import re
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from . import config

_HOST = "api.themoviedb.org"
_RETRIES = 8
_WORKERS = 6
_local = threading.local()  # one kept-alive connection per thread
NETFLIX_PROVIDER_ID = 8
OUT_FILE = config.DATA_DIR / "netflix_catalogue.json"
_LANG_NAMES = {"en": "English", "hi": "Hindi", "ta": "Tamil", "te": "Telugu", "ml": "Malayalam", "kn": "Kannada",
               "bn": "Bengali", "mr": "Marathi", "pa": "Punjabi", "ko": "Korean", "ja": "Japanese",
               "es": "Spanish", "fr": "French", "de": "German", "it": "Italian", "pt": "Portuguese",
               "sv": "Swedish", "da": "Danish", "no": "Norwegian", "nl": "Dutch", "pl": "Polish",
               "tr": "Turkish", "ru": "Russian", "ar": "Arabic", "th": "Thai", "id": "Indonesian",
               "tl": "Tagalog", "zh": "Chinese", "cn": "Cantonese", "ur": "Urdu", "gu": "Gujarati"}
_LANG_CODES = {name.lower(): code for code, name in _LANG_NAMES.items()}
_genre_names = {}
_runtime_cache = None
RUNTIME_CACHE_FILE = config.DATA_DIR / "tmdb_runtimes.json"


class TMDBError(RuntimeError):
    pass


def available():
    return bool(os.environ.get("TMDB_API_KEY"))


def _get(path, **params):
    key = os.environ.get("TMDB_API_KEY")
    if not key:
        raise TMDBError("Set TMDB_API_KEY (free key from themoviedb.org, Settings > API).")
    # TMDB's edge resets connections that use Python's default User-Agent, so send our own.
    headers = {"accept": "application/json", "User-Agent": "BingeBot/1.0"}
    if "." in key:  # v4 read access token is a JWT
        headers["Authorization"] = f"Bearer {key}"
    else:
        params["api_key"] = key
    url = f"/3{path}?{urllib.parse.urlencode(params)}"
    # Kept-alive connections: some networks reset many fresh TLS handshakes to TMDB,
    # so reusing a connection avoids most failures. Retries cover the rest.
    for attempt in range(_RETRIES):
        try:
            conn = getattr(_local, "conn", None)
            if conn is None:
                conn = _local.conn = http.client.HTTPSConnection(_HOST, timeout=15)
            conn.request("GET", url, headers=headers)
            resp = conn.getresponse()
            body = resp.read()
        except (OSError, http.client.HTTPException) as e:
            _close()
            if attempt < _RETRIES - 1:
                time.sleep(min(0.3 * (attempt + 1), 2))  # resets are instant, so retry quickly
                continue
            raise TMDBError(f"Could not reach TMDB after {_RETRIES} tries: {e}") from e
        if resp.status == 429 and attempt < _RETRIES - 1:
            time.sleep(min(1 + attempt, 4))
            continue
        if resp.status != 200:
            raise TMDBError(f"TMDB returned HTTP {resp.status} for {path}")
        return json.loads(body)


def _close():
    conn = getattr(_local, "conn", None)
    if conn is not None:
        conn.close()
    _local.conn = None


def _parallel(fn, items):
    items = list(items)
    if len(items) <= 1:
        return [fn(i) for i in items]
    with ThreadPoolExecutor(max_workers=min(_WORKERS, len(items))) as pool:
        return list(pool.map(fn, items))


def _language(code, spoken=None):
    by_code = {l.get("iso_639_1"): l.get("english_name") for l in spoken or []}
    return _LANG_NAMES.get(code) or by_code.get(code) or (code or "").upper()


def _runtime(kind, d):
    if kind == "tv":
        runs = d.get("episode_run_time") or []
        return runs[0] if runs else (d.get("last_episode_to_air") or {}).get("runtime")
    return d.get("runtime")


def _genres(kind):
    if kind not in _genre_names:
        data = _get(f"/genre/{kind}/list", language="en-US")
        _genre_names[kind] = {g["id"]: g["name"].lower() for g in data.get("genres", [])}
    return _genre_names[kind]


def _row(kind, d, genres, minutes, platform="Netflix"):
    """A catalogue row, or None when TMDB lacks a field (we never invent them)."""
    title = d.get("name") or d.get("title")
    date = d.get("first_air_date") or d.get("release_date") or ""
    synopsis = (d.get("overview") or "").strip()
    language = _language(d.get("original_language") or "", d.get("spoken_languages"))
    if not (title and synopsis and len(date) >= 4 and language and genres):
        return None
    return {
        "title": title, "language": language, "year": int(date[:4]),
        "episode_minutes": int(minutes) if minutes else None,
        "genres": genres,
        "moods": genres,  # TMDB has no mood tags. The synopsis carries the vibe for embeddings.
        "platform": platform, "synopsis": synopsis, "kind": kind, "tmdb_id": d["id"],
    }


def _details(kind, tmdb_id, platform="Netflix"):
    d = _get(f"/{kind}/{tmdb_id}", language="en-US")
    genres = ", ".join(g["name"].lower() for g in d.get("genres", []))
    row = _row(kind, d, genres, _runtime(kind, d), platform)
    return row if row and row["episode_minutes"] else None


# ---------- live search ----------

def discover_candidates(languages=None, max_minutes=None, region="IN", pages=1, kinds=("tv", "movie")):
    """Popular Netflix titles in `region` in the given languages, straight from TMDB.
    Rows have episode_minutes=None until add_runtimes() fills it in (discover results lack runtime).
    max_minutes is passed to TMDB as a rough pre-filter only; TMDB applies it loosely, and
    live search does not use it. Check real runtimes after add_runtimes().
    """
    codes = [_LANG_CODES[l.lower()] for l in languages or [] if l.lower() in _LANG_CODES] or [None]
    for kind in kinds:
        _genres(kind)  # warm the genre map before threads use it
    jobs = [(kind, code, page) for kind in kinds for code in codes for page in range(1, pages + 1)]

    def run(job):
        kind, code, page = job
        params = dict(watch_region=region, with_watch_providers=NETFLIX_PROVIDER_ID,
                      with_watch_monetization_types="flatrate", sort_by="popularity.desc",
                      page=page, language="en-US")
        if code:
            params["with_original_language"] = code
        if max_minutes:
            params["with_runtime.lte"] = int(max_minutes)
        return kind, _get(f"/discover/{kind}", **params).get("results", [])

    rows, seen = [], set()
    for kind, results in _parallel(run, jobs):
        names = _genres(kind)
        for r in results:
            genres = ", ".join(n for n in (names.get(g) for g in r.get("genre_ids", [])) if n)
            row = _row(kind, r, genres, None)
            if row and row["title"].lower() not in seen:
                seen.add(row["title"].lower())
                rows.append(row)
    return rows


def _runtimes():
    global _runtime_cache
    if _runtime_cache is None:
        try:
            _runtime_cache = json.loads(RUNTIME_CACHE_FILE.read_text())
        except (OSError, ValueError):
            _runtime_cache = {}
    return _runtime_cache


def add_runtimes(rows):
    """Fill episode_minutes from TMDB details. Rows TMDB has no runtime for are dropped.
    Runtimes rarely change, so they are cached in memory and in data/tmdb_runtimes.json.
    """
    cache = _runtimes()

    def fill(row):
        key = f"{row['kind']}:{row['tmdb_id']}"
        if key not in cache:
            d = _get(f"/{row['kind']}/{row['tmdb_id']}", language="en-US")
            cache[key] = int(_runtime(row["kind"], d) or 0)
        return {**row, "episode_minutes": cache[key]} if cache[key] else None

    before = len(cache)
    out = [r for r in _parallel(fill, rows) if r]
    if len(cache) != before:
        try:
            RUNTIME_CACHE_FILE.write_text(json.dumps(cache))
        except OSError:  # read-only filesystem (e.g. Lambda): the memory cache still works
            pass
    return out


def _search(title):
    return [r for r in _get("/search/multi", query=title, language="en-US").get("results", [])
            if r.get("media_type") in ("tv", "movie")]


def search(query, kind=None, limit=5):
    """Plain TMDB title search. Returns a list of dicts: title, kind, year, language, rating, overview."""
    path = {"tv": "/search/tv", "movie": "/search/movie"}.get(kind)
    if path:
        results = [{**r, "media_type": kind} for r in _get(path, query=query, language="en-US").get("results", [])]
    else:
        results = _search(query)
    return [{"title": r.get("name") or r.get("title"), "kind": r["media_type"],
             "year": (r.get("first_air_date") or r.get("release_date") or "")[:4],
             "language": _language(r.get("original_language") or ""), "rating": round(r.get("vote_average") or 0, 1),
             "overview": (r.get("overview") or "").strip()} for r in results[:limit]]
def _providers(kind, tmdb_id, region):
    data = _get(f"/{kind}/{tmdb_id}/watch/providers").get("results", {}).get(region, {})
    return [p["provider_name"] for p in data.get("flatrate", [])]


def lookup_title(title, normalize, region="IN"):
    """Full row for the TMDB title whose name matches `title` exactly (after `normalize`), else None.
    `platform` lists the subscription services carrying it in `region`.
    """
    want = normalize(title)
    for r in _search(title)[:5]:
        if normalize(r.get("name") or r.get("title") or "") == want:
            kind = r["media_type"]
            names = _providers(kind, r["id"], region)
            return _details(kind, r["id"], ", ".join(names) or f"not on a subscription service in {region}")
    return None


def _norm(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower().replace("'", "")).strip()
def require_key():
    """Raise TMDBError with a clear message when no TMDB key is set (live-only levels call this)."""
    if not available():
        raise TMDBError("Set TMDB_API_KEY (free key from themoviedb.org, Settings > API). This level reads TMDB live.")
def find_title(title, region="IN"):
    """Live exact-title lookup on TMDB (case and punctuation ignored). Returns the full row or None."""
    require_key()
    if not (title or "").strip():
        return None
    return lookup_title(title, _norm, region)
def popular_on_netflix(region="IN", limit=5):
    """Titles currently most popular on Netflix in `region` (TMDB popularity, not a viewing chart)."""
    out = []
    for kind in ("tv", "movie"):
        data = _get(f"/discover/{kind}", watch_region=region, with_watch_providers=NETFLIX_PROVIDER_ID,
                    with_watch_monetization_types="flatrate", sort_by="popularity.desc", language="en-US")
        for r in data.get("results", [])[:limit]:
            out.append((r.get("popularity", 0), r.get("name") or r.get("title")))
    out.sort(reverse=True)
    return [t for _, t in out[:limit]]


def where_to_watch(title, region="IN"):
    """Return (matched_title, [provider names]) for the best TMDB match, or None when not found."""
    hits = _search(title)
    if not hits:
        return None
    top = hits[0]
    return top.get("name") or top.get("title"), _providers(top["media_type"], top["id"], region)


# ---------- offline snapshot ----------

def fetch_catalogue(region="IN", pages=3, kinds=("tv", "movie")):
    rows = discover_candidates(None, None, region, pages, kinds)
    return add_runtimes(rows)


def main():
    ap = argparse.ArgumentParser(description="Save a snapshot of the Netflix catalogue from TMDB (offline fallback).")
    ap.add_argument("--region", default="IN", help="ISO country code (default IN)")
    ap.add_argument("--pages", type=int, default=3, help="20 titles per page, per kind (default 3)")
    ap.add_argument("--kinds", default="tv,movie", help="comma list of: tv, movie")
    args = ap.parse_args()
    try:
        shows = fetch_catalogue(args.region, args.pages, tuple(args.kinds.split(",")))
    except TMDBError as e:
        raise SystemExit(f"Sync failed: {e}")
    if not shows:
        raise SystemExit("TMDB returned no usable titles. Nothing written; the old catalogue is kept.")
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(shows, indent=1, ensure_ascii=False))
    print(f"Wrote {len(shows)} titles to {OUT_FILE}")


if __name__ == "__main__":
    main()
