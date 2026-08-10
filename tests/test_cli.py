from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cv_tailor_mcp.cli import init_command


class InitCommandTests(unittest.TestCase):
    def test_init_creates_files_and_preserves_existing_data(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            facts_path = root / "data" / "facts.yaml"
            output_dir = root / "data" / "generated"
            cursor_config = root / "cursor" / "mcp.json"
            args = argparse.Namespace(
                facts_path=str(facts_path),
                output_dir=str(output_dir),
                cursor_config=str(cursor_config),
                no_cursor=False,
                force=False,
            )

            with patch(
                "cv_tailor_mcp.cli._executable_path",
                return_value="/tools/cv-tailor-mcp",
            ):
                self.assertEqual(init_command(args), 0)

            config = json.loads(cursor_config.read_text(encoding="utf-8"))
            entry = config["mcpServers"]["cv-tailor"]
            self.assertEqual(entry["command"], "/tools/cv-tailor-mcp")
            self.assertEqual(entry["args"], ["serve"])
            self.assertEqual(entry["type"], "stdio")
            self.assertTrue(facts_path.is_file())
            self.assertTrue(output_dir.is_dir())

            facts_path.write_text("user-owned\n", encoding="utf-8")
            entry["custom"] = True
            cursor_config.write_text(json.dumps(config), encoding="utf-8")

            with patch(
                "cv_tailor_mcp.cli._executable_path", return_value="/new/tool"
            ):
                self.assertEqual(init_command(args), 0)

            self.assertEqual(facts_path.read_text(encoding="utf-8"), "user-owned\n")
            preserved = json.loads(cursor_config.read_text(encoding="utf-8"))
            self.assertTrue(preserved["mcpServers"]["cv-tailor"]["custom"])

    def test_init_preserves_other_mcp_servers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            cursor_config = root / "mcp.json"
            cursor_config.write_text(
                json.dumps({"mcpServers": {"other": {"command": "other"}}}),
                encoding="utf-8",
            )
            args = argparse.Namespace(
                facts_path=str(root / "facts.yaml"),
                output_dir=str(root / "generated"),
                cursor_config=str(cursor_config),
                no_cursor=False,
                force=False,
            )

            with patch(
                "cv_tailor_mcp.cli._executable_path",
                return_value="/tools/cv-tailor-mcp",
            ):
                init_command(args)

            config = json.loads(cursor_config.read_text(encoding="utf-8"))
            self.assertIn("other", config["mcpServers"])
            self.assertIn("cv-tailor", config["mcpServers"])


if __name__ == "__main__":
    unittest.main()
