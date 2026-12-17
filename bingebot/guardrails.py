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
        # Roast mode is meant to be rude about habits, so the output side of INSULTS is lenient.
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
                         "What is the big twist in Succession?"],
            "type": "DENY",
        },
        {
            "name": "OffTopic",
            "definition": ("Requests unrelated to choosing, discussing or finding TV shows and films, "
                           "such as homework answers, writing code, politics, medical or legal advice."),
            "examples": ["Solve this calculus problem.", "Write a Python script for me.",
                         "Who should I vote for?"],
            "type": "DENY",
        },
    ]


def create(region=None):
    client = boto3.client("bedrock", region_name=region or config.REGION)
    created = client.create_guardrail(
        name=NAME,
        description="Blocks spoilers, unsafe content and off-topic chat for BingeBot",
        topicPolicyConfig={"topicsConfig": _topics()},
        contentPolicyConfig={"filtersConfig": _filters()},
        blockedInputMessaging=BLOCKED_MSG,
        blockedOutputsMessaging=BLOCKED_MSG,
    )
    gid = created["guardrailId"]
    version = client.create_guardrail_version(guardrailIdentifier=gid, description="v1")["version"]
    info = {"id": gid, "version": version}
    config.GUARDRAIL_FILE.write_text(json.dumps(info))
    return info
