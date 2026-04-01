## switchcore - Copilot Instructions

switchcore is an MCP Meta-Router (Tool Compass) for discovering, indexing, and routing tool requests across MCP servers.

### Key Files
- `src/server.py` - Main implementation (all 12 tools)
- `templates/` - JSON configs for scoring, workflows, and testing
- `tests/` - 5 test files, 152 tests
- `docs/GUIDE.md` - Comprehensive usage guide

### Architecture
- Pure Python, zero runtime dependencies for scoring
- FastMCP + MCP SDK for server protocol
- Template-driven scoring (keyword weights, synonyms, categories)
- Session context tracking for smart suggestions
- Dynamic single-server reload without full refresh

### Testing
Run: `python -m pytest tests/ -v`
All 152 tests must pass before merging.
