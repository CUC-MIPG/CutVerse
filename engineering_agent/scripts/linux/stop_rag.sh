#!/bin/bash

# 停止 RAG 相关服务

echo "=========================================="
echo "🛑 Stopping RAG Services"
echo "=========================================="

# 停止 RAG 索引器
echo "Stopping RAG Indexer..."
pkill -f "start_novethod_rag_indexer.py" 2>/dev/null && echo "✅ RAG Indexer stopped" || echo "ℹ️  RAG Indexer not running"

# 停止 Qdrant（如果是通过 Python 启动的）
echo "Stopping Qdrant..."
pkill -f "start_qdrant.py" 2>/dev/null && echo "✅ Qdrant stopped" || echo "ℹ️  Qdrant not running"
pkill -f "qdrant" 2>/dev/null

echo ""
echo "✅ Done"

