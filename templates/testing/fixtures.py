"""
Test fixture factories for MCP Router projects.

Provides ready-made mock objects for unit testing scoring, workflow,
and routing logic without live MCP server connections.

Canonical source: project-administration_b/templates/testing/fixtures.py
"""

import json
from pathlib import Path


def load_mock_servers_json() -> dict:
    """Load mock_servers.json from the same directory as this file."""
    here = Path(__file__).parent
    with open(here / "mock_servers.json") as f:
        return json.load(f)


def make_mock_router(router_cls, server_info_cls, tool_info_cls):
    """Create a mock MCPRouter with known tools for testing.

    Args:
        router_cls: The MCPRouter class to instantiate.
        server_info_cls: The ServerInfo dataclass.
        tool_info_cls: The ToolInfo dataclass.

    Returns:
        An MCPRouter instance with pre-populated .servers dict.
    """
    data = load_mock_servers_json()

    router = router_cls.__new__(router_cls)
    router._explicit_path = None
    router._discovered = True
    router.servers = {}

    for server_name, server_data in data["servers"].items():
        tools = []
        for t in server_data["tools"]:
            tools.append(tool_info_cls(
                name=t["name"],
                description=t["description"],
                input_schema=t.get("input_schema", {}),
                annotations=t.get("annotations", {}),
                server_name=server_name,
            ))

        info = server_info_cls(
            name=server_name,
            config={},
            tools=tools,
            discovered=server_data.get("discovered", True),
            server_version=server_data.get("server_version", ""),
        )
        router.servers[server_name] = info

    return router


def make_mock_router_with_timestamps(
    router_cls, server_info_cls, tool_info_cls,
    timestamp: str = "2026-03-04T20:00:00+00:00",
):
    """Create a mock router with last_discovered_at timestamps set.

    Args:
        router_cls: The MCPRouter class.
        server_info_cls: The ServerInfo dataclass.
        tool_info_cls: The ToolInfo dataclass.
        timestamp: ISO timestamp to set on all servers.

    Returns:
        An MCPRouter instance with timestamps populated.
    """
    router = make_mock_router(router_cls, server_info_cls, tool_info_cls)
    for info in router.servers.values():
        info.last_discovered_at = timestamp
    return router


def make_single_tool(tool_info_cls, name="test_tool", description="A test tool",
                     server_name="test-server", input_schema=None, annotations=None):
    """Create a single ToolInfo for isolated testing.

    Args:
        tool_info_cls: The ToolInfo dataclass.
        name: Tool name.
        description: Tool description.
        server_name: Owning server name.
        input_schema: Optional input schema dict.
        annotations: Optional annotations dict.

    Returns:
        A ToolInfo instance.
    """
    return tool_info_cls(
        name=name,
        description=description,
        input_schema=input_schema or {},
        annotations=annotations or {},
        server_name=server_name,
    )


def make_single_server(server_info_cls, tool_info_cls, name="test-server",
                       tools=None, discovered=True, error=""):
    """Create a single ServerInfo for isolated testing.

    Args:
        server_info_cls: The ServerInfo dataclass.
        tool_info_cls: The ToolInfo dataclass.
        name: Server name.
        tools: Optional list of (tool_name, tool_description) tuples.
        discovered: Discovery status.
        error: Error string if any.

    Returns:
        A ServerInfo instance.
    """
    tool_objects = []
    if tools:
        for tname, tdesc in tools:
            tool_objects.append(tool_info_cls(
                name=tname,
                description=tdesc,
                input_schema={},
                annotations={},
                server_name=name,
            ))

    return server_info_cls(
        name=name,
        config={},
        tools=tool_objects,
        discovered=discovered,
        error=error,
    )
