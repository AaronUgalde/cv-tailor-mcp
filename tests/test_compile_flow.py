from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cv_tailor_mcp.models import (
    CompileResult,
    Diagnostic,
    RenderCVRequest,
    ValidationResult,
)
from cv_tailor_mcp.tools.compile import render_and_compile
from cv_tailor_mcp.tools.validate import validate_pdf


class RenderAndCompileTests(unittest.TestCase):
    def test_auto_spacing_retries_without_leaking_failed_page_errors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request = RenderCVRequest(variant="auto_fit")
            profiles: list[str] = []

            def fake_render(_facts, _template, _output, attempt):
                profiles.append(attempt.spacing_profile)
                tex_path = root / "cv_auto_fit.tex"
                tex_path.write_text("valid", encoding="utf-8")
                return {
                    "tex_path": str(tex_path),
                    "line_count": 1,
                    "spacing_profile": attempt.spacing_profile,
                }

            compile_results = [
                (
                    CompileResult(
                        success=True,
                        pages=2,
                        pdf_path=str(root / "cv_auto_fit.pdf"),
                    ),
                    "",
                ),
                (
                    CompileResult(
                        success=True,
                        pages=1,
                        pdf_path=str(root / "cv_auto_fit.pdf"),
                    ),
                    "",
                ),
            ]
            validation_results = [
                ValidationResult(
                    valid=False,
                    pages=2,
                    diagnostics=[
                        Diagnostic(
                            code="multiple_pages",
                            message="Expected one page.",
                        )
                    ],
                ),
                ValidationResult(valid=True, pages=1),
            ]

            with (
                patch(
                    "cv_tailor_mcp.tools.compile.render_cv",
                    side_effect=fake_render,
                ),
                patch(
                    "cv_tailor_mcp.tools.compile.validate_source_file",
                    return_value=ValidationResult(valid=True),
                ),
                patch(
                    "cv_tailor_mcp.tools.compile._compile",
                    side_effect=compile_results,
                ),
                patch(
                    "cv_tailor_mcp.tools.compile.validate_rendered_cv",
                    side_effect=validation_results,
                ),
            ):
                result = render_and_compile(
                    request, {}, root / "template", root, "pdflatex"
                )

        self.assertTrue(result["success"])
        self.assertEqual(result["spacing_profile"], "compact")
        self.assertEqual(profiles, ["default", "compact"])
        self.assertFalse(
            any(item["severity"] == "error" for item in result["diagnostics"])
        )
        self.assertTrue(
            any(
                item["code"] == "spacing_profile_rejected"
                for item in result["diagnostics"]
            )
        )

    def test_explicit_profile_does_not_retry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            request = RenderCVRequest(variant="fixed", spacing_profile="tight")

            def fake_render(_facts, _template, _output, attempt):
                tex_path = root / "cv_fixed.tex"
                tex_path.write_text("valid", encoding="utf-8")
                return {
                    "tex_path": str(tex_path),
                    "line_count": 1,
                    "spacing_profile": attempt.spacing_profile,
                }

            with (
                patch(
                    "cv_tailor_mcp.tools.compile.render_cv",
                    side_effect=fake_render,
                ) as render_mock,
                patch(
                    "cv_tailor_mcp.tools.compile.validate_source_file",
                    return_value=ValidationResult(valid=True),
                ),
                patch(
                    "cv_tailor_mcp.tools.compile._compile",
                    return_value=(
                        CompileResult(success=False, first_error="compile failed"),
                        "",
                    ),
                ),
            ):
                result = render_and_compile(
                    request, {}, root / "template", root, "pdflatex"
                )

        self.assertFalse(result["success"])
        self.assertEqual(result["spacing_profile"], "tight")
        self.assertEqual(render_mock.call_count, 1)


class PdfGeometryTests(unittest.TestCase):
    def test_large_bottom_region_is_reported_as_warning(self) -> None:
        import pymupdf

        with tempfile.TemporaryDirectory() as directory:
            pdf_path = Path(directory) / "sparse.pdf"
            document = pymupdf.open()
            page = document.new_page()
            page.insert_text((72, 72), "A very short CV")
            document.save(pdf_path)
            document.close()

            result = validate_pdf(pdf_path)

        self.assertTrue(result.valid)
        self.assertEqual(result.pages, 1)
        self.assertTrue(
            any(item.code == "large_blank_region" for item in result.diagnostics)
        )


if __name__ == "__main__":
    unittest.main()
