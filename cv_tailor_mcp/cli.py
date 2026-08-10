"""Command-line setup and server launcher for cv-tailor-mcp."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from importlib.resources import as_file, files
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path.home() / ".cv-tailor"
DEFAULT_FACTS_PATH = DEFAULT_DATA_DIR / "cv_facts.yaml"
DEFAULT_OUTPUT_DIR = DEFAULT_DATA_DIR / "generated"
DEFAULT_CURSOR_CONFIG = Path.home() / ".cursor" / "mcp.json"


def _executable_path() -> str:
    invoked_as = Path(sys.argv[0]).expanduser()
    if invoked_as.exists():
        return str(invoked_as.resolve())
    candidate = shutil.which("cv-tailor-mcp")
    if candidate:
        return str(Path(candidate).resolve())
    raise FileNotFoundError(
        "Could not locate the cv-tailor-mcp executable. Install it with uv or pipx."
    )


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _load_cursor_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Cursor MCP config is not valid JSON: {path} ({exc})"
        ) from exc
    if not isinstance(data, dict):
        raise ValueError(f"Cursor MCP config must contain a JSON object: {path}")
    return data


def _create_facts_file(path: Path, force: bool) -> bool:
    if path.exists() and not force:
        return False
    resource = files("cv_tailor_mcp").joinpath(
        "examples", "cv_facts.example.yaml"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with as_file(resource) as example:
        shutil.copyfile(example, path)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return True


def _configure_cursor(
    config_path: Path,
    facts_path: Path,
    output_dir: Path,
    force: bool,
) -> bool:
    config = _load_cursor_config(config_path)
    servers = config.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError(
            f"'mcpServers' must be a JSON object in Cursor config: {config_path}"
        )
    if "cv-tailor" in servers and not force:
        return False

    env = {
        "CV_FACTS_PATH": str(facts_path),
        "CV_OUTPUT_DIR": str(output_dir),
    }
    pdflatex = shutil.which("pdflatex")
    if pdflatex:
        env["PDFLATEX_PATH"] = pdflatex
    servers["cv-tailor"] = {
        "type": "stdio",
        "command": _executable_path(),
        "args": ["serve"],
        "env": env,
    }
    _atomic_write_json(config_path, config)
    return True


def init_command(args: argparse.Namespace) -> int:
    facts_path = Path(args.facts_path).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    cursor_config = Path(args.cursor_config).expanduser().resolve()

    output_dir.mkdir(parents=True, exist_ok=True)
    facts_created = _create_facts_file(facts_path, args.force)
    cursor_changed = False
    if not args.no_cursor:
        cursor_changed = _configure_cursor(
            cursor_config, facts_path, output_dir, args.force
        )

    print("cv-tailor-mcp is ready.")
    print(f"  Facts:  {facts_path}")
    print(f"  Output: {output_dir}")
    print(
        "  Created a private facts file from the fictional example."
        if facts_created
        else "  Kept the existing facts file."
    )
    if args.no_cursor:
        print("  Cursor configuration was skipped.")
    elif cursor_changed:
        print(f"  Added cv-tailor to Cursor: {cursor_config}")
    else:
        print("  Kept the existing cv-tailor Cursor configuration.")

    if not shutil.which("pdflatex"):
        print(
            "\nWarning: pdflatex was not found. The MCP can render .tex files, "
            "but compile_cv needs a LaTeX distribution."
        )
    print("\nNext:")
    print(f"  1. Replace the fictional information in {facts_path}")
    if not args.no_cursor:
        print("  2. Restart Cursor so it discovers the MCP server")
        print("  3. Ask Cursor to call list_tags")
    return 0


def doctor_command(args: argparse.Namespace) -> int:
    checks = {
        "facts file": Path(args.facts_path).expanduser().resolve().is_file(),
        "output directory": Path(args.output_dir).expanduser().resolve().is_dir(),
        "pdflatex": shutil.which("pdflatex") is not None,
    }
    for label, passed in checks.items():
        print(f"{'OK' if passed else 'MISSING'}  {label}")
    return 0 if all(checks.values()) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cv-tailor-mcp",
        description="Set up and run the local CV Tailor MCP server.",
    )
    commands = parser.add_subparsers(dest="command")
    init_parser = commands.add_parser(
        "init", help="Create local CV data and configure Cursor."
    )
    init_parser.add_argument("--facts-path", default=str(DEFAULT_FACTS_PATH))
    init_parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    init_parser.add_argument("--cursor-config", default=str(DEFAULT_CURSOR_CONFIG))
    init_parser.add_argument("--no-cursor", action="store_true")
    init_parser.add_argument("--force", action="store_true")
    init_parser.set_defaults(handler=init_command)

    doctor_parser = commands.add_parser("doctor", help="Check local dependencies.")
    doctor_parser.add_argument("--facts-path", default=str(DEFAULT_FACTS_PATH))
    doctor_parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    doctor_parser.set_defaults(handler=doctor_command)

    serve_parser = commands.add_parser("serve", help="Run the stdio MCP server.")
    serve_parser.set_defaults(handler=None)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "serve":
        from cv_tailor_mcp.server import main as serve

        serve()
        return
    if not hasattr(args, "handler"):
        parser.print_help()
        return
    raise SystemExit(args.handler(args))


if __name__ == "__main__":
    main()
