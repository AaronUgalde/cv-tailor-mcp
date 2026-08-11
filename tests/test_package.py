from __future__ import annotations

import tempfile
import unittest
from importlib.resources import files
from pathlib import Path
from unittest.mock import patch

from cv_tailor_mcp.config import load_config
from cv_tailor_mcp.models import CompileResult, Diagnostic, ValidationResult
from cv_tailor_mcp.tools.compile import compile_cv, render_and_compile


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

    def test_render_and_compile_retries_spacing_until_one_page(self) -> None:
        attempts: list[str] = []
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            template = root / "template.tex.j2"
            template.write_text("unused", encoding="utf-8")
            tex_path = root / "cv_test.tex"
            pdf_path = root / "cv_test.pdf"
            pdf_path.write_bytes(b"%PDF")

            def fake_render(*args: object) -> dict[str, object]:
                request = args[-1]
                attempts.append(request.spacing_profile)  # type: ignore[attr-defined]
                tex_path.write_text(
                    "EDUCATION\nSKILLS\nEXPERIENCE\nPROJECTS\n", encoding="utf-8"
                )
                return {
                    "tex_path": str(tex_path),
                    "line_count": 4,
                    "spacing_profile": attempts[-1],
                }

            compile_results = [
                (
                    CompileResult(
                        success=True, pages=2, pdf_path=str(pdf_path), warnings=[]
                    ),
                    "",
                ),
                (
                    CompileResult(
                        success=True, pages=1, pdf_path=str(pdf_path), warnings=[]
                    ),
                    "",
                ),
            ]
            validations = [
                ValidationResult(
                    valid=False,
                    pages=2,
                    diagnostics=[
                        Diagnostic(code="multiple_pages", message="two pages")
                    ],
                ),
                ValidationResult(valid=True, pages=1),
            ]
            with (
                patch("cv_tailor_mcp.tools.compile.render_cv", side_effect=fake_render),
                patch(
                    "cv_tailor_mcp.tools.compile._compile",
                    side_effect=compile_results,
                ),
                patch(
                    "cv_tailor_mcp.tools.compile.validate_rendered_cv",
                    side_effect=validations,
                ),
            ):
                result = render_and_compile(
                    {"variant": "test"},
                    {},
                    template,
                    root,
                    "pdflatex",
                )

        self.assertTrue(result["success"])
        self.assertEqual(result["spacing_profile"], "compact")
        self.assertEqual(attempts, ["default", "compact"])


if __name__ == "__main__":
    unittest.main()
