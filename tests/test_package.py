from __future__ import annotations

import tempfile
import unittest
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from cv_tailor_mcp.config import load_config
from cv_tailor_mcp.tools.compile import compile_cv


class PackageTests(unittest.TestCase):
    def test_bundled_assets_exist(self) -> None:
        root = files("cv_tailor_mcp")
        self.assertTrue(
            root.joinpath("templates", "default_cv_template.tex.j2").is_file()
        )
        self.assertTrue(
            root.joinpath("examples", "cv_facts.example.yaml").is_file()
        )

    def test_compile_without_pdflatex_returns_structured_error(self) -> None:
        result = compile_cv(None, Path("/tmp"), "test")
        self.assertFalse(result["success"])
        self.assertIsNone(result["pages"])
        self.assertIn("pdflatex", result["first_error"])

    def test_default_template_resolves(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            facts = root / "facts.yaml"
            facts.write_text("schema_version: 1\n", encoding="utf-8")
            with patch.dict(
                "os.environ",
                {
                    "CV_FACTS_PATH": str(facts),
                    "CV_OUTPUT_DIR": str(root),
                },
                clear=True,
            ):
                self.assertTrue(load_config().template_path.is_file())


if __name__ == "__main__":
    unittest.main()
