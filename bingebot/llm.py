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


def _content(user, guarded, guardrail):
    if guarded is None:
        return [{"text": user}]
    if guardrail:
        return [{"text": user}, {"guardContent": {"text": {"text": guarded}}}]
    return [{"text": f"{user}{guarded}"}]


def chat(user, system="", temperature=0.7, max_tokens=900, guardrail=None, model_id=None, guarded=None):
    """Send one user message and return a Reply.

    guardrail: {"id": ..., "version": ...} or None for no guardrail.
    guarded: the untrusted part of the message (what the viewer typed), sent after `user`.
      With a guardrail, only this text is checked on the way in, so trusted context such as
      catalogue synopses (crime plots, legal dramas) can't trip the input filters.
      The model's reply is still checked in full.
    """
    kwargs = {
        "modelId": model_id or config.MODEL_ID,
        "messages": [{"role": "user", "content": _content(user, guarded, guardrail)}],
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
