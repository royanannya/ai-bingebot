"""Level 4c: ask a Bedrock Knowledge Base. AWS does the chunking, embedding, search and citations.

Run:  BINGEBOT_KB_ID=<kb id> python -m level4_open_book.kb_query "something comforting under 30 mins"
"""
import argparse
import os

import boto3

from bingebot import catalogue, config

PROMPT_TEMPLATE = (
    "You are BingeBot. Recommend three {kind} using ONLY the search results below. "
    "If the results do not contain a fitting show, say so. Give one reason per show.\n\n"
    "Search results:\n$search_results$\n\nQuestion: $query$"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--kind", choices=["tv", "movie"], help="only TV shows or only movies (default: both)")
    ap.add_argument("--lang", action="append", type=catalogue.lang_arg, metavar="{hindi,english}",
                    help="hindi or english; repeat for both (default: any)")
    args = ap.parse_args()
    kb_id = os.environ.get("BINGEBOT_KB_ID")
    if not kb_id:
        raise SystemExit("Set BINGEBOT_KB_ID to your Knowledge Base id (see level4_open_book/README.md)")
    question = " ".join(args.question) or "something comforting under 30 minutes"
    rt = boto3.client("bedrock-agent-runtime", region_name=config.REGION)
    # Nova Lite in a Knowledge Base needs the inference profile ARN for your region.
    model_arn = os.environ.get("BINGEBOT_KB_MODEL_ARN") or \
        f"arn:aws:bedrock:{config.REGION}::foundation-model/amazon.nova-lite-v1:0"
    resp = rt.retrieve_and_generate(
        input={"text": question},
        retrieveAndGenerateConfiguration={
            "type": "KNOWLEDGE_BASE",
            "knowledgeBaseConfiguration": {
                "knowledgeBaseId": kb_id,
                "modelArn": model_arn,
                "generationConfiguration": {"promptTemplate": {"textPromptTemplate": PROMPT_TEMPLATE.format(kind=catalogue.noun(args.kind, args.lang))}},
            },
        },
    )
    print(resp["output"]["text"])
    print("\nSources:")
    for cit in resp.get("citations", []):
        for ref in cit.get("retrievedReferences", []):
            print(" -", ref["location"].get("s3Location", {}).get("uri"))


if __name__ == "__main__":
    main()
