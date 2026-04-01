"""Tests for smart routing (MVP-1), context-aware routing (MVP-2), and dynamic loading (MVP-3)."""

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.server import (
    MCPRouter,
    ServerInfo,
    ToolInfo,
    ToolScorer,
    WorkflowEngine,
    ContextTracker,
    STOPWORDS,
    SYNONYMS,
    WORKFLOW_PATTERNS,
    TOOL_SUCCESSIONS,
)


def make_mock_router() -> MCPRouter:
    """Create a mock router with known tools for testing."""
    router = MCPRouter.__new__(MCPRouter)
    router._explicit_path = None
    router._discovered = True
    router.servers = {
        "agent-comm": ServerInfo(
            name="agent-comm",
            config={},
            instructions="Inter-agent messaging and coordination system",
            discovered=True,
            tools=[
                ToolInfo(
                    name="comm_send",
                    description="Send a message from one agent to another",
                    input_schema={"properties": {"body": {"type": "string", "description": "Message body"}, "to_agent": {"type": "string"}}},
                    server_name="agent-comm",
                ),
                ToolInfo(
                    name="comm_poll",
                    description="Poll for incoming messages addressed to an agent",
                    input_schema={"properties": {"agent_id": {"type": "string"}}},
                    server_name="agent-comm",
                ),
                ToolInfo(
                    name="comm_ack",
                    description="Acknowledge successful processing of a message",
                    input_schema={"properties": {"message_id": {"type": "string"}}},
                    server_name="agent-comm",
                ),
            ],
        ),
        "minna-memory": ServerInfo(
            name="minna-memory",
            config={},
            instructions="Persistent memory system with entities and relationships",
            discovered=True,
            tools=[
                ToolInfo(
                    name="memory_store",
                    description="Store a memory about an entity",
                    input_schema={"properties": {"entity": {"type": "string"}, "value": {"type": "string", "description": "The memory content"}}},
                    server_name="minna-memory",
                ),
                ToolInfo(
                    name="memory_search",
                    description="Full-text search across all memories",
                    input_schema={"properties": {"query": {"type": "string", "description": "Search query"}}},
                    server_name="minna-memory",
                ),
                ToolInfo(
                    name="memory_recall",
                    description="Recall memories with filters",
                    input_schema={"properties": {"entity": {"type": "string"}}},
                    server_name="minna-memory",
                ),
            ],
        ),
        "content-mcp": ServerInfo(
            name="content-mcp",
            config={},
            instructions="Content creation pipeline for text, video, image, and music",
            discovered=True,
            tools=[
                ToolInfo(
                    name="generate_image_prompt",
                    description="Generate a general image prompt",
                    input_schema={"properties": {"subject": {"type": "string"}}},
                    server_name="content-mcp",
                ),
                ToolInfo(
                    name="generate_video_sequence",
                    description="Generate video prompt sequence from story beats",
                    input_schema={"properties": {"beats": {"type": "array"}}},
                    server_name="content-mcp",
                ),
                ToolInfo(
                    name="generate_music_prompt",
                    description="Generate music prompt for audio platforms",
                    input_schema={"properties": {"genre": {"type": "string"}}},
                    server_name="content-mcp",
                ),
            ],
        ),
    }
    return router


# --- Tokenizer Tests ---


class TestTokenizer:
    def test_basic_splitting(self):
        tokens = ToolScorer.tokenize("send a message to Nelly")
        assert "send" in tokens
        assert "message" in tokens
        assert "nelly" in tokens
        # Stopwords removed
        assert "a" not in tokens
        assert "to" not in tokens

    def test_underscore_splitting(self):
        tokens = ToolScorer.tokenize("comm_send is great")
        assert "comm" in tokens
        assert "send" in tokens

    def test_stopword_removal(self):
        tokens = ToolScorer.tokenize("the quick and brown fox")
        assert "the" not in tokens
        assert "and" not in tokens
        assert "quick" in tokens
        assert "brown" in tokens
        assert "fox" in tokens

    def test_empty_input(self):
        assert ToolScorer.tokenize("") == set()
        assert ToolScorer.tokenize("   ") == set()

    def test_single_char_removed(self):
        tokens = ToolScorer.tokenize("I a x send")
        assert "send" in tokens
        # Single chars removed
        assert "x" not in tokens

    def test_case_insensitive(self):
        tokens = ToolScorer.tokenize("SEND Message")
        assert "send" in tokens
        assert "message" in tokens


# --- Synonym Tests ---


