"""Tests for the test fixture factory functions and mock data."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.server import MCPRouter, ServerInfo, ToolInfo, ToolScorer

TEMPLATES = Path(__file__).parent.parent / "templates"


def load_json(path: str) -> dict:
    with open(TEMPLATES / path) as f:
        return json.load(f)


# Add templates/testing to path for importing fixtures
sys.path.insert(0, str(TEMPLATES / "testing"))
from fixtures import (
    load_mock_servers_json,
    make_mock_router,
    make_mock_router_with_timestamps,
    make_single_tool,
    make_single_server,
)


# --- Mock Servers JSON ---

class TestMockServersJson:
    def test_file_loads(self):
        data = load_json("testing/mock_servers.json")
        assert "servers" in data

    def test_has_three_servers(self):
        data = load_json("testing/mock_servers.json")
        assert len(data["servers"]) == 3

    def test_has_expected_servers(self):
        data = load_json("testing/mock_servers.json")
        expected = {"agent-comm", "minna-memory", "content-mcp"}
        assert set(data["servers"].keys()) == expected

    def test_each_server_has_tools(self):
        data = load_json("testing/mock_servers.json")
        for name, server in data["servers"].items():
            assert "tools" in server, f"Server '{name}' missing 'tools'"
            assert len(server["tools"]) > 0, f"Server '{name}' has no tools"

    def test_tools_have_required_fields(self):
        data = load_json("testing/mock_servers.json")
        for sname, server in data["servers"].items():
            for tool in server["tools"]:
                assert "name" in tool, f"Tool in '{sname}' missing 'name'"
                assert "description" in tool, f"Tool '{tool.get('name')}' missing 'description'"
                assert "input_schema" in tool, f"Tool '{tool.get('name')}' missing 'input_schema'"

    def test_tools_have_annotations(self):
        data = load_json("testing/mock_servers.json")
        for sname, server in data["servers"].items():
            for tool in server["tools"]:
                assert "annotations" in tool, (
                    f"Tool '{tool['name']}' in '{sname}' missing 'annotations'"
                )

    def test_comm_send_exists(self):
        data = load_json("testing/mock_servers.json")
        tools = data["servers"]["agent-comm"]["tools"]
        names = [t["name"] for t in tools]
        assert "comm_send" in names

    def test_memory_store_exists(self):
        data = load_json("testing/mock_servers.json")
        tools = data["servers"]["minna-memory"]["tools"]
        names = [t["name"] for t in tools]
        assert "memory_store" in names


# --- Fixture: make_mock_router ---

class TestMakeMockRouter:
    def test_creates_router(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        assert isinstance(router, MCPRouter)

    def test_is_discovered(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        assert router._discovered is True

    def test_has_three_servers(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        assert len(router.servers) == 3

    def test_servers_are_discovered(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        for name, info in router.servers.items():
            assert info.discovered, f"Server '{name}' not discovered"

    def test_servers_have_tools(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        total_tools = sum(len(s.tools) for s in router.servers.values())
        assert total_tools == 9  # 3 + 3 + 3

    def test_tool_server_names_set(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        for sname, info in router.servers.items():
            for tool in info.tools:
                assert tool.server_name == sname, (
                    f"Tool '{tool.name}' has wrong server_name: {tool.server_name}"
                )

    def test_works_with_scorer(self):
        router = make_mock_router(MCPRouter, ServerInfo, ToolInfo)
        scorer = ToolScorer(router)
        scorer.build_index()
        results = scorer.score("send message", max_results=3)
        assert len(results) > 0


# --- Fixture: make_mock_router_with_timestamps ---

class TestMakeMockRouterWithTimestamps:
    def test_has_timestamps(self):
        router = make_mock_router_with_timestamps(MCPRouter, ServerInfo, ToolInfo)
        for name, info in router.servers.items():
            assert info.last_discovered_at != "", f"Server '{name}' has no timestamp"

    def test_custom_timestamp(self):
        ts = "2026-01-01T00:00:00+00:00"
        router = make_mock_router_with_timestamps(MCPRouter, ServerInfo, ToolInfo, timestamp=ts)
        for info in router.servers.values():
            assert info.last_discovered_at == ts

    def test_still_has_tools(self):
        router = make_mock_router_with_timestamps(MCPRouter, ServerInfo, ToolInfo)
        total = sum(len(s.tools) for s in router.servers.values())
        assert total == 9


# --- Fixture: make_single_tool ---

class TestMakeSingleTool:
    def test_default_tool(self):
        tool = make_single_tool(ToolInfo)
        assert tool.name == "test_tool"
        assert tool.description == "A test tool"
        assert tool.server_name == "test-server"

    def test_custom_tool(self):
        tool = make_single_tool(ToolInfo, name="my_tool", description="Does stuff", server_name="my-server")
        assert tool.name == "my_tool"
        assert tool.description == "Does stuff"
        assert tool.server_name == "my-server"

    def test_with_schema(self):
        schema = {"type": "object", "properties": {"x": {"type": "string"}}}
        tool = make_single_tool(ToolInfo, input_schema=schema)
        assert tool.input_schema == schema

    def test_with_annotations(self):
        ann = {"readOnlyHint": True}
        tool = make_single_tool(ToolInfo, annotations=ann)
        assert tool.annotations == ann


# --- Fixture: make_single_server ---

class TestMakeSingleServer:
    def test_default_server(self):
        server = make_single_server(ServerInfo, ToolInfo)
        assert server.name == "test-server"
        assert server.discovered is True
        assert len(server.tools) == 0

    def test_with_tools(self):
        server = make_single_server(
            ServerInfo, ToolInfo, name="my-server",
            tools=[("tool_a", "Tool A"), ("tool_b", "Tool B")]
        )
        assert len(server.tools) == 2
        assert server.tools[0].name == "tool_a"
        assert server.tools[1].server_name == "my-server"

    def test_with_error(self):
        server = make_single_server(ServerInfo, ToolInfo, error="Connection refused")
        assert server.error == "Connection refused"

    def test_undiscovered(self):
        server = make_single_server(ServerInfo, ToolInfo, discovered=False)
        assert server.discovered is False
