"""Lambda entry point behind API Gateway (REST API, proxy integration)."""
import base64
import json
import logging

from bingebot import catalogue, config, poster, rag, tmdb

log = logging.getLogger()
log.setLevel(logging.INFO)

HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type",
}


def _resp(status, body):
    return {"statusCode": status, "headers": HEADERS, "body": json.dumps(body, ensure_ascii=False)}


def handler(event, context=None):
    method = event.get("httpMethod", "")
    path = event.get("path", "")
    if method == "OPTIONS":
        return _resp(200, {})
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _resp(400, {"error": "body must be JSON"})
    if not isinstance(body, dict):
        return _resp(400, {"error": "body must be a JSON object"})

    try:

        if method == "POST" and path.endswith("/recommend"):
            if not str(body.get("message", "")).strip():
                return _resp(400, {"error": "message is required"})
            try:
                kind = catalogue.normalize_kind(body.get("kind"))
                languages = catalogue.normalize_languages(body.get("language"))
            except ValueError as e:
                return _resp(400, {"error": str(e)})
            result = rag.recommend(str(body["message"]), kind=kind, languages=languages,
                                   guardrail=config.guardrail_config())
            return _resp(200, result)

        if method == "POST" and path.endswith("/poster"):
            # The title must match a real TMDB title exactly (live lookup), so user text never reaches
            # the design prompt; the prompt uses TMDB's text.
            show = tmdb.find_title(str(body.get("title", ""))[:200])
            if not show:
                return _resp(400, {"error": "unknown title"})
            art = poster.generate(show)
            return _resp(200, {"title": show["title"], "mime": poster.MIME,
                               "image_base64": base64.b64encode(art).decode()})

        return _resp(404, {"error": "not found"})
    except ValueError as e:
        return _resp(400, {"error": str(e)})
    except Exception:
        log.exception("request failed")
        return _resp(500, {"error": "Something went wrong. Try again in a moment."})
