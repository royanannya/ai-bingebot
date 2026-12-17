"""Level 6: MCP. The agent finds its tools at runtime from an MCP server.
Unlike level 5, no tool is written in this file. The agent asks the server what it offers.
Run:  python -m level6_mcp.mcp_demo "Something light in Hindi, and where can I watch it?"
      python -m level6_mcp.mcp_demo --list      (only list the discovered tools)
"""
import argparse
import os
import sys
from mcp import StdioServerParameters, stdio_client
from strands import Agent
from strands.models import BedrockModel
from strands.tools.mcp import MCPClient
from bingebot import config
SYSTEM = (
    "You are BingeBot for viewers in India. Use your tools to answer. "
    "Search TMDB with short keywords or a title, not a full sentence, and try another keyword if nothing useful comes back. "
    "Never state a streaming platform, runtime or trending claim without calling a tool. "
    "Only recommend titles returned by a tool."
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="*")
    ap.add_argument("--list", action="store_true", help="only list the tools the server offers")
    args = ap.parse_args()
    # The MCP client starts the server with a trimmed environment, so pass ours on (AWS_PROFILE, TMDB_API_KEY).
    server = StdioServerParameters(command=sys.executable, args=["-m", "level6_mcp.server"], env=dict(os.environ))
    client = MCPClient(lambda: stdio_client(server))
    with client:  # starts the server process and connects
        tools = client.list_tools_sync()
        print("Tools discovered from the MCP server:")
        for t in tools:
            print(f"  - {t.tool_name}: {t.tool_spec['description'].splitlines()[0]}")
        if args.list:
            return
        model = BedrockModel(model_id=config.MODEL_ID, region_name=config.REGION, temperature=0.3)
        question = " ".join(args.question) or "Find me something light and Hindi under 30 minutes, and tell me where to watch it."
        print()
        Agent(model=model, system_prompt=SYSTEM, tools=tools)(question)


if __name__ == "__main__":
    main()
