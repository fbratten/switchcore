---
title: Data Models
section: 03-architecture
order: 2
generated: 2026-03-05T17:12:58.012153
---
# Data Models

Key data structures and models used in the project.


## Classes from MCP Meta-Router (Tool Compass) — MVP-3

### `ToolInfo`


### `PromptInfo`


### `ResourceInfo`


### `ServerInfo`


### `ScoredTool`

Pre-tokenized tool record for fast scoring.


### `ToolScorer`

Zero-dep keyword scoring engine for tool recommendation.

**Methods:**

- `__init__(self, router: 'MCPRouter')`
- `tokenize(text: str) -> set[str]`
  - Lowercase, split on non-alphanumeric, remove stopwords.
- `build_index(self) -> None`
  - Build scored tool records from router.servers. Cached.
- `score(self, query: str, max_results: int, category: str | None) -> list[dict]`
  - Score all tools against query. Returns ranked list of dicts.

### `WorkflowStep`

A single step in a workflow pattern.


### `WorkflowPattern`

A predefined multi-step workflow template.


### `WorkflowEngine`

Pattern-based workflow composer.

**Methods:**

- `__init__(self, scorer: ToolScorer)`
- `suggest(self, query: str, max_steps: int) -> dict`
  - Suggest a workflow for the given task description.

### `ContextTracker`

Tracks session context for context-aware routing.

**Methods:**

- `update(self, task_summary: str, tools_used: list[str] | None) -> None`
- `record_tool(self, tool_name: str) -> None`
- `clear(self) -> None`
- `to_dict(self) -> dict`

### `MCPRouter`

Discovers and indexes MCP servers from a config file.

**Methods:**

- `__init__(self, config_path: str | None)`
- `config_path(self) -> str`
  - Resolve config path fresh each time (env var may change).
- `load_config(self) -> dict`
  - Load MCP server configurations from JSON file.
- `discover_server(self, name: str, config: dict) -> ServerInfo`
  - Connect to a single MCP server and discover its capabilities.
- `discover_all(self, force: bool) -> None`
  - Discover all configured MCP servers.
- `rediscover_server(self, name: str) -> ServerInfo`
  - Re-discover a single server by name.
- `diff_config(self) -> dict`
  - Compare current servers dict against config file.
- `remove_server(self, name: str) -> bool`
  - Remove a server from the in-memory registry.

---

## See Also

- [Getting Started](../01-user-guide/01-getting-started.md)
- [Installation](../01-user-guide/02-installation.md)
- [Quick Start](../01-user-guide/03-quick-start.md)
- [Worked Examples](../01-user-guide/04-worked-examples.md)
- [Overview](../02-api-reference/01-overview.md)

---

Previous: [System Overview](01-system-overview.md)