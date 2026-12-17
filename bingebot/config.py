"""Central settings. Override any of them with environment variables."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_DIR = ROOT / "output"

REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))

# "us." is a cross-region inference profile for Nova. Change the prefix for other geographies.
MODEL_ID = os.environ.get("BINGEBOT_MODEL_ID", "us.amazon.nova-lite-v1:0")
EMBED_MODEL_ID = os.environ.get("BINGEBOT_EMBED_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBED_DIMENSIONS = 512
CANVAS_MODEL_ID = os.environ.get("BINGEBOT_CANVAS_MODEL_ID", "amazon.nova-canvas-v1:0")

GUARDRAIL_FILE = DATA_DIR / "guardrail.json"
# Pages of TMDB results per kind and language for each live search (20 titles per page).
LIVE_PAGES = int(os.environ.get("BINGEBOT_LIVE_PAGES", "2"))
LIVE_REGION = os.environ.get("BINGEBOT_REGION", "IN")


def live_tmdb():
    """True when searches should ask TMDB live: a key is set and the built-in list is not forced."""
    return bool(os.environ.get("TMDB_API_KEY")) and os.environ.get("BINGEBOT_CATALOGUE", "").lower() != "builtin"


def guardrail_config():
    """Return {"id": ..., "version": ...} if a guardrail has been created, else None."""
    gid = os.environ.get("BINGEBOT_GUARDRAIL_ID")
    if gid:
        return {"id": gid, "version": os.environ.get("BINGEBOT_GUARDRAIL_VERSION", "DRAFT")}
    if GUARDRAIL_FILE.exists():
        return json.loads(GUARDRAIL_FILE.read_text())
    return None
