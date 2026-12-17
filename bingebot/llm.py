"""Thin wrapper around the Bedrock Converse API."""
from dataclasses import dataclass

import boto3

from . import config

_client = None


def client():
    global _client
    if _client is None:
        _client = boto3.client("bedrock-runtime", region_name=config.REGION)
    return _client


@dataclass
class Reply:
    text: str
    blocked: bool = False  # True when a guardrail stepped in
    stop_reason: str = ""


def chat(user, system="", temperature=0.7, max_tokens=900, guardrail=None, model_id=None):
    """Send one user message and return a Reply.

    guardrail: {"id": ..., "version": ...} or None for no guardrail.
    """
    kwargs = {
        "modelId": model_id or config.MODEL_ID,
        "messages": [{"role": "user", "content": [{"text": user}]}],
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": temperature},
    }
    if system:
        kwargs["system"] = [{"text": system}]
    if guardrail:
        kwargs["guardrailConfig"] = {
            "guardrailIdentifier": guardrail["id"],
            "guardrailVersion": guardrail["version"],
        }
    resp = client().converse(**kwargs)
    text = "".join(b.get("text", "") for b in resp["output"]["message"]["content"])
    stop = resp.get("stopReason", "")
    return Reply(text=text, blocked=stop == "guardrail_intervened", stop_reason=stop)
