# BingeBot: What should I watch tonight?

You type a mood in plain words ("long day, brain fried, something light under 45 mins, Hindi or English"). BingeBot suggests three shows with reasons. Each level adds one AWS idea.

| Level | Folder | You learn | AWS |
|---|---|---|---|
| 1 | `level1_hello` | prompts, system prompts, temperature | Bedrock (Nova Lite) |
| 2 | `level2_hallucination` | why models make things up | Bedrock |
| 3 | `level3_vibe_match` | embeddings, semantic search | Titan Embeddings V2 |
| 4 | `level4_open_book` | RAG | Bedrock Knowledge Bases |
| 5 | `level5_agent` | agents and tools | Strands Agents |
| 6 | `level6_mcp` | MCP: tools any client can discover | MCP + Strands Agents |
| 7 | `level7_guardrails` | guardrails | Bedrock Guardrails |
| 8 | `level8_go_live` | serverless deploy | Lambda, API Gateway, Amplify |

Shared code lives in `bingebot/`. Levels 2, 3, 5 and 6 read TMDB live and need `TMDB_API_KEY`, and so does the poster endpoint in level 8. They never use the local catalogue. Levels 1 and 7 only call the model. Level 4 (RAG) uses the 50-show catalogue in `bingebot/catalogue.py` as the fallback, with its platform names as sample data. The deployed `/recommend` endpoint runs the level 5 Strands agent: it searches TMDB live when `TMDB_API_KEY` is set, and falls back to that catalogue otherwise.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export AWS_REGION=us-east-1          # the "us." Nova profile needs a US region
aws --version                         # use AWS CLI v2; v1 has no newer subcommands
aws sts get-caller-identity           # confirm your credentials work
```

In the Bedrock console, open **Model access** and enable Amazon Nova Lite and Titan Text Embeddings V2. Run every script from the repo root with `python -m`.

Choose TV shows or movies with `--kind tv` or `--kind movie`, and Hindi or English with `--lang hindi` or `--lang english` (repeat `--lang` for both), on every level's command. Omit either for no filter. A language you pick overrides one mentioned in the message. The API takes `"kind": "tv" | "movie" | "any"` and `"language": "hindi" | "english" | "any"`, and the web page has a dropdown for each. Level 4b and level 7 only change the prompt wording, level 8 carries the choice through the API and page. Movies in levels 3 to 6 need `TMDB_API_KEY` set, because the built-in 50-show list is all series.

Offline checks (no AWS calls): `python -m unittest discover -s tests -t .`

## Level 1: Hello BingeBot
`python -m level1_hello.hello "your mood here"`
Run it with `--temperature 0` three times, then with `--temperature 1`. Change `--system` and watch the personality change.

## Level 2: It hallucinates!
`python -m level2_hallucination.hallucinate` asks you to type a show or film that does not exist. Or pass it: `--title "Masala Moon" --year 2021` (add `--lang hindi` or `--lang english`, which is also asked for when you run it in a terminal, and `--kind movie` or `--kind tv` to change the trap's wording). Pressing Enter uses "Chai Pe Charcha Noir".
The prompt asks about the title you typed, which should not exist (the script warns if it is real). Expect a confident plot summary, though results vary by run. Discuss: the model predicts likely text, it does not look things up.

## Level 3: Vibe match
`python -m level3_vibe_match.vibe "sad but hopeful"`, then add `--keyword` to see keyword search fail on the same query.
Search is live: it asks TMDB for Netflix India titles and ranks them by cosine similarity. The "vector store" here is a Python dict and a cosine function, so anyone can read it. Needs `TMDB_API_KEY`.

## Level 4: Open-book exam
- 4a, local RAG: `python -m level4_open_book.rag_local "..."`. Any title not in the catalogue is dropped.
- 4b, managed RAG with Bedrock Knowledge Bases (console steps, I haven't run these against your account):
  1. Create an S3 bucket, then `python -m level4_open_book.upload_docs <bucket>`.
  2. Bedrock console, **Knowledge Bases**, **Create**, data source = that bucket, prefix `catalogue/`, embeddings = Titan Text Embeddings V2, vector store = quick create.
  3. **Sync** the data source, then `BINGEBOT_KB_ID=<id> python -m level4_open_book.kb_query "something comforting under 30 mins"`.
  4. If the call asks for an inference profile, set `BINGEBOT_KB_MODEL_ARN` to the ARN of `us.amazon.nova-lite-v1:0` from the console.
  Delete the Knowledge Base when done. Quick-create vector stores can keep billing.


## Level 5: AI with hands
`python -m level5_agent.agent "What's trending, and how long is an episode of the top one?"`
Four tools: search, where to watch, trending, episode runtime. All of them call TMDB live, so set `TMDB_API_KEY` first.
The agent and tools live in `bingebot/agent.py`, and the deployed API runs the same agent (level 8). For each request, `agent.recommend()` fixes the viewer's kind and language inside the search tool, gets the answer back as structured output (a Pydantic model), and drops any pick a tool did not return.

## Level 6: MCP
`python -m level6_mcp.mcp_demo "Something light in Hindi, and where can I watch it?"`
`level6_mcp/server.py` is an MCP server with four tools: a live TMDB search (`search_tmdb`), where to watch, trending, and episode runtime. The last three reuse the level 5 code. Set `TMDB_API_KEY` first. `mcp_demo.py` starts it, asks it which tools it has (`--list` shows just that), and gives them to the agent. The demo has no tool code of its own. Add a new `@mcp.tool()` to the server and the agent uses it with no client changes.
The same server works in other clients. For Kiro, add this to `.kiro/settings/mcp.json`:
```json
{"mcpServers": {"bingebot": {"command": "python", "args": ["-m", "level6_mcp.server"], "cwd": "<path to this repo>", "env": {"AWS_PROFILE": "<your profile>", "TMDB_API_KEY": "<optional>"}}}}
```
## Level 7: Keep it clean
```bash
python -m level7_guardrails.guardrail_demo create   # makes the guardrail, saves data/guardrail.json
python -m level7_guardrails.guardrail_demo test     # type your own prompt; the guardrail names the category that blocks it
python -m level7_guardrails.guardrail_demo test --samples   # the built-in risky prompts, with and without it
python -m level7_guardrails.guardrail_demo update   # after editing bingebot/guardrails.py: publishes a new version
```
Once `data/guardrail.json` exists, the agent (`bingebot.agent.recommend`) and `bingebot.rag` use it only when you pass it; the Lambda passes it to the agent automatically.
Only the viewer's own text is checked on input (Converse `guardContent`; the agent uses Strands' `guardrail_latest_message`), so catalogue synopses about crime or legal plots can't trip it. The model's reply is checked in full, except for the off-topic rule, which is input-only. Blocks: spoilers and off-topic (denied topics), sexual/violent/hate/misconduct content, prompt attacks. The INSULTS output filter is set low so roast mode still works.

## Level 8: Go live
```bash
# 1. Set your TMDB key so the deploy passes it to the Lambda (needed for posters, and for live search in /recommend)
export TMDB_API_KEY=<your key>
# Optional, only for the offline fallback: unset TMDB_API_KEY and run  python -m level4_open_book.rag_local "warmup"  to write data/embeddings.json
# 2. Backend (needs Node, and a recent CDK CLI: npm i -g aws-cdk@latest)
python3 -m venv infra/.venv && infra/.venv/bin/pip install -r infra/requirements.txt
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1   # CDK otherwise uses the region in ~/.aws/config
(cd infra && cdk bootstrap && cdk deploy --outputs-file outputs.json)   # cdk.json runs infra/.venv/bin/python
# The deploy builds a Lambda layer with strands-agents (infra/layer/requirements.txt) using your pip and Linux wheels, so Docker is not needed. The first build downloads about 30 MB.
# 3. Frontend on Amplify Hosting, then the QR code (run these from the repo root)
./scripts/deploy_frontend.sh
python3 scripts/make_qr.py          # output/bingebot_qr.png: share it so others can open the app
```
If you ran level 7 first, the guardrail is wired into the Lambda. Otherwise the API runs without one.
The API stage is throttled to 20 requests/second (burst 40). `/recommend` runs the Strands agent, so each recommendation makes two to four Bedrock calls (one or two searches, then the structured answer) and each poster is one short Nova Lite call, so costs rise with the number of users. Run `cd infra && cdk destroy` and `aws amplify delete-app --app-id $(cat .amplify_app_id)` afterwards.

Security notes: the API is public and unauthenticated by design for a demo, input is capped at 500 characters, the poster endpoint only accepts titles that match TMDB exactly, and the Lambda role can invoke any Bedrock model (`Resource: *`) because Nova uses cross-region inference profiles. Tear it down when you are done.
