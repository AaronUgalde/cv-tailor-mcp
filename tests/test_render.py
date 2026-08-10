from __future__ import annotations

import unittest

from cv_tailor_mcp.tools.render import RenderError, _resolve_bullets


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


if __name__ == "__main__":
    unittest.main()