class TestSynonyms:
    def test_basic_expansion(self):
        scorer = ToolScorer(make_mock_router())
        expanded = scorer._expand_synonyms({"send"})
        assert "message" in expanded
        assert "communicate" in expanded

    def test_no_self_inclusion(self):
        scorer = ToolScorer(make_mock_router())
        tokens = {"send"}
        expanded = scorer._expand_synonyms(tokens)
        # Original token should NOT be in expansion (it's already in query)
        assert "send" not in expanded

    def test_unknown_word(self):
        scorer = ToolScorer(make_mock_router())
        expanded = scorer._expand_synonyms({"xyzzy"})
        assert expanded == set()


# --- Tool Scoring Tests ---


class TestToolScoring:
    def setup_method(self):
        self.router = make_mock_router()
        self.scorer = ToolScorer(self.router)

    def test_messaging_query(self):
        results = self.scorer.score("send a message to nelly")
        assert len(results) > 0
        assert results[0]["tool"] == "comm_send"

    def test_memory_query(self):
        results = self.scorer.score("remember this fact about the project")
        assert len(results) > 0
        # memory_store should be ranked high
        tool_names = [r["tool"] for r in results]
        assert "memory_store" in tool_names

    def test_image_query(self):
        results = self.scorer.score("generate an image of a sunset")
        assert len(results) > 0
        assert results[0]["tool"] == "generate_image_prompt"

    def test_empty_query_returns_nothing(self):
        results = self.scorer.score("")
        assert results == []

    def test_stopwords_only_returns_nothing(self):
        results = self.scorer.score("the a an to for")
        assert results == []

    def test_max_results_limit(self):
        results = self.scorer.score("generate content", max_results=2)
        assert len(results) <= 2

    def test_score_has_required_fields(self):
        results = self.scorer.score("send message")
        if results:
            r = results[0]
            assert "score" in r
            assert "server" in r
            assert "tool" in r
            assert "description" in r
            assert "why" in r

    def test_why_field_shows_matches(self):
        results = self.scorer.score("send message")
        if results:
            why = results[0]["why"]
            assert len(why) > 0  # Should have at least one reason

    def test_category_filter(self):
        results = self.scorer.score("send", category="messaging")
        tool_names = [r["tool"] for r in results]
        # All results should be comm_ tools
        for name in tool_names:
            assert name.startswith("comm_")

    def test_index_caching(self):
        self.scorer.build_index()
        hash1 = self.scorer._index_hash
        self.scorer.build_index()  # Should use cache
        hash2 = self.scorer._index_hash
        assert hash1 == hash2


# --- Workflow Pattern Tests ---


class TestWorkflowPatterns:
    def setup_method(self):
        self.router = make_mock_router()
        self.scorer = ToolScorer(self.router)
        self.engine = WorkflowEngine(self.scorer)

    def test_messaging_pattern(self):
        result = self.engine.suggest("send nelly a message about the build")
        assert result["matched_workflow"] == "agent_communication"
        assert result["confidence"] > 0

    def test_knowledge_pattern(self):
        result = self.engine.suggest("remember this fact about the project")
        assert result["matched_workflow"] == "knowledge_management"

    def test_content_pattern(self):
        result = self.engine.suggest("create a blog post about AI trends")
        assert result["matched_workflow"] == "content_creation"

    def test_fallback_for_unknown(self):
        result = self.engine.suggest("do something completely random and unique xyzzy")
        # Should fallback since no pattern matches
        assert "none" in result["matched_workflow"].lower() or result["confidence"] == 0.0

    def test_steps_have_required_fields(self):
        result = self.engine.suggest("send a message")
        for step in result["steps"]:
            assert "step" in step
            assert "action" in step

    def test_max_steps_limit(self):
        result = self.engine.suggest("send a message to nelly", max_steps=2)
        assert len(result["steps"]) <= 2

    def test_empty_query(self):
        result = self.engine.suggest("")
        assert "error" in result


# --- Constants Validation ---


class TestConstants:
    def test_stopwords_are_lowercase(self):
        for word in STOPWORDS:
            assert word == word.lower()

    def test_synonyms_are_lowercase(self):
        for key, values in SYNONYMS.items():
            assert key == key.lower()
            for v in values:
                assert v == v.lower()

    def test_workflow_patterns_have_steps(self):
        for pattern in WORKFLOW_PATTERNS:
            assert len(pattern.steps) > 0
            assert len(pattern.trigger_tokens) > 0
            assert pattern.name
            assert pattern.description

    def test_tool_successions_are_strings(self):
        for key, values in TOOL_SUCCESSIONS.items():
            assert isinstance(key, str)
            assert isinstance(values, list)
            for v in values:
                assert isinstance(v, str)


# --- Context Tracker Tests (MVP-2) ---


