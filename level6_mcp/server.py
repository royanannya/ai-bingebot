"""Level 6: MCP server. BingeBot's tools, offered to any MCP client.
The tool logic is the same as level 5. Here it sits behind the Model Context Protocol,
so any MCP client (this repo's agent, Kiro, Claude Desktop) can discover and call it.
Add a new @mcp.tool() below, restart, and every client sees it with no client code changes.
Run:  python -m level6_mcp.server      (speaks MCP over stdio; normally a client starts it)
"""
from mcp.server.mcpserver import MCPServer
from bingebot import tmdb
from level5_agent import agent as tools

mcp = MCPServer("bingebot")


@mcp.tool()
def search_tmdb(query: str, kind: str = "") -> str:
    """Search TMDB (The Movie Database) live for a movie or TV show by title or keyword.

    TMDB matches titles and keywords, not descriptions. For "a dinosaur movie", search "dinosaur".
    To find films like "Rampage", search "Rampage" and then try keywords from its plot.

    Args:
        query: A title or a short keyword, e.g. "dinosaur" or "Jurassic Park".
        kind: "tv" for series only, "movie" for films only. Empty means both.
    """
    if not tmdb.available():
        return "TMDB_API_KEY is not set, so TMDB cannot be searched."
    try:
        hits = tmdb.search(query, kind=kind or None)
    except tmdb.TMDBError as e:
        return f"TMDB lookup failed: {e}"
    if not hits:
        return f"No TMDB results for '{query}'."
    return "\n".join(f"{h['title']} ({h['kind']}, {h['year']}, {h['language']}, rated {h['rating']}/10): {h['overview'][:200]}"
                     for h in hits)


@mcp.tool()
def where_to_watch(title: str) -> str:
    """Say which streaming service carries a show in India.

    Args:
        title: Exact show title as it appears on TMDB.
    """
    return tools.where_to_watch(title)


@mcp.tool()
def trending_in_india() -> str:
    """List the most popular titles on Netflix India right now."""
    return tools.trending_in_india()


@mcp.tool()
def episode_runtime(title: str) -> str:
    """Say how long one episode of a show runs.

    Args:
        title: Exact show title as it appears on TMDB.
    """
    return tools.episode_runtime(title)


if __name__ == "__main__":
    mcp.run("stdio")
