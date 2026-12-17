"""Embeddings and semantic search, in plain Python so anyone can read every line."""
import json
import logging
import math
from concurrent.futures import ThreadPoolExecutor

import boto3

from . import catalogue, config

log = logging.getLogger(__name__)
_rt = None
_live_cache = None
CACHE_FILE = config.DATA_DIR / "embeddings.json"
LIVE_CACHE_FILE = config.DATA_DIR / "live_embeddings.json"
MAX_RUNTIME_CHECKS = 30  # cap on TMDB detail calls per live search


def embed(text):
    """Turn text into a vector with Amazon Titan Text Embeddings V2."""
    global _rt
    if _rt is None:
        _rt = boto3.client("bedrock-runtime", region_name=config.REGION)
    body = json.dumps({"inputText": text, "dimensions": config.EMBED_DIMENSIONS, "normalize": True})
    resp = _rt.invoke_model(modelId=config.EMBED_MODEL_ID, body=body)
    return json.loads(resp["body"].read())["embedding"]


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def build_index(embedder=embed, cache_file=CACHE_FILE, force=False):
    """Return {title: vector}. Uses a cache file so we only pay for embeddings once."""
    if cache_file and cache_file.exists() and not force:
        index = json.loads(cache_file.read_text())
        if set(index) == {s["title"] for s in catalogue.SHOWS}:
            return index
    index = {s["title"]: embedder(catalogue.document(s)) for s in catalogue.SHOWS}
    if cache_file:
        try:
            cache_file.write_text(json.dumps(index))
        except OSError:  # read-only filesystem (e.g. Lambda): just skip caching
            pass
    return index


def _live_vectors():
    """Vectors for live TMDB titles, keyed "tv:123". Kept in memory and in a file across runs."""
    global _live_cache
    if _live_cache is None:
        try:
            _live_cache = json.loads(LIVE_CACHE_FILE.read_text())
        except (OSError, ValueError):
            _live_cache = {}
    return _live_cache


def _vec_key(show):
    return f"{show['kind']}:{show['tmdb_id']}"


def live_search(query, k=5, max_minutes=None, languages=None, embedder=embed, kind=None):
    """Ask TMDB for Netflix titles matching the filters, then rank them by meaning.

    1. TMDB discover: popular Netflix India titles in the wanted languages and runtime.
    2. Embed any title we have not seen before (cached after the first time).
    3. Rank by cosine similarity to the query, then fetch real runtimes for the best few.
    """
    from . import tmdb  # local import: tmdb is optional
    # Films almost never fit a short limit, so a limit under an hour means series only.
    kinds = (kind,) if kind else (("tv",) if max_minutes and max_minutes < 60 else ("tv", "movie"))
    rows = tmdb.discover_candidates(languages, region=config.LIVE_REGION, pages=config.LIVE_PAGES, kinds=kinds)
    vectors = _live_vectors()
    missing = [r for r in rows if _vec_key(r) not in vectors]
    if missing:
        with ThreadPoolExecutor(max_workers=8) as pool:
            new = list(pool.map(lambda r: embedder(catalogue.document(r)), missing))
        vectors.update({_vec_key(r): v for r, v in zip(missing, new)})
        try:
            LIVE_CACHE_FILE.write_text(json.dumps(vectors))
        except OSError:  # read-only filesystem (e.g. Lambda): the memory cache still works
            pass
    qv = embedder(query)
    scored = sorted(((cosine(qv, vectors[_vec_key(r)]), r) for r in rows), key=lambda x: x[0], reverse=True)
    # TMDB's own runtime filter is unreliable, so walk down the ranking in batches, fetch the
    # real runtime, and keep titles that fit, until we have k or have checked MAX_RUNTIME_CHECKS.
    results, i, batch = [], 0, k + 4
    while len(results) < k and i < min(len(scored), MAX_RUNTIME_CHECKS):
        chunk = scored[i:i + batch]
        i += batch
        score_of = {_vec_key(r): s for s, r in chunk}
        for show in tmdb.add_runtimes([r for _, r in chunk]):
            if not max_minutes or show["episode_minutes"] <= max_minutes:
                results.append((score_of[_vec_key(show)], show))
    results = results[:k]
    catalogue.remember([s for _, s in results])
    return results


def search(query, k=5, max_minutes=None, languages=None, embedder=embed, index=None, kind=None, live_only=False):
    """Find the k shows closest in meaning to `query`.

    With TMDB_API_KEY set this searches TMDB live (see live_search). Otherwise, or if TMDB
    is unreachable, it searches the local catalogue.
    live_only=True skips the local catalogue entirely and raises TMDBError if TMDB cannot be reached.
    Filters: max_minutes (episode or film length), languages (list) and kind ('tv', 'movie' or None for both).
    Returns a list of (score, show) sorted best first.
    """
    kind = catalogue.normalize_kind(kind)
    if live_only:  # no local catalogue and no fallback: TMDB errors propagate
        from . import tmdb
        tmdb.require_key()
        return live_search(query, k, max_minutes, languages, embedder, kind)
    if index is None and config.live_tmdb():
        from . import tmdb
        try:
            return live_search(query, k, max_minutes, languages, embedder, kind)
        except tmdb.TMDBError as e:
            log.warning("TMDB live search failed, using the local catalogue: %s", e)
    index = index if index is not None else build_index(embedder)
    qv = embedder(query)
    wanted = {l.lower() for l in languages} if languages else None
    results = []
    for show in catalogue.SHOWS:
        if kind and catalogue.kind_of(show) != kind:
            continue
        if max_minutes and show["episode_minutes"] > max_minutes:
            continue
        if wanted and show["language"].lower() not in wanted:
            continue
        results.append((cosine(qv, index[show["title"]]), show))
    results.sort(key=lambda r: r[0], reverse=True)
    return results[:k]
