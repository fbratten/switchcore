---
title: Overview
section: 02-api-reference
order: 1
generated: 2026-03-05T17:12:57.983651
---
# API Overview

This section documents the available API endpoints and tools.




## Classes


### `ToolInfo`






### `PromptInfo`






### `ResourceInfo`






### `ServerInfo`






### `ScoredTool`

Pre-tokenized tool record for fast scoring.




### `ToolScorer`

Zero-dep keyword scoring engine for tool recommendation.


**Methods:**

| Method | Description |
|--------|-------------|
| `__init__` |  |
| `tokenize` | Lowercase, split on non-alphanumeric, remove stopwords. |
| `build_index` | Build scored tool records from router.servers. Cached. |
| `score` | Score all tools against query. Returns ranked list of dicts. |



### `WorkflowStep`

A single step in a workflow pattern.




### `WorkflowPattern`

A predefined multi-step workflow template.




### `WorkflowEngine`

Pattern-based workflow composer.


**Methods:**

| Method | Description |
|--------|-------------|
| `__init__` |  |
| `suggest` | Suggest a workflow for the given task description. |



### `ContextTracker`

Tracks session context for context-aware routing.


**Methods:**

| Method | Description |
|--------|-------------|
| `update` |  |
| `record_tool` |  |
| `clear` |  |
| `to_dict` |  |



### `MCPRouter`

Discovers and indexes MCP servers from a config file.


**Methods:**

| Method | Description |
|--------|-------------|
| `__init__` |  |
| `config_path` | Resolve config path fresh each time (env var may change). |
| `load_config` | Load MCP server configurations from JSON file. |
| `discover_server` | Connect to a single MCP server and discover its capabilities. |
| `discover_all` | Discover all configured MCP servers. |
| `rediscover_server` | Re-discover a single server by name. |
| `diff_config` | Compare current servers dict against config file. |
| `remove_server` | Remove a server from the in-memory registry. |






## Functions

| Function | Description |
|----------|-------------|
| `list_available_servers() -> str` | List all configured MCP servers with a summary of their capabilities. |
| `list_all_tools(keyword: str) -> str` | List all tools across all MCP servers, optionally filtered by keyword. |
| `describe_server(server_name: str) -> str` | Get full details about a specific MCP server's capabilities. |
| `refresh_discovery() -> str` | Force re-discovery of all MCP servers. |
| `recommend_tools(task_description: str, max_results: int) -> str` | Get ranked tool recommendations for a task description. |
| `get_workflow(task_description: str, max_steps: int) -> str` | Suggest a multi-step workflow using tools across servers. |
| `update_context(task_summary: str, tools_used: list[str] | None) -> str` | Tell the router what you're currently working on. |
| `suggest_next_tool(last_tool_used: str, max_results: int) -> str` | Suggest what tool to use next, based on context and tool succession patterns. |
| `get_context() -> str` | View the current session context. |
| `reload_server(server_name: str) -> str` | Re-discover a single MCP server without refreshing all servers. |
| `reload_config() -> str` | Re-read the .mcp.json config and sync the server list. |
| `get_server_health() -> str` | Show per-server health status including discovery state and timing. |

---

## See Also

- [Getting Started](../01-user-guide/01-getting-started.md)
- [Installation](../01-user-guide/02-installation.md)
- [Quick Start](../01-user-guide/03-quick-start.md)
- [Worked Examples](../01-user-guide/04-worked-examples.md)
- [System Overview](../03-architecture/01-system-overview.md)