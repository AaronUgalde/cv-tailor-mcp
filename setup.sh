#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
.venv/bin/pip install --upgrade pip >/dev/null
.venv/bin/pip install -e .

echo ""
echo "Done. Server entry point for your MCP client config:"
echo "  command: $(pwd)/.venv/bin/python"
echo "  args:    [\"$(pwd)/server.py\"]"
echo ""
echo "Next steps:"
echo "  1. Copy examples/cv_facts.example.yaml somewhere private and fill it in with your own CV."
echo "  2. Register the server in your MCP client (see README.md) with CV_FACTS_PATH and CV_OUTPUT_DIR"
echo "     pointing at your own files."
