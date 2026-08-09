"""cv-tailor-mcp entry point.

Exposes 5 tools over stdio: list_tags, get_facts, list_variants, render_cv,
compile_cv. Configuration (which CV, which output folder, which template)
comes entirely from environment variables -- see config.py and README.md.
Works identically from Claude Code and Cursor since both are MCP-compliant
stdio clients.
"""

from __future__ import annotations

import sys
from typing import Any

try:
    # mcp>=2.0: FastMCP was renamed to MCPServer and moved here.
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    # mcp<2.0: original name/location.
    from mcp.server.fastmcp import FastMCP

from config import ConfigError, load_config
from tools.compile import compile_cv as _compile_cv
from tools.facts import get_facts as _get_facts
from tools.facts import list_tags as _list_tags
from tools.facts import list_variants as _list_variants
from tools.facts import load_facts
from tools.render import RenderError
from tools.render import render_cv as _render_cv

mcp = FastMCP("cv-tailor")

try:
    _config = load_config()
except ConfigError as exc:
    print(f"cv-tailor-mcp configuration error: {exc}", file=sys.stderr)
    raise


def _facts() -> dict[str, Any]:
    # Re-read on every call (cheap for a single YAML file) so edits to
    # cv_facts.yaml take effect without restarting the MCP server.
    return load_facts(_config.facts_path)


@mcp.tool()
def list_tags() -> dict[str, Any]:
    """List every tag defined in the user's cv_facts.yaml, with a count of how
    many education/experience/project/skill_group entries carry each one.
    Call this first to discover the vocabulary before calling get_facts --
    tags are entirely user-defined, there is no fixed taxonomy."""
    return _list_tags(_facts())


@mcp.tool()
def get_facts(tags: list[str] | None = None, sections: list[str] | None = None) -> dict[str, Any]:
    """Return only the entries whose tags intersect `tags` (omit `tags` for
    everything). Restrict to specific sections with `sections`, a subset of
    ["education", "experience", "projects", "skill_groups"]. Always includes
    `person`. Use this instead of reading a full CV source file."""
    try:
        return _get_facts(_facts(), tags=tags, sections=sections)
    except ValueError as exc:
        return {"error": str(exc)}


@mcp.tool()
def list_variants() -> dict[str, Any]:
    """List CV variants already generated in CV_OUTPUT_DIR (variant slug,
    tagline, tags used) without re-reading each .tex file -- useful for
    checking prior tone/wording before writing a new one."""
    return _list_variants(_config.output_dir)


@mcp.tool()
def render_cv(payload: dict[str, Any]) -> dict[str, Any]:
    """Render a tailored one-page LaTeX CV from a small selection of ids.

    payload shape (see docs/SCHEMA.md for the full contract):
      variant: str                 - slug, output file is cv_<variant>.tex
      tagline: str                 - short line under the name
      summary: str                 - 2-4 sentence LaTeX-ready summary
      education_ids: [str]?        - defaults to all education entries
      skill_group_ids: [str]
      experience: [{id, bullet_ids: [str], extra_bullets: [str]?}]
      projects:   [{id, bullet_ids: [str], extra_bullets: [str]?}]
      spacing_profile: "default" | "compact" | "tight"

    Every id is validated against cv_facts.yaml first -- an unknown id
    returns an error instead of fabricating content. If compile_cv reports
    more than 1 page, call this again with a tighter spacing_profile."""
    try:
        return _render_cv(_facts(), _config.template_path, _config.output_dir, payload)
    except RenderError as exc:
        return {"error": str(exc)}


@mcp.tool()
def compile_cv(variant: str) -> dict[str, Any]:
    """Compile cv_<variant>.tex with pdflatex and return {success, pages,
    first_error} -- never the full compiler log. Cleans up
    .aux/.log/.out/.fls/.fdb_latexmk/.synctex.gz afterward automatically."""
    return _compile_cv(_config.pdflatex_path, _config.output_dir, variant)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
