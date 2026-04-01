"""Tests for workflow template files — patterns and succession maps."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.server import WORKFLOW_PATTERNS, TOOL_SUCCESSIONS

TEMPLATES = Path(__file__).parent.parent / "templates" / "workflows"


def load_json(name: str) -> dict:
    with open(TEMPLATES / name) as f:
        return json.load(f)


# --- Workflow Patterns ---

class TestWorkflowPatternsTemplate:
    def test_file_loads(self):
        data = load_json("patterns.json")
        assert "patterns" in data

    def test_has_patterns(self):
        data = load_json("patterns.json")
        assert len(data["patterns"]) > 0

    def test_pattern_count_matches_live(self):
        data = load_json("patterns.json")
        assert len(data["patterns"]) == len(WORKFLOW_PATTERNS), (
            f"Template has {len(data['patterns'])} patterns, live code has {len(WORKFLOW_PATTERNS)}"
        )

    def test_pattern_names_match_live(self):
        data = load_json("patterns.json")
        template_names = {p["name"] for p in data["patterns"]}
        live_names = {p.name for p in WORKFLOW_PATTERNS}
        assert template_names == live_names, (
            f"Pattern names differ.\n"
            f"  In template: {template_names - live_names}\n"
            f"  In code: {live_names - template_names}"
        )

    def test_all_patterns_have_required_fields(self):
        data = load_json("patterns.json")
        for pattern in data["patterns"]:
            assert "name" in pattern, f"Pattern missing 'name'"
            assert "trigger_tokens" in pattern, f"Pattern '{pattern.get('name')}' missing 'trigger_tokens'"
            assert "steps" in pattern, f"Pattern '{pattern.get('name')}' missing 'steps'"
            assert "description" in pattern, f"Pattern '{pattern.get('name')}' missing 'description'"

    def test_trigger_tokens_are_lowercase(self):
        data = load_json("patterns.json")
        for pattern in data["patterns"]:
            for token in pattern["trigger_tokens"]:
                assert token == token.lower(), (
                    f"Pattern '{pattern['name']}' has non-lowercase trigger: '{token}'"
                )

    def test_steps_have_description_and_category(self):
        data = load_json("patterns.json")
        for pattern in data["patterns"]:
            for i, step in enumerate(pattern["steps"]):
                assert "description" in step, (
                    f"Pattern '{pattern['name']}' step {i} missing 'description'"
                )
                assert "category" in step, (
                    f"Pattern '{pattern['name']}' step {i} missing 'category'"
                )

    def test_no_empty_trigger_tokens(self):
        data = load_json("patterns.json")
        for pattern in data["patterns"]:
            assert len(pattern["trigger_tokens"]) > 0, (
                f"Pattern '{pattern['name']}' has empty trigger_tokens"
            )

    def test_no_empty_steps(self):
        data = load_json("patterns.json")
        for pattern in data["patterns"]:
            assert len(pattern["steps"]) > 0, (
                f"Pattern '{pattern['name']}' has no steps"
            )

    def test_unique_pattern_names(self):
        data = load_json("patterns.json")
        names = [p["name"] for p in data["patterns"]]
        assert len(names) == len(set(names)), "Duplicate pattern names found"

    def test_content_creation_pattern_exists(self):
        data = load_json("patterns.json")
        names = {p["name"] for p in data["patterns"]}
        assert "content_creation" in names

    def test_agent_communication_pattern_exists(self):
        data = load_json("patterns.json")
        names = {p["name"] for p in data["patterns"]}
        assert "agent_communication" in names


# --- Tool Successions ---

class TestSuccessionsTemplate:
    def test_file_loads(self):
        data = load_json("successions.json")
        assert "successions" in data

    def test_has_entries(self):
        data = load_json("successions.json")
        assert len(data["successions"]) > 0

    def test_count_matches_live(self):
        data = load_json("successions.json")
        assert len(data["successions"]) == len(TOOL_SUCCESSIONS), (
            f"Template has {len(data['successions'])} entries, live code has {len(TOOL_SUCCESSIONS)}"
        )

    def test_keys_match_live(self):
        data = load_json("successions.json")
        template_keys = set(data["successions"].keys())
        live_keys = set(TOOL_SUCCESSIONS.keys())
        assert template_keys == live_keys, (
            f"Succession keys differ.\n"
            f"  In template: {template_keys - live_keys}\n"
            f"  In code: {live_keys - template_keys}"
        )

    def test_values_match_live(self):
        data = load_json("successions.json")
        for key, values in data["successions"].items():
            assert key in TOOL_SUCCESSIONS, f"Key '{key}' not in live code"
            assert values == TOOL_SUCCESSIONS[key], (
                f"Values for '{key}' differ: template={values}, code={TOOL_SUCCESSIONS[key]}"
            )

    def test_no_self_references(self):
        data = load_json("successions.json")
        for key, values in data["successions"].items():
            assert key not in values, f"Key '{key}' references itself"

    def test_all_values_are_lists(self):
        data = load_json("successions.json")
        for key, values in data["successions"].items():
            assert isinstance(values, list), f"Key '{key}' value is not a list"

    def test_all_values_are_nonempty(self):
        data = load_json("successions.json")
        for key, values in data["successions"].items():
            assert len(values) > 0, f"Key '{key}' has empty succession list"

    def test_all_values_are_strings(self):
        data = load_json("successions.json")
        for key, values in data["successions"].items():
            for v in values:
                assert isinstance(v, str), f"Key '{key}' has non-string value: {v}"

    def test_messaging_chain(self):
        data = load_json("successions.json")
        s = data["successions"]
        assert "comm_send" in s
        assert "comm_poll" in s["comm_send"]
        assert "comm_ack" in s["comm_poll"]

    def test_video_pipeline_chain(self):
        data = load_json("successions.json")
        s = data["successions"]
        assert "define_story_beats" in s
        assert "generate_shot_list" in s["define_story_beats"]
        assert "scene_to_video_prompt" in s["generate_shot_list"]
