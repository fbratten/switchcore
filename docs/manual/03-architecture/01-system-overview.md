---
title: System Overview
section: 03-architecture
order: 1
generated: 2026-03-05T17:12:58.004026
---
# System Overview

This section describes the system architecture.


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

---

## See Also

- [Getting Started](../01-user-guide/01-getting-started.md)
- [Installation](../01-user-guide/02-installation.md)
- [Quick Start](../01-user-guide/03-quick-start.md)
- [Worked Examples](../01-user-guide/04-worked-examples.md)
- [Overview](../02-api-reference/01-overview.md)

---

Next: [Data Models](02-data-models.md)