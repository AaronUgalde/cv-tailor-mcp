"""Environment-driven configuration for cv-tailor-mcp.

This server ships with no personal data or paths baked in. Every user
(including the author) points it at their own files via environment
variables set in their MCP client config (.mcp.json / .cursor/mcp.json).
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path

_DEFAULT_TEMPLATE = Path(__file__).parent / "templates" / "default_cv_template.tex.j2"


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    facts_path: Path
    output_dir: Path
    template_path: Path
    pdflatex_path: str


def load_config() -> Config:
    facts_path_raw = os.environ.get("CV_FACTS_PATH")
    output_dir_raw = os.environ.get("CV_OUTPUT_DIR")

    if not facts_path_raw:
        raise ConfigError(
            "CV_FACTS_PATH is not set. Point it at your own cv_facts.yaml "
            "(see examples/cv_facts.example.yaml for the format)."
        )
    if not output_dir_raw:
        raise ConfigError(
            "CV_OUTPUT_DIR is not set. Point it at the folder where you want "
            "tailored .tex/.pdf files written."
        )

    facts_path = Path(facts_path_raw).expanduser().resolve()
    if not facts_path.is_file():
        raise ConfigError(f"CV_FACTS_PATH does not point to a file: {facts_path}")

    output_dir = Path(output_dir_raw).expanduser().resolve()
    if not output_dir.is_dir():
        raise ConfigError(f"CV_OUTPUT_DIR does not point to a directory: {output_dir}")

    template_path_raw = os.environ.get("CV_TEMPLATE_PATH")
    template_path = (
        Path(template_path_raw).expanduser().resolve() if template_path_raw else _DEFAULT_TEMPLATE
    )
    if not template_path.is_file():
        raise ConfigError(f"CV_TEMPLATE_PATH does not point to a file: {template_path}")

    pdflatex_path = os.environ.get("PDFLATEX_PATH") or shutil.which("pdflatex")
    if not pdflatex_path:
        raise ConfigError(
            "Could not find pdflatex. Install a LaTeX distribution, or set "
            "PDFLATEX_PATH explicitly if it's installed somewhere not on PATH."
        )

    return Config(
        facts_path=facts_path,
        output_dir=output_dir,
        template_path=template_path,
        pdflatex_path=pdflatex_path,
    )
