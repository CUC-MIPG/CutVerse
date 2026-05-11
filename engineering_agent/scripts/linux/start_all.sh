#!/bin/bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=========================================="
echo "🚀 Starting All Services (Background Mode)"
echo "=========================================="

# 1. Start Backend
echo "[1/2] Starting Backend..."
nohup "$SCRIPT_DIR/start_backend.sh" > "$SCRIPT_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
echo "✅ Backend started with PID: $BACKEND_PID (Logs: scripts/linux/backend.log)"

# 2. Start RAG Indexer
echo "[2/2] Starting RAG Indexer..."
nohup "$SCRIPT_DIR/start_rag_indexer.sh" > "$SCRIPT_DIR/rag_indexer.log" 2>&1 &
RAG_PID=$!
echo "✅ RAG Indexer started with PID: $RAG_PID (Logs: scripts/linux/rag_indexer.log)"

echo ""
echo "=========================================="
echo "⚠️  注意：请确保 Qdrant 服务已在 Windows 上启动！"
echo "   cd rag && python start_qdrant.py"
echo "=========================================="
echo ""
echo "Services are running in the background."
echo "To stop them, run: ./stop_all.sh"

