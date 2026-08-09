"""render_cv: turn a small structured selection into a full one-page LaTeX CV.

The model never writes LaTeX boilerplate by hand. It picks which bullets/
projects/skill-groups to use (by id, looked up against the user's own
cv_facts.yaml) plus a fresh tagline/summary, and this module expands that
into the full document via the Jinja2 template.

Every referenced id is validated against cv_facts.yaml before anything is
written -- an unknown id is a hard error, never a fabricated fallback.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from tools.facts import VARIANTS_INDEX_FILENAME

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
    """Raised when the payload references facts that don't exist. Never fabricate -- fail instead."""


def _index_by_id(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in entries}


def _resolve_bullets(entry: dict[str, Any], bullet_ids: list[str], extra_bullets: list[str] | None, entry_label: str) -> list[str]:
    bullets_by_id = _index_by_id(entry.get("bullets", []))
    resolved: list[str] = []
    for bid in bullet_ids:
        if bid not in bullets_by_id:
            raise RenderError(
                f"Unknown bullet_id '{bid}' for '{entry_label}'. "
                f"Available: {sorted(bullets_by_id)}"
            )
        resolved.append(bullets_by_id[bid]["text"])
    resolved.extend(extra_bullets or [])
    return resolved


def _resolve_experience(facts: dict[str, Any], selections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("experience", []))
    resolved = []
    for sel in selections:
        eid = sel.get("id")
        if eid not in by_id:
            raise RenderError(f"Unknown experience id '{eid}'. Available: {sorted(by_id)}")
        job = by_id[eid]
        resolved.append(
            {
                "company": job["company"],
                "location": job.get("location", ""),
                "title": job["title"],
                "dates": job["dates"],
                "bullets": _resolve_bullets(job, sel.get("bullet_ids", []), sel.get("extra_bullets"), eid),
            }
        )
    return resolved


def _resolve_projects(facts: dict[str, Any], selections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("projects", []))
    resolved = []
    for sel in selections:
        pid = sel.get("id")
        if pid not in by_id:
            raise RenderError(f"Unknown project id '{pid}'. Available: {sorted(by_id)}")
        proj = by_id[pid]
        resolved.append(
            {
                "title": proj["title"],
                "github": proj.get("github", ""),
                "subtitle": proj.get("subtitle", ""),
                "stack": proj.get("stack", ""),
                "bullets": _resolve_bullets(proj, sel.get("bullet_ids", []), sel.get("extra_bullets"), pid),
            }
        )
    return resolved


def _resolve_skill_groups(facts: dict[str, Any], skill_group_ids: list[str]) -> list[dict[str, Any]]:
    by_id = _index_by_id(facts.get("skill_groups", []))
    resolved = []
    for gid in skill_group_ids:
        if gid not in by_id:
            raise RenderError(f"Unknown skill_group id '{gid}'. Available: {sorted(by_id)}")
        group = by_id[gid]
        resolved.append({"label": group["label"], "skills": group["skills"]})
    return resolved


def _resolve_education(facts: dict[str, Any], education_ids: list[str] | None) -> list[dict[str, Any]]:
    all_edu = facts.get("education", [])
    if not education_ids:
        return all_edu
    by_id = _index_by_id(all_edu)
    resolved = []
    for eid in education_ids:
        if eid not in by_id:
            raise RenderError(f"Unknown education id '{eid}'. Available: {sorted(by_id)}")
        resolved.append(by_id[eid])
    return resolved


def _person_context(person: dict[str, Any]) -> dict[str, Any]:
    required = ("name", "location", "email", "phone", "linkedin_url", "linkedin_label", "github_url", "github_label")
    missing = [k for k in required if k not in person]
    if missing:
        raise RenderError(f"cv_facts.yaml 'person' is missing required field(s): {missing}")
    return person


def render_cv(
    facts: dict[str, Any],
    template_path: Path,
    output_dir: Path,
    payload: dict[str, Any],
) -> dict[str, Any]:
    variant = payload.get("variant")
    if not variant or not variant.replace("_", "").replace("-", "").isalnum():
        raise RenderError("payload.variant is required and must be a simple slug (letters/digits/-/_)")

    spacing_profile = payload.get("spacing_profile", "default")
    if spacing_profile not in SPACING_PROFILES:
        raise RenderError(f"Unknown spacing_profile '{spacing_profile}'. Options: {sorted(SPACING_PROFILES)}")

    context = {
        "person": _person_context(facts.get("person", {})),
        "tagline": payload.get("tagline", ""),
        "summary": payload.get("summary", ""),
        "education": _resolve_education(facts, payload.get("education_ids")),
        "skill_groups": _resolve_skill_groups(facts, payload.get("skill_group_ids", [])),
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
    template = env.get_template(template_path.name)
    rendered = template.render(**context)

    tex_path = output_dir / f"cv_{variant}.tex"
    tex_path.write_text(rendered, encoding="utf-8")

    tags_used = _tags_used(facts, payload)
    _update_variants_index(output_dir, variant, payload.get("tagline", ""), tags_used)

    return {
        "tex_path": str(tex_path),
        "line_count": rendered.count("\n") + 1,
        "spacing_profile": spacing_profile,
    }


def _tags_used(facts: dict[str, Any], payload: dict[str, Any]) -> list[str]:
    """Union of tags on every entry the payload actually referenced -- a hint for
    list_variants, not authoritative (bullet-level tags aren't included)."""
    tags: set[str] = set()
    exp_by_id = _index_by_id(facts.get("experience", []))
    for sel in payload.get("experience", []):
        entry = exp_by_id.get(sel.get("id"))
        if entry:
            tags.update(entry.get("tags", []))
    proj_by_id = _index_by_id(facts.get("projects", []))
    for sel in payload.get("projects", []):
        entry = proj_by_id.get(sel.get("id"))
        if entry:
            tags.update(entry.get("tags", []))
    skill_by_id = _index_by_id(facts.get("skill_groups", []))
    for gid in payload.get("skill_group_ids", []):
        entry = skill_by_id.get(gid)
        if entry:
            tags.update(entry.get("tags", []))
    return sorted(tags)


def _update_variants_index(output_dir: Path, variant: str, tagline: str, tags: list[str]) -> None:
    index_path = output_dir / VARIANTS_INDEX_FILENAME
    entries: list[dict[str, Any]] = []
    if index_path.is_file():
        entries = json.loads(index_path.read_text(encoding="utf-8"))
        entries = [e for e in entries if e.get("variant") != variant]
    entries.append({"variant": variant, "tagline": tagline, "tags": tags})
    index_path.write_text(json.dumps(entries, indent=2), encoding="utf-8")
