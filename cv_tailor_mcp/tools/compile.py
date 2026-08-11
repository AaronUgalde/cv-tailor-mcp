"""Compile a rendered CV with pdflatex and return a compact result."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from cv_tailor_mcp.models import (
    CompileResult,
    Diagnostic,
    RenderAndCompileResult,
    RenderCVRequest,
)
from cv_tailor_mcp.tools.render import RenderError, render_cv
from cv_tailor_mcp.tools.validate import validate_rendered_cv, validate_source_file

_PAGES_RE = re.compile(r"Output written on .*\((\d+) pages?,")
_ERROR_RE = re.compile(r"^! (.+)$", re.MULTILINE)
_WARNING_RE = re.compile(
    r"^(?:LaTeX Warning:|Overfull \\[hv]box|Underfull \\[hv]box).+$",
    re.MULTILINE,
)
_AUX_SUFFIXES = (".aux", ".log", ".out", ".fls", ".fdb_latexmk", ".synctex.gz")


def compile_cv(
    pdflatex_path: str | None,
    output_dir: Path,
    variant: str,
    *,
    cleanup: bool = True,
) -> dict[str, Any]:
    result, _ = _compile(pdflatex_path, output_dir, variant)
    if cleanup:
        cleanup_aux_files(output_dir / f"cv_{variant}.tex")
    return result.model_dump()


def _compile(
    pdflatex_path: str | None, output_dir: Path, variant: str
) -> tuple[CompileResult, str]:
    if not pdflatex_path:
        return (
            CompileResult(
                success=False,
                first_error=(
                    "pdflatex is not installed or PDFLATEX_PATH is not set. "
                    "Rendering .tex files is still available."
                ),
            ),
            "",
        )

    tex_path = output_dir / f"cv_{variant}.tex"
    if not tex_path.is_file():
        return (
            CompileResult(
                success=False,
                first_error=f"No such file: {tex_path}. Did you call render_cv first?",
            ),
            "",
        )

    try:
        proc = subprocess.run(
            [
                pdflatex_path,
                "-interaction=nonstopmode",
                "-halt-on-error",
                tex_path.name,
            ],
            cwd=output_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (
            CompileResult(success=False, first_error=f"pdflatex could not run: {exc}"),
            "",
        )
    log = proc.stdout + proc.stderr
    log_path = tex_path.with_suffix(".log")
    if log_path.is_file():
        log = log_path.read_text(encoding="utf-8", errors="replace")

    pages_match = _PAGES_RE.search(log)
    pages = int(pages_match.group(1)) if pages_match else None
    first_error = None
    if proc.returncode != 0 or pages is None:
        error_match = _ERROR_RE.search(log)
        first_error = (
            error_match.group(1).strip()[:300]
            if error_match
            else log.strip()[-300:] or "pdflatex failed with no captured output"
        )

    pdf_path = tex_path.with_suffix(".pdf")
    result = CompileResult(
        success=proc.returncode == 0 and pages is not None and pdf_path.is_file(),
        pages=pages,
        first_error=first_error,
        pdf_path=str(pdf_path) if pdf_path.is_file() else None,
        warnings=[match.group(0).strip() for match in _WARNING_RE.finditer(log)],
    )
    return result, log


def cleanup_aux_files(tex_path: Path) -> None:
    stem = tex_path.with_suffix("")
    for suffix in _AUX_SUFFIXES:
        candidate = Path(str(stem) + suffix)
        if candidate.is_file():
            candidate.unlink()


def _dedupe_diagnostics(diagnostics: list[Diagnostic]) -> list[Diagnostic]:
    unique: list[Diagnostic] = []
    seen: set[tuple[str, str, str | None]] = set()
    for diagnostic in diagnostics:
        key = (diagnostic.code, diagnostic.message, diagnostic.location)
        if key not in seen:
            seen.add(key)
            unique.append(diagnostic)
    return unique


def render_and_compile(
    request: RenderCVRequest | dict[str, Any],
    facts: dict[str, Any],
    template_path: Path,
    output_dir: Path,
    pdflatex_path: str | None,
) -> dict[str, Any]:
    """Render, compile, and validate, retrying denser profiles for auto spacing."""
    try:
        typed_request = (
            request
            if isinstance(request, RenderCVRequest)
            else RenderCVRequest.model_validate(request)
        )
    except Exception as exc:
        return RenderAndCompileResult(success=False, error=str(exc)).model_dump()

    profiles = (
        ("default", "compact", "tight")
        if typed_request.spacing_profile == "auto"
        else (typed_request.spacing_profile,)
    )
    all_diagnostics: list[Diagnostic] = []
    last_error: str | None = None
    tex_path: Path | None = None
    pdf_path: Path | None = None
    last_pages: int | None = None
    last_profile: str | None = None
    last_validation_diagnostics: list[Diagnostic] = []

    for attempt_number, profile in enumerate(profiles):
        last_profile = profile
        attempt = typed_request.model_copy(update={"spacing_profile": profile})
        try:
            render_result = render_cv(facts, template_path, output_dir, attempt)
            tex_path = Path(render_result["tex_path"])
        except RenderError as exc:
            return RenderAndCompileResult(success=False, error=str(exc)).model_dump()

        source_validation = validate_source_file(tex_path)
        if attempt_number == 0:
            all_diagnostics.extend(source_validation.diagnostics)
        if not source_validation.valid:
            return RenderAndCompileResult(
                success=False,
                tex_path=str(tex_path),
                spacing_profile=profile,
                diagnostics=all_diagnostics,
                error="Generated LaTeX failed source validation.",
            ).model_dump()

        compile_result, _log = _compile(
            pdflatex_path, output_dir, typed_request.variant
        )
        last_pages = compile_result.pages
        if compile_result.pdf_path:
            pdf_path = Path(compile_result.pdf_path)
        if not compile_result.success:
            last_error = compile_result.first_error
            cleanup_aux_files(tex_path)
            break

        validation = validate_rendered_cv(tex_path, pdf_path)
        last_validation_diagnostics = validation.diagnostics
        compiler_diagnostics = [
            Diagnostic(code="compiler_warning", message=warning, severity="warning")
            for warning in compile_result.warnings
        ]
        cleanup_aux_files(tex_path)
        pages = validation.pages if validation.pages is not None else compile_result.pages
        if compile_result.pages == 1 and validation.valid:
            return RenderAndCompileResult(
                success=True,
                tex_path=str(tex_path),
                pdf_path=str(pdf_path) if pdf_path else None,
                spacing_profile=profile,
                pages=pages,
                diagnostics=_dedupe_diagnostics(
                    all_diagnostics + validation.diagnostics + compiler_diagnostics
                ),
            ).model_dump()
        all_diagnostics.append(
            Diagnostic(
                code="spacing_profile_rejected",
                message=(
                    f"Spacing profile '{profile}' did not produce a valid "
                    "one-page PDF."
                ),
                severity="info",
                location=profile,
            )
        )
        all_diagnostics.extend(compiler_diagnostics)
        last_error = (
            f"Profile '{profile}' produced {compile_result.pages} pages."
            if compile_result.pages != 1
            else "Compiled PDF failed validation."
        )

    return RenderAndCompileResult(
        success=False,
        tex_path=str(tex_path) if tex_path else None,
        pdf_path=str(pdf_path) if pdf_path else None,
        spacing_profile=last_profile,
        pages=last_pages,
        diagnostics=_dedupe_diagnostics(
            all_diagnostics + last_validation_diagnostics
        ),
        error=last_error or "No spacing profile produced a valid one-page CV.",
    ).model_dump()


# Backward-compatible private name used by older callers.
_cleanup = cleanup_aux_files
