---
title: Worked Examples
section: 01-user-guide
order: 4
generated: 2026-03-05T17:12:57.956581
---
# Worked Examples

Practical examples demonstrating common usage patterns.


## From README

### Example 1

```
# "What tools do I have?"
list_available_servers()

# "Find tools related to images"
list_all_tools(keyword="image")

# "What should I use to send a message to Nelly?"
recommend_tools(task_description="send a message to Nelly about the build results")

# "How do I create a video?"
get_workflow(task_description="create a video about machine learning trends")

# Context-aware routing (MVP-2)
update_context(task_summary="Building a video about AI trends")
suggest_next_tool(last_tool_used="define_story_beats")  # → generate_shot_list
get_context()  # → see current session state

# Dynamic server management (MVP-3)
reload_server(server_name="agent-comm")   # → refresh one server
reload_config()                            # → pick up .mcp.json changes
get_server_health()                        # → per-server status report
```

### Example 2

```
cd ~/projects/mcp-router
python -m venv .venv
source .venv/bin/activate
pip install -e .
pip install -e ".[dev]"   # for pytest
```

### Example 3

```
export MCP_ROUTER_CONFIG="/path/to/.mcp.json"
```

### Example 4

```
python -m src.server          # Run server
pytest tests/ -v              # Run tests (60 passing)
```

---

## See Also

- [Overview](../02-api-reference/01-overview.md)
- [System Overview](../03-architecture/01-system-overview.md)
- [Data Models](../03-architecture/02-data-models.md)
- [Configuration](../04-reference/01-configuration.md)
- [Error Handling](../04-reference/02-error-handling.md)

---

Previous: [Quick Start](03-quick-start.md)