"""Resolve fact ids and render a complete one-page LaTeX CV."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from cv_tailor_mcp.tools.facts import VARIANTS_INDEX_FILENAME

SPACING_PROFILES: dict[str, dict[str, Any]] = {
    "default": {
        "linespread": None,
        "itemize_leftmargin": None,
        "hrule_vspace_1": "0.15cm",
        "hrule_vspace_2": "0.2cm",
        "section_vspace": "10pt",
        "project_vspace": "5pt",
    },
    "compact": {
        "linespread": "0.97",
        "itemize_leftmargin": "1.2em",
        "hrule_vspace_1": "0.08cm",
        "hrule_vspace_2": "0.1cm",
        "section_vspace": "3pt",
        "project_vspace": "1pt",
    },
    "tight": {
        "linespread": "0.95",
        "itemize_leftmargin": "1.1em",
        "hrule_vspace_1": "0.05cm",
        "hrule_vspace_2": "0.06cm",
        "section_vspace": "2pt",
        "project_vspace": "1pt",
    },
}


class RenderError(ValueError):
    """Raised when a render payload references invalid or missing facts."""


def _index_by_id(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {entry["id"]: entry for entry in entries}


def _resolve_bullets(
    entry: dict[str, Any],
    bullet_ids: list[str],
    bullet_overrides: dict[str, str] | None,
    extra_bullets: list[str] | None,
    entry_label: str,
) -> list[str]:
    bullets_by_id = _index_by_id(entry.get("bullets", []))
    if bullet_overrides is not None and not isinstance(bullet_overrides, dict):
        raise RenderError(
            f"bullet_overrides for '{entry_label}' must be an object mapping ids to text"
        )
    overrides = bullet_overrides or {}
    unused_overrides = set(overrides) - set(bullet_ids)
    if unused_overrides:
        raise RenderError(
            f"bullet_overrides for '{entry_label}' references unselected "
            f"bullet_id(s): {sorted(unused_overrides)}"
        )

    resolved: list[str] = []
    for bullet_id in bullet_ids:
        if bullet_id not in bullets_by_id:
            raise RenderError(
                f"Unknown bullet_id '{bullet_id}' for '{entry_label}'. "
                f"Available: {sorted(bullets_by_id)}"
            )
        text = overrides.get(bullet_id, bullets_by_id[bullet_id]["text"])
        if not isinstance(text, str) or not text.strip():
            raise RenderError(
                f"Bullet text override for '{bullet_id}' on '{entry_label}' "
                "must be non-empty"
            )
        resolved.append(text)
    resolved.extend(extra_bullets or [])
    return resolved


def _resolve_experience(
    facts: dict[str, Any], selections: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("experience", []))
    resolved = []
    for selection in selections:
        entry_id = selection.get("id")
        if entry_id not in by_id:
            raise RenderError(
                f"Unknown experience id '{entry_id}'. Available: {sorted(by_id)}"
            )
        job = by_id[entry_id]
        resolved.append(
            {
                "company": job["company"],
                "location": job.get("location", ""),
                "title": job["title"],
                "dates": job["dates"],
                "bullets": _resolve_bullets(
                    job,
                    selection.get("bullet_ids", []),
                    selection.get("bullet_overrides"),
                    selection.get("extra_bullets"),
                    entry_id,
                ),
            }
        )
    return resolved


def _resolve_projects(
    facts: dict[str, Any], selections: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("projects", []))
    resolved = []
    for selection in selections:
        entry_id = selection.get("id")
        if entry_id not in by_id:
            raise RenderError(
                f"Unknown project id '{entry_id}'. Available: {sorted(by_id)}"
            )
        project = by_id[entry_id]
        resolved.append(
            {
                "title": project["title"],
                "github": project.get("github", ""),
                "subtitle": project.get("subtitle", ""),
                "stack": project.get("stack", ""),
                "bullets": _resolve_bullets(
                    project,
                    selection.get("bullet_ids", []),
                    selection.get("bullet_overrides"),
                    selection.get("extra_bullets"),
                    entry_id,
                ),
            }
        )
    return resolved


def _resolve_skill_groups(
    facts: dict[str, Any], skill_group_ids: list[str]
) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("skill_groups", []))
    resolved = []
    for group_id in skill_group_ids:
        if group_id not in by_id:
            raise RenderError(
                f"Unknown skill_group id '{group_id}'. Available: {sorted(by_id)}"
            )
        group = by_id[group_id]
        resolved.append({"label": group["label"], "skills": group["skills"]})
    return resolved


def _resolve_education(
    facts: dict[str, Any], education_ids: list[str] | None
) -> list[dict[str, Any]]:
    all_education = facts.get("education", [])
    if not education_ids:
        return all_education
    by_id = _index_by_id(all_education)
    resolved = []
    for entry_id in education_ids:
        if entry_id not in by_id:
            raise RenderError(
                f"Unknown education id '{entry_id}'. Available: {sorted(by_id)}"
            )
        resolved.append(by_id[entry_id])
    return resolved


def _person_context(person: dict[str, Any]) -> dict[str, Any]:
    required = (
        "name",
        "location",
        "email",
        "phone",
        "linkedin_url",
        "linkedin_label",
        "github_url",
        "github_label",
    )
    missing = [key for key in required if key not in person]
    if missing:
        raise RenderError(
            f"cv_facts.yaml 'person' is missing required field(s): {missing}"
        )
    return person


def render_cv(
    facts: dict[str, Any],
    template_path: Path,
    output_dir: Path,
    payload: dict[str, Any],
) -> dict[str, Any]:
    variant = payload.get("variant")
    if not variant or not variant.replace("_", "").replace("-", "").isalnum():
        raise RenderError(
            "payload.variant is required and must be a simple slug "
            "(letters/digits/-/_)"
        )
    spacing_profile = payload.get("spacing_profile", "default")
    if spacing_profile not in SPACING_PROFILES:
        raise RenderError(
            f"Unknown spacing_profile '{spacing_profile}'. "
            f"Options: {sorted(SPACING_PROFILES)}"
        )

    context = {
        "person": _person_context(facts.get("person", {})),
        "tagline": payload.get("tagline", ""),
        "summary": payload.get("summary", ""),
        "education": _resolve_education(facts, payload.get("education_ids")),
        "skill_groups": _resolve_skill_groups(
            facts, payload.get("skill_group_ids", [])
        ),
        "experience": _resolve_experience(facts, payload.get("experience", [])),
        "projects": _resolve_projects(facts, payload.get("projects", [])),
        "spacing": SPACING_PROFILES[spacing_profile],
    }

    env = Environment(
        loader=FileSystemLoader(str(template_path.parent)),
        variable_start_string="<<",
        variable_end_string=">>",
        block_start_string="<%",
        block_end_string="%>",
        comment_start_string="<#",
        comment_end_string="#>",
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=StrictUndefined,
    )
    rendered = env.get_template(template_path.name).render(**context)
    tex_path = output_dir / f"cv_{variant}.tex"
    tex_path.write_text(rendered, encoding="utf-8")

    tags_used = _tags_used(facts, payload)
    _update_variants_index(
        output_dir, variant, payload.get("tagline", ""), tags_used
    )
    return {
        "tex_path": str(tex_path),
        "line_count": rendered.count("\n") + 1,
        "spacing_profile": spacing_profile,
    }


def _tags_used(facts: dict[str, Any], payload: dict[str, Any]) -> list[str]:
    tags: set[str] = set()
    for section in ("experience", "projects"):
        by_id = _index_by_id(facts.get(section, []))
        for selection in payload.get(section, []):
            entry = by_id.get(selection.get("id"))
            if entry:
                tags.update(entry.get("tags", []))
    skill_by_id = _index_by_id(facts.get("skill_groups", []))
    for group_id in payload.get("skill_group_ids", []):
        entry = skill_by_id.get(group_id)
        if entry:
            tags.update(entry.get("tags", []))
    return sorted(tags)


def _update_variants_index(
    output_dir: Path, variant: str, tagline: str, tags: list[str]
) -> None:
    index_path = output_dir / VARIANTS_INDEX_FILENAME
    entries: list[dict[str, Any]] = []
    if index_path.is_file():
        entries = json.loads(index_path.read_text(encoding="utf-8"))
        entries = [entry for entry in entries if entry.get("variant") != variant]
    entries.append({"variant": variant, "tagline": tagline, "tags": tags})
    index_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
