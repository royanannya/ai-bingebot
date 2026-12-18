"""Usage counters and the temporary dashboard passcode, stored in one DynamoDB table.

Only counts are stored: requests per day, kind and language filters, latency, and recommended
titles. The text viewers type is never saved.

Table layout (partition key pk, sort key sk, TTL attribute ttl):
  DAY   / 2026-12-17  counters for that UTC day (recommend, poster, blocked, error, ...)
  TITLE / <title>     how often a title was recommended
  AUTH  / passcode    sha256 of the current passcode, its expiry and failed attempts
"""
import hashlib
import hmac
import logging
import os
import secrets
import time
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L
MAX_FAILS = 5
KEEP_DAYS = 90
_table = None


def _tbl():
    global _table
    name = os.environ.get("BINGEBOT_TABLE")
    if not name:
        return None
    if _table is None:
        import boto3
        _table = boto3.resource("dynamodb").Table(name)
    return _table


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _add(pk, sk, counters, ttl_days=None):
    t = _tbl()
    names = {f"#c{i}": k for i, k in enumerate(counters)}
    values = {f":v{i}": int(v) for i, v in enumerate(counters.values())}
    expr = "ADD " + ", ".join(f"#c{i} :v{i}" for i in range(len(counters)))
    if ttl_days:
        names["#ttl"] = "ttl"
        values[":ttl"] = int(time.time()) + ttl_days * 86400
        expr += " SET #ttl = :ttl"
    t.update_item(Key={"pk": pk, "sk": sk}, UpdateExpression=expr,
                  ExpressionAttributeNames=names, ExpressionAttributeValues=values)


def record(route, ms, kind=None, languages=None, titles=(), blocked=False, error=False):
    """Count one request. Never raises: stats must not break the app."""
    try:
        if _tbl() is None:
            return
        c = {route: 1, "ms_total": ms, "ms_count": 1}
        if route == "recommend":
            c["kind_" + (kind or "any")] = 1
            for lang in languages or ["any"]:
                c["lang_" + str(lang).lower()] = 1
        if blocked:
            c["blocked"] = 1
        if error:
            c["error"] = 1
        _add("DAY", _today(), c, KEEP_DAYS)
        for title in titles:
            _add("TITLE", str(title)[:200], {"n": 1})
    except Exception:
        log.exception("stats write failed")


# ---------- passcode ----------
def _hash(code):
    clean = "".join(ch for ch in code.upper() if ch.isalnum())
    return hashlib.sha256(clean.encode()).hexdigest()


def mint_passcode(minutes=30):
    """Create a new passcode valid for `minutes`. Replaces any earlier one. Returns (code, expiry_epoch)."""
    code = "".join(secrets.choice(ALPHABET) for _ in range(8))
    expires = int(time.time()) + int(minutes) * 60
    _tbl().put_item(Item={"pk": "AUTH", "sk": "passcode", "hash": _hash(code),
                          "expires": expires, "fails": 0, "ttl": expires + 3600})
    return f"{code[:4]}-{code[4:]}", expires


def verify(code):
    """True only for the current, unexpired passcode. Five wrong guesses burn it."""
    t = _tbl()
    if t is None or not isinstance(code, str) or not code.strip() or len(code) > 40:
        return False
    item = t.get_item(Key={"pk": "AUTH", "sk": "passcode"}, ConsistentRead=True).get("Item")
    if not item or int(item["expires"]) < time.time():
        return False
    if hmac.compare_digest(item["hash"], _hash(code)):
        return True
    fails = t.update_item(Key={"pk": "AUTH", "sk": "passcode"}, UpdateExpression="ADD fails :one",
                          ExpressionAttributeValues={":one": 1}, ReturnValues="UPDATED_NEW")["Attributes"]["fails"]
    if int(fails) >= MAX_FAILS:
        t.delete_item(Key={"pk": "AUTH", "sk": "passcode"})
    return False


# ---------- read side ----------
def summary(days=14):
    t = _tbl()
    start = datetime.now(timezone.utc).date() - timedelta(days=days - 1)
    wanted = [(start + timedelta(days=i)).isoformat() for i in range(days)]
    items = {i["sk"]: i for i in t.query(KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": "DAY"})["Items"]}
    series, total = [], {}
    for d in wanted:
        row = {k: int(v) for k, v in items.get(d, {}).items() if k not in ("pk", "sk", "ttl")}
        series.append({"day": d, **row})
        for k, v in row.items():
            total[k] = total.get(k, 0) + v
    titles = t.query(KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": "TITLE"})["Items"]
    top = sorted(({"title": i["sk"], "n": int(i["n"])} for i in titles), key=lambda x: -x["n"])[:10]
    avg = round(total.get("ms_total", 0) / total["ms_count"]) if total.get("ms_count") else 0
    return {"days": series, "total": total, "avg_ms": avg, "top_titles": top,
            "generated": datetime.now(timezone.utc).isoformat(timespec="seconds")}
