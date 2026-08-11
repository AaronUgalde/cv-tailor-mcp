from __future__ import annotations

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from cv_tailor_mcp.models import RenderCVRequest
from cv_tailor_mcp.tools.render import RenderError, _resolve_bullets, render_cv


class BulletOverrideTests(unittest.TestCase):
    def setUp(self) -> None:
        self.entry = {
            "bullets": [
                {"id": "original", "text": "Original text"},
                {"id": "second", "text": "Second text"},
            ]
        }

    def test_override_is_ephemeral(self) -> None:
        resolved = _resolve_bullets(
            self.entry,
            ["original", "second"],
            {"original": "Tailored text"},
            ["One-off bullet"],
            "job",
        )

        self.assertEqual(
            resolved, ["Tailored text", "Second text", "One-off bullet"]
        )
        self.assertEqual(self.entry["bullets"][0]["text"], "Original text")

    def test_override_must_reference_a_selected_bullet(self) -> None:
        with self.assertRaises(RenderError):
            _resolve_bullets(
                self.entry,
                ["original"],
                {"second": "Unused rewrite"},
                None,
                "job",
            )


class TypedRenderingTests(unittest.TestCase):
    def test_new_text_is_escaped_and_fact_latex_remains_trusted(self) -> None:
        facts = {
            "person": {
                "name": "Jane \\textbf{Doe}",
                "location": "A",
                "email": "a@example.com",
                "phone": "1",
                "linkedin_url": "https://example.com",
                "linkedin_label": "LinkedIn",
                "github_url": "https://example.com",
                "github_label": "GitHub",
            },
            "education": [],
            "skill_groups": [],
            "experience": [
                {
                    "id": "job",
                    "company": "R\\&D",
                    "location": "Remote",
                    "title": "Engineer",
                    "dates": "Now",
                    "bullets": [{"id": "fact", "text": "Trusted \\textbf{fact}"}],
                }
            ],
            "projects": [],
        }
        original = deepcopy(facts)
        template = (
            "<< person.name >>|<< tagline >>|"
            "<% for job in experience %><< job.company >>|"
            "<% for bullet in job.bullets %><< bullet >><% endfor %><% endfor %>"
        )
        request = RenderCVRequest.model_validate(
            {
                "variant": "safe",
                "tagline": "C++ & Python_3",
                "experience": [
                    {
                        "id": "job",
                        "bullet_ids": ["fact"],
                        "bullet_overrides": {"fact": "New 50% result"},
                        "header_override": {"company": "A&B"},
                    }
                ],
            }
        )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            template_path = root / "template.tex.j2"
            template_path.write_text(template, encoding="utf-8")
            result = render_cv(facts, template_path, root, request)
            rendered = Path(result["tex_path"]).read_text(encoding="utf-8")

        self.assertIn("Jane \\textbf{Doe}", rendered)
        self.assertIn(r"C++ \& Python\_3", rendered)
        self.assertIn(r"A\&B", rendered)
        self.assertIn(r"New 50\% result", rendered)
        self.assertEqual(facts, original)

    def test_structured_raw_latex_is_not_escaped(self) -> None:
        request = RenderCVRequest.model_validate(
            {"variant": "raw", "tagline": {"latex": r"\textbf{Backend}"}}
        )
        self.assertEqual(request.tagline.latex, r"\textbf{Backend}")


if __name__ == "__main__":
    unittest.main()
