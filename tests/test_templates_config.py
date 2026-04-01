"""Tests for config template files — MCP server config and pyproject.toml."""

import json
from pathlib import Path

TEMPLATES = Path(__file__).parent.parent / "templates" / "config"


def load_json(name: str) -> dict:
    with open(TEMPLATES / name) as f:
        return json.load(f)


# --- MCP Server Config Template ---

class TestMcpServerConfigTemplate:
    def test_file_loads(self):
        data = load_json("mcp-server.json")
        assert "template" in data

    def test_has_examples(self):
        data = load_json("mcp-server.json")
        assert "_examples" in data
        assert len(data["_examples"]) > 0

    def test_template_has_command_and_args(self):
        data = load_json("mcp-server.json")
        for name, entry in data["template"].items():
            assert "command" in entry, f"Template '{name}' missing 'command'"
            assert "args" in entry, f"Template '{name}' missing 'args'"

    def test_examples_have_command_and_args(self):
        data = load_json("mcp-server.json")
        for name, entry in data["_examples"].items():
            assert "command" in entry, f"Example '{name}' missing 'command'"
            assert "args" in entry, f"Example '{name}' missing 'args'"

    def test_python_example_uses_wsl(self):
        data = load_json("mcp-server.json")
        python_examples = {k: v for k, v in data["_examples"].items() if "python" in k}
        for name, entry in python_examples.items():
            assert entry["command"] == "wsl", f"Python example '{name}' should use wsl command"

    def test_node_example_uses_wsl(self):
        data = load_json("mcp-server.json")
        assert "node_typescript" in data["_examples"]
        assert data["_examples"]["node_typescript"]["command"] == "wsl"

    def test_args_contain_bash_c(self):
        data = load_json("mcp-server.json")
        for name, entry in data["_examples"].items():
            args = entry["args"]
            assert "-c" in args, f"Example '{name}' args should contain '-c' for bash command"

    def test_has_env_field(self):
        data = load_json("mcp-server.json")
        for name, entry in data["template"].items():
            assert "env" in entry, f"Template '{name}' missing 'env' field"

    def test_has_metadata(self):
        data = load_json("mcp-server.json")
        assert "_description" in data
        assert "_version" in data


# --- Pyproject.toml Template ---

class TestPyprojectTemplate:
    def test_file_exists(self):
        path = TEMPLATES / "pyproject.toml"
        assert path.exists()

    def test_contains_project_section(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "[project]" in content

    def test_contains_fastmcp_dependency(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "fastmcp" in content

    def test_contains_mcp_dependency(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "mcp" in content

    def test_requires_python_312(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert ">=3.12" in content

    def test_has_dev_dependencies(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "pytest" in content

    def test_has_placeholder_name(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "MY_PROJECT" in content

    def test_has_scripts_section(self):
        content = (TEMPLATES / "pyproject.toml").read_text()
        assert "[project.scripts]" in content
