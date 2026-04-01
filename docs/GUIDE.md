# MCP Meta-Router — User Guide

**Version:** 0.4.0 (MVP-3)
**Last Updated:** 2026-03-05

---

## What Is This?

The MCP Meta-Router (Tool Compass) is a read-only MCP server that discovers, indexes, and recommends tools from all your other MCP servers. It helps answer: *"Which tool should I use for this task?"* Now includes MVP-2 (Context-Aware Routing) and MVP-3 (Dynamic Tool Loading) features.

It does **not** proxy or execute tool calls — it advises, and you call the tools yourself.

---

## Quick Start

### Prerequisites

- Python 3.12+
- A `.mcp.json` config file listing your MCP servers

### Installation

```bash
cd ~/projects/mcp-router
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Add to Your MCP Config

```json
{
  "mcpServers": {
    "mcp-router": {
      "command": "bash",
      "args": ["-c", "cd ~/projects/mcp-router && .venv/bin/python -m src.server"],
      "env": {
        "MCP_ROUTER_CONFIG": "/path/to/.mcp.json"
      }
    }
  }
}
```

### Run Standalone

```bash
MCP_ROUTER_CONFIG="/path/to/.mcp.json" python -m src.server
```

---

## Tools Reference

### Discovery (MVP-0)

#### `list_available_servers()`

Get a quick overview of all configured MCP servers.

**Example call:**
```
list_available_servers()
```

**Example output:**
```json
{
  "server_count": 13,
  "total_tools": 142,
  "servers": [
    {
      "name": "agent-comm",
      "discovered": true,
      "tools_count": 14,
      "has_instructions": true,
      "server_version": "1.26.0"
    },
    {
      "name": "content-mcp",
      "discovered": true,
      "tools_count": 38,
      "has_instructions": false,
      "server_version": "2.14.5"
    }
  ]
}
```

---

#### `list_all_tools(keyword="")`

Search across all tools by keyword. Case-insensitive, matches against tool name and description.

**Example call:**
```
list_all_tools(keyword="image")
```

**Example output:**
```json
{
  "keyword": "image",
  "matches": 5,
  "tools": [
    {
      "server": "content-mcp",
      "tool": "scene_to_image_prompt",
      "description": "Convert scene info to image prompt"
    },
    {
      "server": "content-mcp",
      "tool": "generate_image_prompt",
      "description": "Generate a general image prompt"
    },
    {
      "server": "content-mcp",
      "tool": "format_image_prompt",
      "description": "Optimize prompt for image platform"
    },
    {
      "server": "content-mcp",
      "tool": "generate_image_variations",
      "description": "Generate prompt variations with different styles"
    },
    {
      "server": "content-mcp",
      "tool": "get_image_platform_info",
      "description": "Get image platform capabilities"
    }
  ]
}
```

---

#### `describe_server(server_name)`

Deep-dive into a specific server's full capabilities, including all tools with input schemas, prompts, resources, and server instructions.

**Example call:**
```
describe_server(server_name="agent-comm")
```

**Example output (truncated):**
```json
{
  "name": "agent-comm",
  "discovered": true,
  "server_version": "1.26.0",
  "instructions": "Inter-agent messaging system...",
  "capabilities": { "tools": true, "prompts": false, "resources": false },
  "tools": [
    {
      "name": "comm_send",
      "description": "Send a message from one agent to another",
      "input_schema": {
        "properties": {
          "from_agent": { "type": "string" },
          "to_agent": { "type": "string" },
          "body": { "type": "string" }
        },
        "required": ["from_agent", "to_agent", "body"]
      },
      "annotations": { "readOnlyHint": false }
    }
  ]
}
```

---

#### `refresh_discovery()`

Force re-scan of all servers. Use after adding, removing, or updating MCP servers.

**Example call:**
```
refresh_discovery()
```

**Example output:**
```json
{
  "status": "refresh complete",
  "servers_discovered": 13,
  "servers_failed": 3,
  "total_tools": 142
}
```

---

### Smart Routing (MVP-1)

#### `recommend_tools(task_description, max_results=10)`

Given a natural language description of what you want to do, returns a ranked list of tool recommendations with scores and reasoning.

**How scoring works:**
- Tool name match: **3.0x** weight (strongest signal)
- Description match: **1.5x** weight
- Parameter name/description match: **1.0x** weight
- Server name/instructions match: **0.5x** weight
- Synonym expansion at **0.5x** (e.g., "send" also matches "message", "communicate")
- Substring match bonus: **0.8x** (catches partial matches like "msg" in "message")
- Scores are normalized by query length

**Example call:**
```
recommend_tools(task_description="send a message to Nelly about the build results")
```

**Example output:**
```json
{
  "task": "send a message to Nelly about the build results",
  "results_count": 5,
  "recommendations": [
    {
      "rank": 1,
      "score": 4.17,
      "server": "agent-comm",
      "tool": "comm_send",
      "description": "Send a message from one agent to another",
      "why": "name:send, name:message, desc:send, desc:message"
    },
    {
      "rank": 2,
      "score": 2.33,
      "server": "agent-comm",
      "tool": "comm_poll",
      "description": "Poll for incoming messages addressed to an agent",
      "why": "desc:message, synonym:communicate"
    },
    {
      "rank": 3,
      "score": 1.85,
      "server": "agent-comm",
      "tool": "comm_discover_agents",
      "description": "Discover registered agents by capability",
      "why": "synonym:nelly"
    }
  ]
}
```

**More examples:**

| Query | Top Result | Score |
|-------|-----------|-------|
| `"remember this fact about the project"` | `memory_store` | 3.2 |
| `"generate an image of a sunset"` | `generate_image_prompt` | 4.5 |
| `"analyze content for themes"` | `analyze_content` | 3.8 |
| `"create a video about AI"` | `scene_to_video_prompt` | 2.9 |
| `"build an MCP server from logs"` | `run_pipeline` | 3.1 |
| `"check if a server is MCP compliant"` | `check_server` | 3.4 |

---

#### `get_workflow(task_description, max_steps=5)`

Suggests a multi-step workflow using tools across servers. Matches against 11 predefined workflow patterns, or falls back to top-ranked individual tools.

**Available workflow patterns:**

| Pattern | Trigger Keywords | Steps |
|---------|-----------------|-------|
| `content_creation` | create, generate, write, blog, post, story, content, article, prompt | 5 |
| `video_production` | video, film, movie, clip, shot, cinematic | 4 |
| `image_generation` | image, picture, photo, visual, illustration | 3 |
| `music_creation` | music, audio, song, sound, suno | 3 |
| `agent_communication` | message, nelly, send, communicate, agent, tell, ping | 5 |
| `knowledge_management` | remember, store, recall, knowledge, memory, fact, learn, entity | 4 |
| `mcp_server_development` | build, mcp, server, pattern, tool | 5 |
| `project_showcase` | showcase, demo, present, portfolio, exhibit | 4 |
| `documentation_generation` | document, manual, docs, readme, documentation | 4 |
| `task_automation` | automate, loop, batch, schedule, repeat, monitor, queue | 4 |
| `session_handover` | handover, session, continuity, resume | 3 |

**Example call:**
```
get_workflow(task_description="create a video about machine learning trends")
```

**Example output:**
```json
{
  "task": "create a video about machine learning trends",
  "matched_workflow": "video_production",
  "workflow_description": "Video pipeline: story beats, shot list, video prompt, platform format",
  "confidence": 0.33,
  "steps": [
    {
      "step": 1,
      "action": "Create story beats or scene template",
      "category": "content_narrative",
      "server": "content-mcp",
      "tool": "define_story_beats",
      "tool_description": "Generate story beats for a narrative"
    },
    {
      "step": 2,
      "action": "Generate shot list",
      "category": "content_video",
      "server": "content-mcp",
      "tool": "generate_shot_list",
      "tool_description": "Generate cinematic shot list for a scene"
    },
    {
      "step": 3,
      "action": "Convert scene to video prompt",
      "category": "content_video",
      "server": "content-mcp",
      "tool": "scene_to_video_prompt",
      "tool_description": "Convert scene info to video prompt"
    },
    {
      "step": 4,
      "action": "Format for target platform",
      "category": "content_video",
      "server": "content-mcp",
      "tool": "format_video_prompt",
      "tool_description": "Optimize prompt for specific video platform"
    }
  ],
  "notes": "Tools are advisory — call them yourself via MCP. The meta-router does not proxy tool calls."
}
```

**Fallback behavior:** If no workflow pattern matches (confidence < 0.15), the engine falls back to returning the top-N individually scored tools as sequential steps.

---

### Context-Aware Routing (MVP-2)

#### `update_context(task_summary, tools_used=[])`

Tell the router what you're working on. This is session-scoped (resets on server restart).

**Example call:**
```
update_context(
  task_summary="Building a video about machine learning trends",
  tools_used=["define_story_beats"]
)
```

**Example output:**
```json
{
  "status": "context updated",
  "context": {
    "task_summary": "Building a video about machine learning trends",
    "tools_used": ["define_story_beats"],
    "tools_used_count": 1,
    "last_updated": "2026-03-04T21:30:00+00:00"
  }
}
```

---

#### `suggest_next_tool(last_tool_used="", max_results=5)`

Get context-aware suggestions for what tool to use next. Uses two signals:
1. **Tool succession map** — 40+ hardcoded "after X, consider Y" pairs derived from workflow pipelines
2. **Context scoring** — re-scores tools against your current task summary

**Example call:**
```
suggest_next_tool(last_tool_used="define_story_beats")
```

**Example output:**
```json
{
  "last_tool_used": "define_story_beats",
  "has_context": true,
  "signals_used": ["succession from define_story_beats", "context scoring"],
  "suggestions_count": 3,
  "suggestions": [
    {
      "tool": "generate_shot_list",
      "server": "content-mcp",
      "description": "Generate cinematic shot list for a scene",
      "reason": "succession: typically follows define_story_beats",
      "source": "succession"
    },
    {
      "tool": "create_scene_template",
      "server": "content-mcp",
      "description": "Create a scene template for content",
      "reason": "succession: typically follows define_story_beats",
      "source": "succession"
    },
    {
      "tool": "scene_to_video_prompt",
      "server": "content-mcp",
      "description": "Convert scene info to video prompt",
      "reason": "context match: desc:video, name:scene",
      "source": "context"
    }
  ]
}
```

**Key succession chains:**

| After | Suggest |
|-------|---------|
| `comm_send` | `comm_message_status`, `comm_poll` |
| `comm_poll` | `comm_ack` |
| `memory_search` | `memory_store`, `memory_add_entity` |
| `memory_store` | `memory_relate`, `memory_recall` |
| `define_story_beats` | `generate_shot_list`, `create_scene_template` |
| `generate_shot_list` | `scene_to_video_prompt` |
| `generate_image_prompt` | `format_image_prompt`, `generate_image_variations` |
| `generate_mcp` | `validate_mcp` |
| `check_server` | `suggest_fixes` |
| `init_showcase` | `extract_content` |
| `generate_demo` | `validate_showcase` |

---

#### `get_context()`

View current session context state.

**Example output (no context set):**
```json
{
  "has_context": false,
  "context": {
    "task_summary": "",
    "tools_used": [],
    "tools_used_count": 0,
    "last_updated": ""
  },
  "hint": "Call update_context(task_summary='...') to set session context."
}
```

---

### Dynamic Tool Loading (MVP-3)

#### `reload_server(server_name)`

Re-discover a single MCP server without refreshing all servers. Much faster than `refresh_discovery()` when you know which server changed.

**Example call:**
```
reload_server(server_name="agent-comm")
```

**Example output:**
```json
{
  "status": "reload complete",
  "server": "agent-comm",
  "discovered": true,
  "tools_count": 14,
  "prompts_count": 0,
  "resources_count": 0,
  "last_discovered_at": "2026-03-04T22:15:00+00:00"
}
```

**Error case (server not in config):**
```json
{
  "error": "Server 'nonexistent' not found in config",
  "available_servers": ["agent-comm", "content-mcp", "minna-memory", "..."]
}
```

---

#### `reload_config()`

Re-read `.mcp.json` and sync the server list. Discovers new servers, removes deleted ones.

**Example call:**
```
reload_config()
```

**Example output:**
```json
{
  "status": "config reloaded",
  "config_path": "/mnt/c/temp/myprojects/Clawdbot-WSL/.mcp.json",
  "servers_added": [
    {
      "name": "new-server",
      "discovered": true,
      "tools_count": 5,
      "error": null
    }
  ],
  "servers_removed": ["old-server"],
  "servers_unchanged": 12,
  "total_servers": 13,
  "total_tools": 150
}
```

---

#### `get_server_health()`

Show per-server health status including discovery state and timing.

**Example call:**
```
get_server_health()
```

**Example output:**
```json
{
  "server_count": 15,
  "healthy": 13,
  "unhealthy": 2,
  "servers": [
    {
      "name": "agent-comm",
      "status": "ok",
      "discovered": true,
      "tools_count": 14,
      "prompts_count": 0,
      "resources_count": 0,
      "last_discovered_at": "2026-03-04T22:15:00+00:00",
      "server_version": "1.26.0"
    },
    {
      "name": "agger-mcp",
      "status": "error",
      "discovered": false,
      "tools_count": 0,
      "prompts_count": 0,
      "resources_count": 0,
      "last_discovered_at": "(never)",
      "server_version": "",
      "error": "Connection timed out (30s)"
    }
  ]
}
```

---

## Architecture

```
LLM (any MCP-compatible model host)
  |
  v