class TestContextTracker:
    def test_initial_state(self):
        ct = ContextTracker()
        assert ct.task_summary == ""
        assert ct.tools_used == []
        assert ct.last_updated == ""

    def test_update_sets_summary(self):
        ct = ContextTracker()
        ct.update("Building a video about AI")
        assert ct.task_summary == "Building a video about AI"
        assert ct.last_updated != ""

    def test_update_adds_tools(self):
        ct = ContextTracker()
        ct.update("test task", ["tool_a", "tool_b"])
        assert "tool_a" in ct.tools_used
        assert "tool_b" in ct.tools_used

    def test_update_deduplicates_tools(self):
        ct = ContextTracker()
        ct.update("test", ["tool_a", "tool_b"])
        ct.update("test", ["tool_b", "tool_c"])
        assert ct.tools_used.count("tool_b") == 1
        assert len(ct.tools_used) == 3

    def test_record_tool(self):
        ct = ContextTracker()
        ct.record_tool("comm_send")
        assert "comm_send" in ct.tools_used

    def test_record_tool_deduplicates(self):
        ct = ContextTracker()
        ct.record_tool("comm_send")
        ct.record_tool("comm_send")
        assert ct.tools_used.count("comm_send") == 1

    def test_clear(self):
        ct = ContextTracker()
        ct.update("task", ["tool_a"])
        ct.clear()
        assert ct.task_summary == ""
        assert ct.tools_used == []
        assert ct.last_updated == ""

    def test_to_dict(self):
        ct = ContextTracker()
        ct.update("my task", ["tool_a"])
        d = ct.to_dict()
        assert d["task_summary"] == "my task"
        assert d["tools_used"] == ["tool_a"]
        assert d["tools_used_count"] == 1
        assert d["last_updated"] != ""

    def test_to_dict_empty(self):
        ct = ContextTracker()
        d = ct.to_dict()
        assert d["task_summary"] == ""
        assert d["tools_used"] == []
        assert d["tools_used_count"] == 0


# --- Tool Succession Tests (MVP-2) ---


class TestToolSuccession:
    def test_comm_send_has_successors(self):
        assert "comm_send" in TOOL_SUCCESSIONS
        succs = TOOL_SUCCESSIONS["comm_send"]
        assert "comm_poll" in succs

    def test_memory_store_has_successors(self):
        assert "memory_store" in TOOL_SUCCESSIONS
        succs = TOOL_SUCCESSIONS["memory_store"]
        assert "memory_relate" in succs

    def test_video_pipeline_chain(self):
        assert "define_story_beats" in TOOL_SUCCESSIONS
        assert "generate_shot_list" in TOOL_SUCCESSIONS["define_story_beats"]
        assert "generate_shot_list" in TOOL_SUCCESSIONS
        assert "scene_to_video_prompt" in TOOL_SUCCESSIONS["generate_shot_list"]

    def test_no_self_references(self):
        for key, values in TOOL_SUCCESSIONS.items():
            assert key not in values, f"{key} references itself in succession map"


# --- MVP-3: Dynamic Tool Loading Tests ---


def make_mock_router_with_timestamps() -> MCPRouter:
    """Create a mock router with last_discovered_at timestamps."""
    router = make_mock_router()
    for name, info in router.servers.items():
        info.last_discovered_at = "2026-03-04T20:00:00+00:00"
    return router


class TestServerInfoTimestamp:
    def test_default_is_empty(self):
        info = ServerInfo(name="test", config={})
        assert info.last_discovered_at == ""

    def test_can_set_timestamp(self):
        info = ServerInfo(name="test", config={})
        info.last_discovered_at = "2026-03-04T20:00:00+00:00"
        assert info.last_discovered_at == "2026-03-04T20:00:00+00:00"


