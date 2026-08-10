"""Load and filter a user's cv_facts.yaml."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

VARIANTS_INDEX_FILENAME = ".cv_tailor_variants_index.json"
FACT_SECTIONS = ("education", "experience", "projects", "skill_groups")


def load_facts(facts_path: Path) -> dict[str, Any]:
    with open(facts_path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    for section in FACT_SECTIONS:
        data.setdefault(section, [])
    data.setdefault("person", {})
    return data


def list_tags(facts: dict[str, Any]) -> dict[str, Any]:
    """Return every entry- or bullet-level tag and its section counts."""
    counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {section: 0 for section in FACT_SECTIONS}
    )
    for section in FACT_SECTIONS:
        for entry in facts.get(section, []):
            entry_tags = set(entry.get("tags", []))
            for bullet in entry.get("bullets", []):
                entry_tags |= set(bullet.get("tags", []))
            for tag in entry_tags:
                counts[tag][section] += 1
    return {
        "tags": [
            {"name": name, **section_counts}
            for name, section_counts in sorted(counts.items())
        ]
    }


def _entry_matches(entry: dict[str, Any], tags: set[str]) -> bool:
    if not tags or set(entry.get("tags", [])) & tags:
        return True
    return any(
        set(bullet.get("tags", [])) & tags
        for bullet in entry.get("bullets", [])
    )


def get_facts(
    facts: dict[str, Any],
    tags: list[str] | None = None,
    sections: list[str] | None = None,
) -> dict[str, Any]:
    wanted_sections = sections or list(FACT_SECTIONS)
    unknown = set(wanted_sections) - set(FACT_SECTIONS)
    if unknown:
        raise ValueError(f"Unknown section(s): {sorted(unknown)}. Valid: {FACT_SECTIONS}")

    tag_set = set(tags or [])
    result: dict[str, Any] = {"person": facts.get("person", {})}
    for section in wanted_sections:
        result[section] = [
            entry
            for entry in facts.get(section, [])
            if _entry_matches(entry, tag_set)
        ]
    return result


def list_variants(output_dir: Path) -> dict[str, Any]:
    index_path = output_dir / VARIANTS_INDEX_FILENAME
    if not index_path.is_file():
        return {"variants": []}
    with open(index_path, "r", encoding="utf-8") as handle:
        return {"variants": json.load(handle)}
