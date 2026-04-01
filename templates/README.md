# Template Libraries

Configurable JSON files that power the router's scoring, workflow, and testing intelligence.

## Structure

```
templates/
├── scoring/           Keyword scoring constants and weight configs
├── workflows/         Workflow patterns and tool succession maps
├── config/            Configuration templates
└── testing/           Test helpers and fixture factories
```

## Usage

The test suite (`tests/test_templates_*.py`) validates that these template
files are well-formed and consistent with the live code in `src/server.py`.

To customize scoring behavior, edit the JSON files in `scoring/`. To add
new workflow patterns, edit `workflows/patterns.json`.
