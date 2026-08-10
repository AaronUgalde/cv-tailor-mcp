"""Environment-driven configuration for cv-tailor-mcp."""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class Config:
    facts_path: Path
    output_dir: Path
    template_path: Path
    pdflatex_path: str | None


def _bundled_template() -> Path:
    resource = files("cv_tailor_mcp").joinpath(
        "templates", "default_cv_template.tex.j2"
    )
    # pip, pipx, and uv install wheels as unpacked directories.
    return Path(str(resource))


def load_config() -> Config:
    facts_path_raw = os.environ.get("CV_FACTS_PATH")
    output_dir_raw = os.environ.get("CV_OUTPUT_DIR")

    if not facts_path_raw:
        raise ConfigError(
            "CV_FACTS_PATH is not set. Run 'cv-tailor-mcp init' or point it "
            "at your own cv_facts.yaml."
        )
    if not output_dir_raw:
        raise ConfigError(
            "CV_OUTPUT_DIR is not set. Run 'cv-tailor-mcp init' or point it "
            "at the folder where generated CVs should be written."
        )

    facts_path = Path(facts_path_raw).expanduser().resolve()
    if not facts_path.is_file():
        raise ConfigError(f"CV_FACTS_PATH does not point to a file: {facts_path}")

    output_dir = Path(output_dir_raw).expanduser().resolve()
    if not output_dir.is_dir():
        raise ConfigError(f"CV_OUTPUT_DIR does not point to a directory: {output_dir}")

    template_path_raw = os.environ.get("CV_TEMPLATE_PATH")
    template_path = (
        Path(template_path_raw).expanduser().resolve()
        if template_path_raw
        else _bundled_template()
    )
    if not template_path.is_file():
        raise ConfigError(f"CV_TEMPLATE_PATH does not point to a file: {template_path}")

    return Config(
        facts_path=facts_path,
        output_dir=output_dir,
        template_path=template_path,
        pdflatex_path=os.environ.get("PDFLATEX_PATH") or shutil.which("pdflatex"),
    )
