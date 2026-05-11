#!/bin/bash

# RAG 索引器启动脚本（Pathway → Qdrant）
# 注意：需要先在 Windows 上启动 Qdrant 服务（python start_qdrant.py）

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RAG_DIR="$PROJECT_ROOT/rag"

echo "=========================================="
echo "🚀 Starting RAG Indexer (Linux/WSL)"
echo "=========================================="
echo "Project Root: $PROJECT_ROOT"
echo "RAG Dir: $RAG_DIR"

cd "$RAG_DIR"

# 检查 Python 是否可用
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: python3 not found."
    exit 1
fi

# 加载 .env 文件
if [ -f "$RAG_DIR/.env" ]; then
    echo "📄 Loading .env file..."
    export $(grep -v '^#' "$RAG_DIR/.env" | xargs)
fi

# 设置 PYTHONPATH
export PYTHONPATH=$PYTHONPATH:$RAG_DIR/src

# 如果在 WSL 中运行，自动检测 Windows 主机 IP
if grep -qi microsoft /proc/version 2>/dev/null; then
    if [ -z "$RAG_QDRANT_HOST" ]; then
        WINDOWS_IP=$(cat /etc/resolv.conf | grep nameserver | awk '{print $2}')
        export RAG_QDRANT_HOST=$WINDOWS_IP
        echo "🔍 Detected WSL environment, using Windows IP: $RAG_QDRANT_HOST"
    fi
fi

echo ""
echo "📡 Qdrant Host: ${RAG_QDRANT_HOST:-localhost}"
echo "📡 Qdrant Port: ${RAG_QDRANT_PORT:-6333}"
echo ""
echo "⚠️  请确保 Qdrant 服务已在 Windows 上启动："
echo "   cd rag && python start_qdrant.py"
echo ""

# 启动 RAG 索引器
python3 start_novethod_rag_indexer.py

