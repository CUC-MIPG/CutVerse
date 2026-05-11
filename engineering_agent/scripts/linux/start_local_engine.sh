#!/bin/bash

echo "=========================================="
echo "Starting Local Engine (Linux Stub)"
echo "=========================================="
echo ""
echo "WARNING: The Local Engine relies on AutoCAD and Windows COM interfaces (pywin32)."
echo "It typically CANNOT run on standard Ubuntu/Linux environments."
echo ""
echo "If you are using WSL2, you should run the 'start_local_engine.bat' on Windows side,"
echo "and ensure networking is configured to allow connection from WSL."
echo ""
echo "If you are strictly on Linux and only need partial functionality (e.g. pure math/Excel),"
echo "you may try running it, but expect errors."
echo ""
read -p "Press Enter to try running anyway (or Ctrl+C to cancel)..."

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$PROJECT_ROOT/local_engine"

export PYTHONPATH=$PYTHONPATH:.
python3 main.py

