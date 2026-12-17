# BingeBot: What should I watch tonight?

Students type a mood in plain words ("exam week, brain fried, something light under 45 mins, Hindi or English"). BingeBot suggests three shows with reasons, can paint a poster, and roasts their watch history. Each level adds one AWS idea.

| Level | Folder | Students learn | AWS |
|---|---|---|---|
| 1 | `level1_hello` | prompts, system prompts, temperature | Bedrock (Nova Lite) |
| 2 | `level2_hallucination` | why models make things up | Bedrock |
| 3 | `level3_vibe_match` | embeddings, semantic search | Titan Embeddings V2 |
| 4 | `level4_open_book` | RAG | Bedrock Knowledge Bases |
| 5 | `level5_personas` | personas, JSON output | Bedrock |
| 6 | `level6_agent` | agents and tools | Strands Agents |
| 7 | `level7_poster` | image generation | Nova Canvas |
| 8 | `level8_guardrails` | guardrails | Bedrock Guardrails |
| 9 | `level9_go_live` | serverless deploy | Lambda, API Gateway, Amplify |

Shared code lives in `bingebot/`. The 50-show catalogue is `bingebot/catalogue.py`. **Platform names in it are sample data** and may be out of date.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export AWS_REGION=us-east-1          # Nova Canvas and the "us." Nova profile need a US region
aws --version                         # use AWS CLI v2; v1 has no newer subcommands
aws sts get-caller-identity           # confirm your credentials work
```

In the Bedrock console, open **Model access** and enable Amazon Nova Lite, Nova Canvas and Titan Text Embeddings V2. Run every script from the repo root with `python -m`.

Choose TV shows or movies with `--kind tv` or `--kind movie`, and Hindi or English with `--lang hindi` or `--lang english` (repeat `--lang` for both), on every level's command. Omit either for no filter. A language you pick overrides one mentioned in the message. The API takes `"kind": "tv" | "movie" | "any"` and `"language": "hindi" | "english" | "any"`, and the web page has a dropdown for each. Level 4b and level 8 only change the prompt wording, level 7 paints a movie or series poster to match the title, and level 9 carries the choice through the API and page. Movies in levels 3 to 6 need `TMDB_API_KEY` set, because the built-in 50-show list is all series.

Offline checks (no AWS calls): `python -m unittest discover -s tests -t .`

## Level 1: Hello BingeBot
`python -m level1_hello.hello "your mood here"`
Run it with `--temperature 0` three times, then with `--temperature 1`. Change `--system` and watch the personality change.

## Level 2: It hallucinates!
`python -m level2_hallucination.hallucinate` asks you to type a show or film that does not exist. Or pass it: `--title "Masala Moon" --year 2021` (add `--lang hindi` or `--lang english`, which is also asked for when you run it in a terminal, and `--kind movie` or `--kind tv` to change the trap's wording). Pressing Enter uses "Chai Pe Charcha Noir".
The prompt asks about the title you typed, which should not exist (the script warns if it is real). Expect a confident plot summary, though results vary by run. Discuss: the model predicts likely text, it does not look things up.

## Level 3: Vibe match
`python -m level3_vibe_match.vibe "sad but hopeful"`, then add `--keyword` to see keyword search fail on the same query.
Embeddings are cached in `data/embeddings.json`. The "vector store" here is a Python dict and a cosine function, so students can read it. 50 vectors need nothing bigger.

## Level 4: Open-book exam
- 4a, local RAG: `python -m level4_open_book.rag_local "..."`. Any title not in the catalogue is dropped.
- 4b, managed RAG with Bedrock Knowledge Bases (console steps, I haven't run these against your account):
  1. Create an S3 bucket, then `python -m level4_open_book.upload_docs <bucket>`.
  2. Bedrock console, **Knowledge Bases**, **Create**, data source = that bucket, prefix `catalogue/`, embeddings = Titan Text Embeddings V2, vector store = quick create.
  3. **Sync** the data source, then `BINGEBOT_KB_ID=<id> python -m level4_open_book.kb_query "something comforting under 30 mins"`.
  4. If the call asks for an inference profile, set `BINGEBOT_KB_MODEL_ARN` to the ARN of `us.amazon.nova-lite-v1:0` from the console.
  Delete the Knowledge Base when done. Quick-create vector stores can keep billing.

## Level 5: Personality modes
`python -m level5_personas.personas_demo --persona aunty "..."`. Personas: `critic`, `aunty`, `roast`. Every persona returns the same JSON shape, validated in `bingebot/personas.py`. Roast uses `data/watch_history.json`.

## Level 6: AI with hands
`python -m level6_agent.agent "What's trending, and how long is an episode of the top one?"`
Four tools: catalogue search, where to watch, trending, episode runtime. Trending and platform data are local samples. Replace them with real API calls (e.g. TMDB) if you want live data.

## Level 7: Poster drop
`python -m level7_poster.poster_demo "Panchayat"` writes `output/poster_Panchayat.png`. The model paints the art and the code adds the title, because image models misspell text.

## Level 8: Keep it clean
```bash
python -m level8_guardrails.guardrail_demo create   # makes the guardrail, saves data/guardrail.json
python -m level8_guardrails.guardrail_demo test     # same prompts with and without it
```
Once `data/guardrail.json` exists, `bingebot.rag` (levels 5 and 9) uses it only when you pass it; the Lambda passes it automatically.
Blocks: spoilers and off-topic (denied topics), sexual/violent/hate/misconduct content, prompt attacks. The INSULTS output filter is set low so roast mode still works.

## Level 9: Go live
```bash
# 1. Warm the embedding cache so Lambda doesn't embed 50 shows on a cold start
python -m level3_vibe_match.vibe "warmup" >/dev/null
# 2. Backend (needs Node, and a recent CDK CLI: npm i -g aws-cdk@latest)
python3 -m venv infra/.venv && infra/.venv/bin/pip install -r infra/requirements.txt
cd infra && cdk bootstrap && cdk deploy --app "$PWD/.venv/bin/python app.py" --outputs-file outputs.json && cd ..
# 3. Frontend on Amplify Hosting, then the QR code
./scripts/deploy_frontend.sh
python3 scripts/make_qr.py          # output/bingebot_qr.png: put it on the projector
```
If you ran level 8 first, the guardrail is wired into the Lambda. Otherwise the API runs without one.
The API stage is throttled to 20 requests/second (burst 40). Each recommendation makes two Bedrock calls and each poster is a Nova Canvas image, so costs rise with class size. Run `cd infra && cdk destroy` and `aws amplify delete-app --app-id $(cat .amplify_app_id)` afterwards.

Security notes: the API is public and unauthenticated by design for a classroom, input is capped at 500 characters, the poster endpoint only accepts catalogue titles, and the Lambda role can invoke any Bedrock model (`Resource: *`) because Nova uses cross-region inference profiles. Tear it down after the session.
