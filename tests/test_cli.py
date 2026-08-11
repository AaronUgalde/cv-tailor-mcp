from __future__ import annotations

import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cv_tailor_mcp.cli import build_parser, configure_command, init_command


class InitCommandTests(unittest.TestCase):
    def _args(self, root: Path, **overrides: object) -> argparse.Namespace:
        values: dict[str, object] = {
            "facts_path": str(root / "facts.yaml"),
            "output_dir": str(root / "generated"),
            "cursor_config": str(root / "cursor" / "mcp.json"),
            "no_cursor": False,
            "force_config": False,
            "force_facts": False,
        }
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_init_creates_files_and_preserves_existing_data(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            facts_path = root / "data" / "facts.yaml"
            output_dir = root / "data" / "generated"
            cursor_config = root / "cursor" / "mcp.json"
            args = self._args(
                root,
                facts_path=str(facts_path),
                output_dir=str(output_dir),
                cursor_config=str(cursor_config),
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
            args = self._args(
                root,
                cursor_config=str(cursor_config),
            )

            with patch(
                "cv_tailor_mcp.cli._executable_path",
                return_value="/tools/cv-tailor-mcp",
            ):
                init_command(args)

            config = json.loads(cursor_config.read_text(encoding="utf-8"))
            self.assertIn("other", config["mcpServers"])
            self.assertIn("cv-tailor", config["mcpServers"])

    def test_force_config_never_overwrites_facts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            facts = root / "facts.yaml"
            facts.write_text("mine\n", encoding="utf-8")
            config = root / "mcp.json"
            config.write_text(
                json.dumps(
                    {"mcpServers": {"cv-tailor": {"command": "custom"}}}
                ),
                encoding="utf-8",
            )
            args = self._args(
                root,
                facts_path=str(facts),
                cursor_config=str(config),
                force_config=True,
            )

            with patch(
                "cv_tailor_mcp.cli._executable_path", return_value="/new/tool"
            ):
                init_command(args)

            self.assertEqual(facts.read_text(encoding="utf-8"), "mine\n")
            entry = json.loads(config.read_text())["mcpServers"]["cv-tailor"]
            self.assertEqual(entry["command"], "/new/tool")

    def test_force_facts_does_not_overwrite_existing_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            facts = root / "facts.yaml"
            facts.write_text("mine\n", encoding="utf-8")
            config = root / "mcp.json"
            original = {"mcpServers": {"cv-tailor": {"command": "custom"}}}
            config.write_text(json.dumps(original), encoding="utf-8")
            args = self._args(
                root,
                facts_path=str(facts),
                cursor_config=str(config),
                force_facts=True,
            )

            init_command(args)

            self.assertNotEqual(facts.read_text(encoding="utf-8"), "mine\n")
            self.assertEqual(json.loads(config.read_text()), original)

    def test_old_force_is_rejected_with_replacement_flags(self) -> None:
        error = io.StringIO()
        with contextlib.redirect_stderr(error), self.assertRaises(SystemExit):
            build_parser().parse_args(["init", "--force"])
        self.assertIn("--force-config and/or --force-facts", error.getvalue())


class ConfigureCommandTests(unittest.TestCase):
    def _args(self, root: Path, **overrides: object) -> argparse.Namespace:
        values: dict[str, object] = {
            "client": "all",
            "cursor_config": str(root / "cursor.json"),
            "claude_config": str(root / "claude.json"),
            "project_dir": None,
            "facts_path": str(root / "facts.yaml"),
            "output_dir": str(root / "output"),
            "force_config": False,
        }
        values.update(overrides)
        return argparse.Namespace(**values)

    @patch("cv_tailor_mcp.cli.shutil.which", return_value="/usr/bin/pdflatex")
    @patch(
        "cv_tailor_mcp.cli._executable_path",
        return_value="/tools/cv-tailor-mcp",
    )
    def test_migrates_legacy_cursor_and_backs_up(
        self, _executable: object, _which: object
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_path = root / "cursor.json"
            original = {
                "theme": "dark",
                "mcpServers": {
                    "other": {"command": "other"},
                    "cv-tailor": {
                        "command": "/usr/bin/python",
                        "args": ["/old/cv_tailor_mcp/server.py"],
                        "env": {"CUSTOM": "yes", "CV_FACTS_PATH": "/old/facts"},
                    },
                },
            }
            config_path.write_text(json.dumps(original), encoding="utf-8")

            configure_command(
                self._args(root, client="cursor", cursor_config=str(config_path))
            )

            self.assertEqual(
                json.loads(Path(f"{config_path}.bak").read_text()), original
            )
            config = json.loads(config_path.read_text())
            self.assertEqual(config["theme"], "dark")
            self.assertIn("other", config["mcpServers"])
            entry = config["mcpServers"]["cv-tailor"]
            self.assertEqual(entry["command"], "/tools/cv-tailor-mcp")
            self.assertEqual(entry["args"], ["serve"])
            self.assertEqual(entry["type"], "stdio")
            self.assertEqual(entry["env"]["CUSTOM"], "yes")
            self.assertEqual(
                entry["env"]["CV_FACTS_PATH"], str((root / "facts.yaml").resolve())
            )
            self.assertEqual(
                entry["env"]["CV_OUTPUT_DIR"], str((root / "output").resolve())
            )
            self.assertEqual(entry["env"]["PDFLATEX_PATH"], "/usr/bin/pdflatex")

    @patch(
        "cv_tailor_mcp.cli._executable_path",
        return_value="/tools/cv-tailor-mcp",
    )
    def test_claude_explicit_path_uses_compatible_shape(
        self, _executable: object
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            claude_path = root / "explicit" / "claude.json"
            configure_command(
                self._args(
                    root, client="claude", claude_config=str(claude_path)
                )
            )

            entry = json.loads(claude_path.read_text())["mcpServers"]["cv-tailor"]
            self.assertNotIn("type", entry)
            self.assertEqual(entry["args"], ["serve"])
            self.assertFalse((root / "cursor.json").exists())

    @patch(
        "cv_tailor_mcp.cli._executable_path",
        return_value="/tools/cv-tailor-mcp",
    )
    def test_all_clients_use_project_paths(self, _executable: object) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            args = self._args(
                root,
                project_dir=str(project),
                cursor_config=None,
                claude_config=None,
            )
            configure_command(args)

            cursor = project / ".cursor" / "mcp.json"
            claude = project / ".mcp.json"
            self.assertTrue(cursor.is_file())
            self.assertTrue(claude.is_file())
            self.assertIn(
                "type",
                json.loads(cursor.read_text())["mcpServers"]["cv-tailor"],
            )
            self.assertNotIn(
                "type",
                json.loads(claude.read_text())["mcpServers"]["cv-tailor"],
            )

    @patch(
        "cv_tailor_mcp.cli._executable_path",
        return_value="/tools/cv-tailor-mcp",
    )
    def test_current_entry_is_idempotent_without_backup(
        self, _executable: object
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            config_path = root / "cursor.json"
            entry = {
                "type": "stdio",
                "command": "/custom/tool",
                "args": ["serve"],
                "env": {"CUSTOM": "value"},
            }
            original = {"mcpServers": {"cv-tailor": entry}}
            config_path.write_text(json.dumps(original), encoding="utf-8")

            configure_command(
                self._args(root, client="cursor", cursor_config=str(config_path))
            )

            self.assertEqual(json.loads(config_path.read_text()), original)
            self.assertFalse(Path(f"{config_path}.bak").exists())


if __name__ == "__main__":
    unittest.main()
