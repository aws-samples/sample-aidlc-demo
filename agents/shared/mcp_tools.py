"""Shared MCP tool configuration for all AI-DLC agents.

Each agent connects to the same MCP tool server for Jira, Bitbucket,
SonarQube, etc. This module provides a factory to create the MCPClient
that can be passed to any Strands agent.
"""
import os
from mcp import stdio_client, StdioServerParameters
from strands.tools.mcp import MCPClient


def create_mcp_client() -> MCPClient:
    """Create an MCPClient connected to the AI-DLC MCP tool server."""
    mcp_server_path = os.getenv(
        "MCP_SERVER_PATH",
        os.path.join(os.path.dirname(__file__), "..", "..", "mcp-server", "server.py"),
    )
    return MCPClient(lambda: stdio_client(
        StdioServerParameters(
            command="python",
            args=[mcp_server_path],
        )
    ))
