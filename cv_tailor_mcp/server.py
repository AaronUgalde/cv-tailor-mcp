"""MCP tool surface for cv-tailor-mcp."""

from __future__ import annotations

import sys
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:
    from mcp.server.fastmcp import FastMCP

from cv_tailor_mcp.config import ConfigError, load_config
from cv_tailor_mcp.tools.compile import compile_cv as _compile_cv
from cv_tailor_mcp.tools.compile import render_and_compile as _render_and_compile
from cv_tailor_mcp.tools.facts import get_facts as _get_facts
from cv_tailor_mcp.tools.facts import list_tags as _list_tags
from cv_tailor_mcp.tools.facts import list_variants as _list_variants
from cv_tailor_mcp.tools.facts import load_facts
from cv_tailor_mcp.tools.render import RenderError
from cv_tailor_mcp.tools.render import render_cv as _render_cv
from cv_tailor_mcp.models import RenderCVRequest

mcp = FastMCP("cv-tailor")

try:
    _config = load_config()
except ConfigError as exc:
    print(f"cv-tailor-mcp configuration error: {exc}", file=sys.stderr)
    raise


def _facts() -> dict[str, Any]:
    return load_facts(_config.facts_path)


@mcp.tool()
def list_tags() -> dict[str, Any]:
    """List all user-defined tags and their per-section entry counts.

    Call this before get_facts to discover the user's tag vocabulary.
    """
    return _list_tags(_facts())


@mcp.tool()
def get_facts(
    tags: list[str] | None = None,
    sections: list[str] | None = None,
) -> dict[str, Any]:
    """Return matching facts from selected CV sections.

    Sections may contain education, experience, projects, and skill_groups.
    The person object is always included.
    """
    try:
        return _get_facts(_facts(), tags=tags, sections=sections)
    except ValueError as exc:
        return {"error": str(exc)}


@mcp.tool()
def list_variants() -> dict[str, Any]:
    """List generated CV variants without reading their LaTeX files."""
    return _list_variants(_config.output_dir)


@mcp.tool()
def render_cv(request: RenderCVRequest) -> dict[str, Any]:
    """Render a tailored one-page LaTeX CV from validated fact ids.

    request:
      variant: str
      tagline: str
      summary: str
      education: [{id, header_override?}]? (or legacy education_ids)
      skill_group_ids: [str]
      experience: [{id, bullet_ids, bullet_overrides?, extra_bullets?,
                    header_override?}]
      projects: [{id, bullet_ids, bullet_overrides?, extra_bullets?,
                  header_override?}]
      spacing_profile: "auto" | "default" | "compact" | "tight"

    Plain request text is escaped for LaTeX. All overrides affect only the
    generated CV and never modify cv_facts.yaml.
    """
    try:
        return _render_cv(
            _facts(), _config.template_path, _config.output_dir, request
        )
    except RenderError as exc:
        return {"error": str(exc)}


@mcp.tool()
def compile_cv(variant: str) -> dict[str, Any]:
    """Compile cv_<variant>.tex and return success, page count, and first error."""
    return _compile_cv(_config.pdflatex_path, _config.output_dir, variant)


@mcp.tool()
def render_and_compile(request: RenderCVRequest) -> dict[str, Any]:
    """Render and validate a one-page PDF, tightening spacing automatically.

    Plain request strings are LaTeX-escaped. To intentionally provide raw
    LaTeX, pass a structured value such as {"latex": "\\textbf{word}"}.
    With spacing_profile="auto", default, compact, then tight are attempted.
    """
    return _render_and_compile(
        request,
        _facts(),
        _config.template_path,
        _config.output_dir,
        _config.pdflatex_path,
    )


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
