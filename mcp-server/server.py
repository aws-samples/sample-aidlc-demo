"""MCP Tool Server — Enterprise Toolchain Connectivity.

Provides a standardized MCP interface to plug-and-play integrations:
  - Jira (requirements & tickets)
  - Bitbucket (code repository)
  - Confluence (documentation)
  - SonarQube (quality scanning)
  - Custom tools

Each provider implements a common interface so swapping backends
(e.g., Jira → Azure DevOps) requires zero agent changes.
"""
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import json

from providers.jira_provider import JiraProvider
from providers.bitbucket_provider import BitbucketProvider
from providers.sonarqube_provider import SonarQubeProvider

app = Server("ai-dlc-toolchain")

jira = JiraProvider()
bitbucket = BitbucketProvider()
sonarqube = SonarQubeProvider()


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        # ── Jira Tools ──
        Tool(
            name="jira_create_ticket",
            description="Create a Jira ticket/story",
            inputSchema={
                "type": "object",
                "properties": {
                    "project": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "issue_type": {"type": "string", "default": "Story"},
                },
                "required": ["project", "title", "description"],
            },
        ),
        Tool(
            name="jira_update_ticket",
            description="Update a Jira ticket status or fields",
            inputSchema={
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string"},
                    "status": {"type": "string"},
                    "fields": {"type": "object"},
                },
                "required": ["ticket_id"],
            },
        ),
        Tool(
            name="jira_list_tickets",
            description="List Jira tickets with optional JQL filter",
            inputSchema={
                "type": "object",
                "properties": {
                    "project": {"type": "string"},
                    "jql": {"type": "string"},
                },
                "required": ["project"],
            },
        ),
        # ── Bitbucket Tools ──
        Tool(
            name="bitbucket_create_branch",
            description="Create a new branch in a Bitbucket repository",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string"},
                    "branch_name": {"type": "string"},
                    "from_branch": {"type": "string", "default": "main"},
                },
                "required": ["repo", "branch_name"],
            },
        ),
        Tool(
            name="bitbucket_push_code",
            description="Push code files to a Bitbucket branch",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string"},
                    "branch": {"type": "string"},
                    "files": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "content": {"type": "string"},
                            },
                        },
                    },
                    "commit_message": {"type": "string"},
                },
                "required": ["repo", "branch", "files", "commit_message"],
            },
        ),
        Tool(
            name="bitbucket_create_pr",
            description="Create a pull request in Bitbucket",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": {"type": "string"},
                    "title": {"type": "string"},
                    "source_branch": {"type": "string"},
                    "target_branch": {"type": "string", "default": "main"},
                    "description": {"type": "string"},
                },
                "required": ["repo", "title", "source_branch"],
            },
        ),
        # ── SonarQube Tools ──
        Tool(
            name="sonarqube_scan",
            description="Run a SonarQube quality scan on code",
            inputSchema={
                "type": "object",
                "properties": {
                    "project_key": {"type": "string"},
                    "code_files": {"type": "array", "items": {"type": "object"}},
                },
                "required": ["project_key"],
            },
        ),
        Tool(
            name="sonarqube_get_results",
            description="Get SonarQube scan results",
            inputSchema={
                "type": "object",
                "properties": {
                    "project_key": {"type": "string"},
                },
                "required": ["project_key"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Route tool calls to the appropriate provider."""
    handlers = {
        "jira_create_ticket": jira.create_ticket,
        "jira_update_ticket": jira.update_ticket,
        "jira_list_tickets": jira.list_tickets,
        "bitbucket_create_branch": bitbucket.create_branch,
        "bitbucket_push_code": bitbucket.push_code,
        "bitbucket_create_pr": bitbucket.create_pr,
        "sonarqube_scan": sonarqube.scan,
        "sonarqube_get_results": sonarqube.get_results,
    }
    handler = handlers.get(name)
    if not handler:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]

    try:
        result = await handler(**arguments)
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
