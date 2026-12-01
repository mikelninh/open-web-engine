"""Optional MCP stdio adapter. Install with pip install -e '.[mcp]' (not exercised here)."""
import os
from mcp.server.fastmcp import FastMCP
from .sdk import Client
mcp=FastMCP('Open Web Engine')
def client():return Client(os.getenv('OWE_BASE_URL','http://127.0.0.1:8000'),os.getenv('OWE_API_KEY'))
@mcp.tool()
def fetch_public(url:str,selectors:dict[str,str]|None=None)->dict:
    """Fetch an operator-allowlisted public HTML page."""
    with client() as c:return c.fetch(url,selectors)
@mcp.tool()
def search_public(query:str)->dict:
    """Search with the configured SearXNG backend."""
    with client() as c:return c.search(query)
@mcp.tool()
def explore_public(url:str,goal:str,max_steps:int=10)->dict:
    """Read-only exploration of an allowlisted page. Evidence match is not semantic verification."""
    with client() as c:return c.request('POST','/v1/explore',json={'url':url,'goal':goal,'max_steps':max_steps})
if __name__=='__main__':mcp.run(transport='stdio')
