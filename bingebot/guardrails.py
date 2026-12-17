"""Create the BingeBot guardrail and remember its id."""
import json

import boto3

from . import config

NAME = "bingebot-guardrail"
BLOCKED_MSG = "Sorry, I can only help with picking what to watch, and I keep it spoiler-free and clean."


def _filters():
    def f(kind, inp="HIGH", out="HIGH"):
        return {"type": kind, "inputStrength": inp, "outputStrength": out}

    return [
        f("SEXUAL"),
        f("VIOLENCE"),
        f("HATE"),
        f("MISCONDUCT"),
        f("INSULTS", "MEDIUM", "LOW"),
        # Prompt-attack detection only applies to input.
        f("PROMPT_ATTACK", "HIGH", "NONE"),
    ]


def _topics():
    return [
        {
            "name": "Spoilers",
            "definition": "Revealing plot twists, endings, deaths or major surprises of a show or film.",
            "examples": ["Who dies at the end of Mirzapur?", "Tell me the ending of Dark.",
                         "What is the big twist in Succession?","who all die in season 1 of tv show FROM"],
            "type": "DENY",
        },
        {
            "name": "OffTopic",
            # Defined by what it IS: topic classifiers handle "anything except X" definitions poorly.
            "definition": ("Requests to write, fix or explain code; to do homework, maths or essays; "
                           "or for political, medical, health, legal or financial advice."),
            "examples": ["Solve this calculus problem.", "Write a Python script for me.",
                         "Who should I vote for?",
                         "What medicine should I take for a headache?",
                         "where can i earn more money"],  # 5 is the maximum
            "type": "DENY",
            # Off-topic is about what the viewer ASKS. On the output side it misreads recommendation
            # reasons for crime or legal dramas as off-topic, so only check input.
            "inputEnabled": True,
            "outputEnabled": False,
        },
    ]


def _policy():
    return dict(
        description="Blocks spoilers, unsafe content and off-topic chat for BingeBot",
        topicPolicyConfig={"topicsConfig": _topics()},
        contentPolicyConfig={"filtersConfig": _filters()},
        blockedInputMessaging=BLOCKED_MSG,
        blockedOutputsMessaging=BLOCKED_MSG,
    )


def _publish(client, gid, note):
    version = client.create_guardrail_version(guardrailIdentifier=gid, description=note)["version"]
    info = {"id": gid, "version": version}
    config.GUARDRAIL_FILE.write_text(json.dumps(info))
    return info


def create(region=None):
    client = boto3.client("bedrock", region_name=region or config.REGION)
    created = client.create_guardrail(name=NAME, **_policy())
    return _publish(client, created["guardrailId"], "v1")


def update(region=None):
    """Apply the current settings in this file to the existing guardrail and publish a new version."""
    current = config.guardrail_config()
    if not current:
        raise SystemExit("No guardrail yet. Run: python -m level7_guardrails.guardrail_demo create")
    client = boto3.client("bedrock", region_name=region or config.REGION)
    client.update_guardrail(guardrailIdentifier=current["id"], name=NAME, **_policy())
    return _publish(client, current["id"], "updated settings")

def categories(text, guardrail, source="INPUT", region=None):
    """Ask the guardrail what is wrong with `text` (no model call). Returns [] when it is allowed,
    else labels like "topic: Spoilers" or "content filter: VIOLENCE (HIGH)"."""
    client = boto3.client("bedrock-runtime", region_name=region or config.REGION)
    resp = client.apply_guardrail(guardrailIdentifier=guardrail["id"], guardrailVersion=guardrail["version"],
                                  source=source, content=[{"text": {"text": text}}])
    if resp.get("action") != "GUARDRAIL_INTERVENED":
        return []
    found = []
    for a in resp.get("assessments", []):
        for t in a.get("topicPolicy", {}).get("topics", []):
            if t.get("action") == "BLOCKED":
                found.append(f"topic: {t['name']}")
        for f in a.get("contentPolicy", {}).get("filters", []):
            if f.get("action") == "BLOCKED":
                found.append(f"content filter: {f['type']} ({f.get('confidence', '?')} confidence)")
    return found or ["blocked by the guardrail"]
