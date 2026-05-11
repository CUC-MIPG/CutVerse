#!/bin/bash

# RAG 服务启动脚本（别名，指向 start_rag_indexer.sh）
# 此脚本保留为向后兼容

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=========================================="
echo "🚀 Starting RAG Service"
echo "=========================================="
echo ""
echo "ℹ️  此脚本现在使用新的 RAG 索引器（Pathway → Qdrant）"
echo ""

# 调用新的索引器脚本
exec "$SCRIPT_DIR/start_rag_indexer.sh"

