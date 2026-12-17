"""Poster generation with Amazon Nova Canvas."""
import base64
import json

import boto3

from . import config

_rt = None


def build_prompt(show):
    label = "movie" if show.get("kind") == "movie" else "streaming-series"
    return (
        f"A cinematic, illustrated {label} poster artwork inspired by a story about: "
        f"{show['synopsis']} Genres: {show['genres']}. Mood: {show['moods']}. "
        "Bold composition, dramatic lighting, rich colour, vertical poster layout, "
        "empty space near the top for a title."
    )[:1000]  # Nova Canvas prompt limit is 1024 characters


def generate(show, seed=None):
    """Return PNG bytes. The title is NOT drawn by the model: image models spell badly."""
    global _rt
    if _rt is None:
        _rt = boto3.client("bedrock-runtime", region_name=config.REGION)
    cfg = {"numberOfImages": 1, "width": 768, "height": 1152, "quality": "standard", "cfgScale": 7.0}
    if seed is not None:
        cfg["seed"] = seed
    body = {
        "taskType": "TEXT_IMAGE",
        "textToImageParams": {
            "text": build_prompt(show),
            "negativeText": "text, letters, words, watermark, logo, blurry, deformed",
        },
        "imageGenerationConfig": cfg,
    }
    resp = _rt.invoke_model(modelId=config.CANVAS_MODEL_ID, body=json.dumps(body))
    payload = json.loads(resp["body"].read())
    if payload.get("error"):
        raise RuntimeError(payload["error"])
    return base64.b64decode(payload["images"][0])
