#!/bin/bash

echo "=========================================="
echo "🛑 Stopping All Services"
echo "=========================================="

# 停止 Backend
echo "Stopping Backend..."
pkill -f "python3 -m app.main" 2>/dev/null && echo "✅ Backend stopped" || echo "ℹ️  Backend not running"

# 停止 RAG 索引器
echo "Stopping RAG Indexer..."
pkill -f "start_novethod_rag_indexer.py" 2>/dev/null && echo "✅ RAG Indexer stopped" || echo "ℹ️  RAG Indexer not running"

# 停止旧的 Pathway RAG（兼容）
pkill -f "start_useit_logs_indexing_server.py" 2>/dev/null
pkill -f "start_rag_server.py" 2>/dev/null

echo ""
echo "✅ All services stopped."