mcp-router (this server)
  Tools: list_available_servers, list_all_tools, describe_server,
         refresh_discovery, recommend_tools, get_workflow,
         update_context, suggest_next_tool, get_context,
         reload_server, reload_config, get_server_health
  Internal: ToolScorer (keyword index), WorkflowEngine (pattern matcher),
            ContextTracker (session state), TOOL_SUCCESSIONS (dependency map)
  |
  +--> MCP Server 1 (agent-comm: 14 tools)
  +--> MCP Server 2 (minna-memory: 16 tools)
  +--> MCP Server 3 (content-mcp: 38 tools)
  +--> ...
  +--> MCP Server N
```

**Key design choices:**
- **Advisor-only** — never proxies or executes tools on your behalf
- **Zero runtime dependencies** beyond FastMCP and MCP SDK
- **Lazy discovery** — connects to servers on first tool call, then caches
- **WSL-aware** — auto-translates `wsl -d Nelly -e bash -c "..."` commands when running inside WSL
- **Cache invalidation** — index rebuilds automatically when server/tool counts change
- **Session-scoped context** — context resets on server restart, no persistent state
- **Dynamic reload** — single-server refresh and config hot-reload without restart

---

## Template Libraries

The `templates/` directory contains configurable JSON files that control scoring behaviour, workflow patterns, server config, and testing infrastructure. These files are loaded at startup and allow customisation without code changes.

| Directory | Purpose |
|-----------|---------|
| `templates/scoring/` | Keyword weights, stopwords, synonyms, category definitions |
| `templates/workflows/` | Workflow patterns and tool succession maps |
| `templates/config/` | MCP server config and pyproject.toml templates |
| `templates/testing/` | Test fixtures and mock server definitions |

See `templates/README.md` for full details on each file and how to extend them.

---

## Roadmap

| Phase | Name | Status | Description |
|-------|------|--------|-------------|
| MVP-0 | Discovery & Inventory | **Done** | list_available_servers, list_all_tools, describe_server, refresh_discovery |
| MVP-1 | Smart Routing | **Done** | recommend_tools, get_workflow (keyword scoring + workflow patterns) |
| MVP-2 | Context-Aware Routing | **Done** | update_context, suggest_next_tool, get_context (succession map + context tracking) |
| MVP-3 | Dynamic Tool Loading | **Done** | reload_server, reload_config, get_server_health (single-server refresh + config hot-reload) |

---

## Testing

```bash
# Run all tests
pytest tests/ -v

