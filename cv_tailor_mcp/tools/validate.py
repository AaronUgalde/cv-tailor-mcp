"""Validation for generated LaTeX source and compiled PDFs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from cv_tailor_mcp.models import Diagnostic, ValidationResult

DEFAULT_REQUIRED_SECTIONS = ("EDUCATION", "SKILLS", "EXPERIENCE", "PROJECTS")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# The bundled Jinja environment uses only these custom opening delimiters.
# Closing delimiters and doubled braces are common, valid LaTeX.
_TEMPLATE_MARKER_RE = re.compile(r"<<|<%|<#")
_MALFORMED_TEXTBF_RE = re.compile(
    r"(?<![\\A-Za-z])(?:textbf|extbf)\s*\{", re.IGNORECASE
)
_PLACEHOLDER_RE = re.compile(
    r"\b(?:TODO|TBD|FIXME|XXX|PLACEHOLDER|lorem ipsum|replace me|your name|Jane Doe|"
    r"Acme Cloud)\b|(?:example\.com|github\.com/janedoe)",
    re.IGNORECASE,
)


def _result(diagnostics: list[Diagnostic], pages: int | None = None) -> ValidationResult:
    return ValidationResult(
        valid=not any(item.severity == "error" for item in diagnostics),
        pages=pages,
        diagnostics=diagnostics,
    )


def validate_source(
    source: str, required_sections: Iterable[str] = DEFAULT_REQUIRED_SECTIONS
) -> ValidationResult:
    """Validate generated LaTeX without requiring a TeX installation."""
    diagnostics: list[Diagnostic] = []
    if _TEMPLATE_MARKER_RE.search(source):
        diagnostics.append(
            Diagnostic(
                code="unresolved_template_marker",
                message="Generated source contains an unresolved template marker.",
            )
        )
    if _MALFORMED_TEXTBF_RE.search(source):
        diagnostics.append(
            Diagnostic(
                code="malformed_textbf",
                message="Generated source contains a malformed textbf-like command.",
            )
        )
    if "\t" in source:
        diagnostics.append(
            Diagnostic(code="tab_character", message="Generated source contains a tab.")
        )
    if _CONTROL_RE.search(source):
        diagnostics.append(
            Diagnostic(
                code="control_character",
                message="Generated source contains a control character.",
            )
        )
    match = _PLACEHOLDER_RE.search(source)
    if match:
        diagnostics.append(
            Diagnostic(
                code="suspicious_placeholder",
                message=f"Generated source contains suspicious placeholder '{match.group(0)}'.",
                severity="warning",
            )
        )
    for section in required_sections:
        if not re.search(rf"\b{re.escape(section)}\b", source, re.IGNORECASE):
            diagnostics.append(
                Diagnostic(
                    code="missing_required_section",
                    message=f"Required section '{section}' is missing.",
                    location=section,
                )
            )
    return _result(diagnostics)


def validate_source_file(
    tex_path: Path, required_sections: Iterable[str] = DEFAULT_REQUIRED_SECTIONS
) -> ValidationResult:
    if not tex_path.is_file():
        return _result(
            [
                Diagnostic(
                    code="missing_source",
                    message=f"Generated source does not exist: {tex_path}",
                )
            ]
        )
    return validate_source(
        tex_path.read_text(encoding="utf-8", errors="replace"), required_sections
    )


def validate_pdf(pdf_path: Path) -> ValidationResult:
    """Inspect PDF pagination and vertical whitespace using PyMuPDF when present."""
    if not pdf_path.is_file():
        return _result(
            [Diagnostic(code="missing_pdf", message=f"PDF does not exist: {pdf_path}")]
        )
    try:
        import pymupdf
    except ImportError:
        return _result(
            [
                Diagnostic(
                    code="pymupdf_unavailable",
                    message="PyMuPDF is unavailable; PDF layout validation was skipped.",
                    severity="warning",
                )
            ]
        )

    diagnostics: list[Diagnostic] = []
    try:
        document = pymupdf.open(pdf_path)
        pages = len(document)
        if pages != 1:
            diagnostics.append(
                Diagnostic(
                    code="multiple_pages",
                    message=f"Expected one page, but the PDF has {pages} pages.",
                )
            )
        for page_number, page in enumerate(document, start=1):
            words = page.get_text("words")
            if not words:
                diagnostics.append(
                    Diagnostic(
                        code="blank_page",
                        message=f"Page {page_number} contains no extractable text.",
                        location=f"page {page_number}",
                    )
                )
                continue
            rows = sorted({round(float(word[1]), 1) for word in words})
            gaps = [right - left for left, right in zip(rows, rows[1:])]
            if gaps and max(gaps) > 90:
                diagnostics.append(
                    Diagnostic(
                        code="abnormal_vertical_gap",
                        message=(
                            f"Page {page_number} has a suspicious vertical gap "
                            f"of {max(gaps):.0f} points."
                        ),
                        severity="warning",
                        location=f"page {page_number}",
                    )
                )
            lowest_text = max(float(word[3]) for word in words)
            blank_fraction = (float(page.rect.height) - lowest_text) / float(
                page.rect.height
            )
            if blank_fraction > 0.35:
                diagnostics.append(
                    Diagnostic(
                        code="large_blank_region",
                        message=(
                            f"Page {page_number} leaves approximately "
                            f"{blank_fraction:.0%} of its height blank at the bottom."
                        ),
                        severity="warning",
                        location=f"page {page_number}",
                    )
                )
        document.close()
    except Exception as exc:
        diagnostics.append(
            Diagnostic(code="pdf_inspection_failed", message=f"Cannot inspect PDF: {exc}")
        )
        pages = None
    return _result(diagnostics, pages)


def validate_rendered_cv(tex_path: Path, pdf_path: Path | None = None) -> ValidationResult:
    source_result = validate_source_file(tex_path)
    diagnostics = list(source_result.diagnostics)
    pages = None
    if pdf_path is not None:
        pdf_result = validate_pdf(pdf_path)
        diagnostics.extend(pdf_result.diagnostics)
        pages = pdf_result.pages
    return _result(diagnostics, pages)


# Friendly aliases for callers that use the artifact-oriented names.
validate_tex_source = validate_source
validate_cv = validate_rendered_cv
