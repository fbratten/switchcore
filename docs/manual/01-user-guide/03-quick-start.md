---
title: Quick Start
section: 01-user-guide
order: 3
generated: 2026-03-05T17:12:57.945852
---
# Quick Start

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

---

## See Also

- [Overview](../02-api-reference/01-overview.md)
- [System Overview](../03-architecture/01-system-overview.md)
- [Data Models](../03-architecture/02-data-models.md)
- [Configuration](../04-reference/01-configuration.md)
- [Error Handling](../04-reference/02-error-handling.md)

---

Previous: [Installation](02-installation.md) | Next: [Worked Examples](04-worked-examples.md)