# Current test suite (152 tests across 5 test files):
#
# test_scoring.py (60 tests — original):
# - TestTokenizer (6): splitting, stopwords, case, empty input
# - TestSynonyms (3): expansion, self-exclusion, unknown words
# - TestToolScoring (10): queries, limits, fields, categories, caching
# - TestWorkflowPatterns (7): pattern matching, fallback, steps, limits
# - TestConstants (4): validation of stopwords, synonyms, patterns, successions
# - TestContextTracker (9): update, record, dedup, clear, serialization
# - TestToolSuccession (4): chains, self-reference check
# - TestServerInfoTimestamp (2): default value, setting timestamps
# - TestRediscoverServer (5): replace entry, timestamp, unknown server, preservation, tool count
# - TestDiffConfig (4): no changes, added, removed, mcp-router exclusion
# - TestRemoveServer (3): existing, nonexistent, preservation
# - TestServerHealth (3): all healthy, error state, timestamps
#
# test_templates_config.py (17 tests — new): validates template config loading
# test_templates_fixtures.py (26 tests — new): validates test fixtures/mock servers
# test_templates_scoring.py (26 tests — new): validates scoring templates
# test_templates_workflows.py (23 tests — new): validates workflow patterns
#
# Note: 92 new template tests added in commit 0c876c3
```

---

## Troubleshooting

**No servers discovered:**
- Check `MCP_ROUTER_CONFIG` points to a valid `.mcp.json`
- Run `refresh_discovery()` to force a re-scan
- Check server logs for connection/timeout errors

**recommend_tools returns empty results:**
- Try broader keywords (e.g., "image" instead of "dall-e")
- Check that `list_all_tools()` shows tools — if empty, discovery hasn't run

**Stale results after server changes:**
- Use `reload_server(server_name="...")` to refresh a single server
- Use `reload_config()` to pick up config file changes
- Call `refresh_discovery()` for a full re-scan
- If the MCP router process itself was restarted, discovery runs fresh on first call

**Diagnosing server issues:**
- Use `get_server_health()` to see per-server status and errors
- Check `last_discovered_at` timestamps to see when each server was last refreshed
