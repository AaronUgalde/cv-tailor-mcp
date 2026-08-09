"""compile_cv: run pdflatex and report back a compact, cheap-to-read result.

Deliberately does NOT shell out to ghostscript/pdftotext to "see" the PDF --
pdflatex's own log always prints an "Output written on ... (N page(s), ...)"
line on success, which is a single deterministic regex away from a page
count. Errors are reported as a short excerpt, never the full log.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

_PAGES_RE = re.compile(r"Output written on .*\((\d+) pages?,")
_ERROR_RE = re.compile(r"^! (.+)$", re.MULTILINE)

_AUX_SUFFIXES = (".aux", ".log", ".out", ".fls", ".fdb_latexmk", ".synctex.gz")


def compile_cv(pdflatex_path: str, output_dir: Path, variant: str) -> dict[str, Any]:
    tex_path = output_dir / f"cv_{variant}.tex"
    if not tex_path.is_file():
        return {
            "success": False,
            "pages": None,
            "first_error": f"No such file: {tex_path}. Did you call render_cv first?",
        }

    proc = subprocess.run(
        [pdflatex_path, "-interaction=nonstopmode", "-halt-on-error", tex_path.name],
        cwd=output_dir,
        capture_output=True,
        text=True,
        timeout=60,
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
        if error_match:
            first_error = error_match.group(1).strip()[:300]
        else:
            first_error = log.strip()[-300:] or "pdflatex failed with no captured output"

    _cleanup(tex_path)

    return {
        "success": proc.returncode == 0 and pages is not None,
        "pages": pages,
        "first_error": first_error,
    }


def _cleanup(tex_path: Path) -> None:
    stem = tex_path.with_suffix("")
    for suffix in _AUX_SUFFIXES:
        candidate = Path(str(stem) + suffix)
        if candidate.is_file():
            candidate.unlink()
