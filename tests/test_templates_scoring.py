"""Tests for scoring template files — stopwords, synonyms, categories, weights."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.server import STOPWORDS, SYNONYMS, TOOL_CATEGORIES

TEMPLATES = Path(__file__).parent.parent / "templates" / "scoring"


def load_json(name: str) -> dict:
    with open(TEMPLATES / name) as f:
        return json.load(f)


# --- Stopwords ---

class TestStopwordsTemplate:
    def test_file_loads(self):
        data = load_json("stopwords.json")
        assert "stopwords" in data

    def test_all_lowercase(self):
        data = load_json("stopwords.json")
        for word in data["stopwords"]:
            assert word == word.lower(), f"Stopword '{word}' is not lowercase"

    def test_no_duplicates(self):
        data = load_json("stopwords.json")
        words = data["stopwords"]
        assert len(words) == len(set(words)), "Duplicate stopwords found"

    def test_matches_live_code(self):
        data = load_json("stopwords.json")
        template_set = set(data["stopwords"])
        assert template_set == STOPWORDS, (
            f"Template differs from live code.\n"
            f"  In template but not code: {template_set - STOPWORDS}\n"
            f"  In code but not template: {STOPWORDS - template_set}"
        )

    def test_has_common_english_stopwords(self):
        data = load_json("stopwords.json")
        words = set(data["stopwords"])
        for expected in ["the", "a", "is", "to", "for", "and"]:
            assert expected in words, f"Missing common stopword: {expected}"

    def test_has_metadata(self):
        data = load_json("stopwords.json")
        assert "_description" in data
        assert "_version" in data


# --- Synonyms ---

class TestSynonymsTemplate:
    def test_file_loads(self):
        data = load_json("synonyms.json")
        assert "synonyms" in data

    def test_all_keys_lowercase(self):
        data = load_json("synonyms.json")
        for key in data["synonyms"]:
            assert key == key.lower(), f"Synonym key '{key}' is not lowercase"

    def test_all_values_lowercase(self):
        data = load_json("synonyms.json")
        for key, values in data["synonyms"].items():
            for v in values:
                assert v == v.lower(), f"Synonym value '{v}' for key '{key}' is not lowercase"

    def test_no_self_references(self):
        data = load_json("synonyms.json")
        for key, values in data["synonyms"].items():
            assert key not in values, f"Key '{key}' is in its own synonym list"

    def test_matches_live_code(self):
        data = load_json("synonyms.json")
        for key, values in data["synonyms"].items():
            assert key in SYNONYMS, f"Template key '{key}' not in live SYNONYMS"
            assert set(values) == SYNONYMS[key], f"Values differ for '{key}'"

    def test_has_messaging_synonyms(self):
        data = load_json("synonyms.json")
        assert "send" in data["synonyms"]
        assert "message" in set(data["synonyms"]["send"])

    def test_has_media_synonyms(self):
        data = load_json("synonyms.json")
        for media_type in ["music", "image", "video"]:
            assert media_type in data["synonyms"], f"Missing media synonym: {media_type}"

    def test_values_are_lists(self):
        data = load_json("synonyms.json")
        for key, values in data["synonyms"].items():
            assert isinstance(values, list), f"Synonym '{key}' values should be a list"


# --- Categories ---

class TestCategoriesTemplate:
    def test_file_loads(self):
        data = load_json("categories.json")
        assert "categories" in data

    def test_all_keys_lowercase(self):
        data = load_json("categories.json")
        for key in data["categories"]:
            assert key == key.lower(), f"Category key '{key}' is not lowercase"

    def test_all_values_are_lists_of_strings(self):
        data = load_json("categories.json")
        for key, values in data["categories"].items():
            assert isinstance(values, list), f"Category '{key}' should be a list"
            for v in values:
                assert isinstance(v, str), f"Category '{key}' has non-string value: {v}"

    def test_matches_live_code_keys(self):
        data = load_json("categories.json")
        template_keys = set(data["categories"].keys())
        live_keys = set(TOOL_CATEGORIES.keys())
        assert template_keys == live_keys, (
            f"Category keys differ.\n"
            f"  In template: {template_keys - live_keys}\n"
            f"  In code: {live_keys - template_keys}"
        )

    def test_has_core_categories(self):
        data = load_json("categories.json")
        for cat in ["messaging", "memory", "discovery", "analysis"]:
            assert cat in data["categories"], f"Missing core category: {cat}"

    def test_no_empty_categories(self):
        data = load_json("categories.json")
        for key, values in data["categories"].items():
            assert len(values) > 0, f"Category '{key}' has no patterns"


# --- Weights ---

class TestWeightsTemplate:
    def test_file_loads(self):
        data = load_json("weights.json")
        assert "weights" in data

    def test_all_weights_positive(self):
        data = load_json("weights.json")
        for key, value in data["weights"].items():
            assert isinstance(value, (int, float)), f"Weight '{key}' is not numeric"
            assert value > 0, f"Weight '{key}' must be positive, got {value}"

    def test_name_match_is_highest(self):
        data = load_json("weights.json")
        w = data["weights"]
        assert w["name_match"] > w["description_match"]
        assert w["name_match"] > w["param_match"]
        assert w["name_match"] > w["server_match"]

    def test_has_all_required_weights(self):
        data = load_json("weights.json")
        required = [
            "name_match", "description_match", "param_match", "server_match",
            "substring_bonus", "synonym_name_match", "synonym_desc_match",
            "synonym_any_match", "synonym_weight_multiplier",
        ]
        for key in required:
            assert key in data["weights"], f"Missing required weight: {key}"

    def test_synonym_weights_lower_than_direct(self):
        data = load_json("weights.json")
        w = data["weights"]
        assert w["synonym_name_match"] <= w["name_match"]
        assert w["synonym_desc_match"] <= w["description_match"]

    def test_has_notes_documentation(self):
        data = load_json("weights.json")
        assert "_notes" in data
        for key in data["weights"]:
            assert key in data["_notes"], f"Weight '{key}' has no documentation in _notes"
