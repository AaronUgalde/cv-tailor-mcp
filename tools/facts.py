"""Load and filter a user's cv_facts.yaml.

Tags are entirely user-defined -- this module has no fixed taxonomy. A tool
call filtered by tags returns only the entries that need it, instead of the
model reading the whole facts file (or the source CV) every time.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

VARIANTS_INDEX_FILENAME = ".cv_tailor_variants_index.json"

FACT_SECTIONS = ("education", "experience", "projects", "skill_groups")


def load_facts(facts_path: Path) -> dict[str, Any]:
    with open(facts_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    for section in FACT_SECTIONS:
        data.setdefault(section, [])
    data.setdefault("person", {})
    return data


def list_tags(facts: dict[str, Any]) -> dict[str, Any]:
    """Every tag that would actually affect get_facts filtering -- both
    entry-level tags and tags that only live on a bullet within an entry."""
    counts: dict[str, dict[str, int]] = defaultdict(lambda: {s: 0 for s in FACT_SECTIONS})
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
    if not tags:
        return True
    if set(entry.get("tags", [])) & tags:
        return True
    for bullet in entry.get("bullets", []):
        if set(bullet.get("tags", [])) & tags:
            return True
    return False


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
        entries = facts.get(section, [])
        result[section] = [e for e in entries if _entry_matches(e, tag_set)]
    return result


def list_variants(output_dir: Path) -> dict[str, Any]:
    index_path = output_dir / VARIANTS_INDEX_FILENAME
    if not index_path.is_file():
        return {"variants": []}
    with open(index_path, "r", encoding="utf-8") as f:
        return {"variants": json.load(f)}
