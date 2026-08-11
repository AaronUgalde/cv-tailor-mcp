from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from cv_tailor_mcp.models import RenderCVRequest
from cv_tailor_mcp.tools.validate import validate_pdf, validate_source


class RequestModelTests(unittest.TestCase):
    def test_unknown_fields_are_rejected_at_every_level(self) -> None:
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate({"variant": "x", "unknown": True})
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate(
                {"variant": "x", "projects": [{"id": "p", "surprise": "x"}]}
            )

    def test_invalid_ids_and_control_characters_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate({"variant": "../unsafe"})
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate(
                {
                    "variant": "safe",
                    "experience": [{"id": "job", "extra_bullets": ["bad\x00text"]}],
                }
            )

    def test_raw_latex_requires_balanced_braces(self) -> None:
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate(
                {"variant": "x", "summary": {"latex": r"\textbf{oops"}}
            )

    def test_unused_bullet_override_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate(
                {
                    "variant": "x",
                    "projects": [
                        {
                            "id": "project",
                            "bullet_ids": ["selected"],
                            "bullet_overrides": {"unused": "rewrite"},
                        }
                    ],
                }
            )

    def test_education_legacy_and_typed_forms_are_mutually_exclusive(self) -> None:
        with self.assertRaises(ValidationError):
            RenderCVRequest.model_validate(
                {
                    "variant": "x",
                    "education_ids": ["edu"],
                    "education": [{"id": "edu"}],
                }
            )


class SourceValidationTests(unittest.TestCase):
    def valid_source(self) -> str:
        return "EDUCATION\nSKILLS\nEXPERIENCE\nPROJECTS\n"

    def test_valid_source_passes(self) -> None:
        self.assertTrue(validate_source(self.valid_source()).valid)

    def test_nested_latex_braces_are_not_template_markers(self) -> None:
        result = validate_source(
            self.valid_source()
            + r"\href{https://example.org}{\texttt{\small GitHub}}"
        )
        self.assertTrue(result.valid)
        self.assertNotIn(
            "unresolved_template_marker",
            {item.code for item in result.diagnostics},
        )

    def test_detects_markers_tabs_artifacts_and_missing_sections(self) -> None:
        result = validate_source("EDUCATION\t\nSKILLS\ntextbf{oops}\n<< value >>")
        codes = {item.code for item in result.diagnostics}
        self.assertFalse(result.valid)
        self.assertTrue(
            {
                "unresolved_template_marker",
                "tab_character",
                "malformed_textbf",
                "missing_required_section",
            }.issubset(codes)
        )

    def test_placeholder_is_a_warning(self) -> None:
        result = validate_source(self.valid_source() + "TODO")
        self.assertTrue(result.valid)
        self.assertEqual(result.diagnostics[0].severity, "warning")

    def test_missing_pdf_is_structured(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = validate_pdf(Path(directory) / "missing.pdf")
        self.assertFalse(result.valid)
        self.assertEqual(result.diagnostics[0].code, "missing_pdf")


if __name__ == "__main__":
    unittest.main()