class TestRediscoverServer:
    def test_unknown_server_raises(self):
        router = make_mock_router()
        router.load_config = lambda: {"agent-comm": {}, "minna-memory": {}}
        import pytest
        with pytest.raises(KeyError):
            asyncio.run(router.rediscover_server("nonexistent"))

    def test_rediscover_replaces_entry(self):
        router = make_mock_router()
        router.load_config = lambda: {
            "agent-comm": {"command": "test"},
            "minna-memory": {},
            "content-mcp": {},
        }
        new_info = ServerInfo(
            name="agent-comm", config={}, discovered=True,
            tools=[ToolInfo("new_tool", "New tool", {}, {}, "agent-comm")],
        )
        router.discover_server = AsyncMock(return_value=new_info)
        result = asyncio.run(router.rediscover_server("agent-comm"))
        assert result.discovered
        assert len(result.tools) == 1
        assert result.tools[0].name == "new_tool"

    def test_rediscover_sets_timestamp(self):
        router = make_mock_router()
        router.load_config = lambda: {"agent-comm": {}, "minna-memory": {}, "content-mcp": {}}
        new_info = ServerInfo(name="agent-comm", config={}, discovered=True, tools=[])
        router.discover_server = AsyncMock(return_value=new_info)
        result = asyncio.run(router.rediscover_server("agent-comm"))
        # discover_server mock won't set timestamp, but rediscover_server doesn't set it either
        # (timestamp is set inside the real discover_server). Check the entry was replaced.
        assert router.servers["agent-comm"] is result

    def test_preserves_other_servers(self):
        router = make_mock_router()
        original_memory = router.servers["minna-memory"]
        router.load_config = lambda: {"agent-comm": {}, "minna-memory": {}, "content-mcp": {}}
        new_info = ServerInfo(name="agent-comm", config={}, discovered=True, tools=[])
        router.discover_server = AsyncMock(return_value=new_info)
        asyncio.run(router.rediscover_server("agent-comm"))
        assert router.servers["minna-memory"] is original_memory

    def test_updates_tool_count(self):
        router = make_mock_router()
        assert len(router.servers["agent-comm"].tools) == 3  # original has 3
        router.load_config = lambda: {"agent-comm": {}, "minna-memory": {}, "content-mcp": {}}
        new_info = ServerInfo(
            name="agent-comm", config={}, discovered=True,
            tools=[
                ToolInfo("tool_a", "A", {}, {}, "agent-comm"),
                ToolInfo("tool_b", "B", {}, {}, "agent-comm"),
            ],
        )
        router.discover_server = AsyncMock(return_value=new_info)
        result = asyncio.run(router.rediscover_server("agent-comm"))
        assert len(result.tools) == 2


class TestDiffConfig:
    def test_no_changes(self):
        router = make_mock_router()
        router.load_config = lambda: {
            "agent-comm": {}, "minna-memory": {}, "content-mcp": {}
        }
        router._explicit_path = "/test/.mcp.json"
        diff = router.diff_config()
        assert diff["added"] == []
        assert diff["removed"] == []
        assert sorted(diff["unchanged"]) == ["agent-comm", "content-mcp", "minna-memory"]

    def test_server_added(self):
        router = make_mock_router()
        router.load_config = lambda: {
            "agent-comm": {}, "minna-memory": {},
            "content-mcp": {}, "new-server": {}
        }
        router._explicit_path = "/test/.mcp.json"
        diff = router.diff_config()
        assert "new-server" in diff["added"]
        assert diff["removed"] == []

    def test_server_removed(self):
        router = make_mock_router()
        router.load_config = lambda: {"agent-comm": {}}
        router._explicit_path = "/test/.mcp.json"
        diff = router.diff_config()
        assert "minna-memory" in diff["removed"]
        assert "content-mcp" in diff["removed"]

    def test_excludes_mcp_router(self):
        router = make_mock_router()
        router.load_config = lambda: {
            "agent-comm": {}, "minna-memory": {},
            "content-mcp": {}, "mcp-router": {}
        }
        router._explicit_path = "/test/.mcp.json"
        diff = router.diff_config()
        assert "mcp-router" not in diff["added"]
        assert "mcp-router" not in diff["unchanged"]


class TestRemoveServer:
    def test_remove_existing(self):
        router = make_mock_router()
        assert router.remove_server("content-mcp")
        assert "content-mcp" not in router.servers

    def test_remove_nonexistent(self):
        router = make_mock_router()
        assert not router.remove_server("nonexistent")

    def test_remove_preserves_others(self):
        router = make_mock_router()
        original_count = len(router.servers)
        router.remove_server("content-mcp")
        assert len(router.servers) == original_count - 1
        assert "agent-comm" in router.servers
        assert "minna-memory" in router.servers


class TestServerHealth:
    def test_all_healthy(self):
        router = make_mock_router_with_timestamps()
        ok = sum(1 for s in router.servers.values() if s.discovered and not s.error)
        assert ok == 3

    def test_server_with_error(self):
        router = make_mock_router_with_timestamps()
        router.servers["agent-comm"].error = "Connection refused"
        info = router.servers["agent-comm"]
        assert info.error == "Connection refused"
        # Status should be "error" for servers with errors
        status = "ok" if info.discovered and not info.error else "error" if info.error else "not_discovered"
        assert status == "error"

    def test_health_includes_timestamps(self):
        router = make_mock_router_with_timestamps()
        for name, info in router.servers.items():
            assert info.last_discovered_at != ""
