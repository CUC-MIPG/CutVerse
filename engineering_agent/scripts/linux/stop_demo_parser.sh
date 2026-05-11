#!/bin/bash

# ==========================================
#      Stopping Demo Parser Services
# ==========================================

echo "=========================================="
echo "     Stopping Demo Parser Services"
echo "=========================================="
echo ""

# Ports used by demo parser services (1800X series)
# 注: video_service (18001) 已改为本地库
PORTS=(18002 18005 18007 18008 18009)

for port in "${PORTS[@]}"; do
    echo "Checking port ${port}..."
    
    # Find and kill process on this port
    pid=$(lsof -ti:${port} 2>/dev/null)
    
    if [ -n "$pid" ]; then
        echo "  Killing process ${pid} on port ${port}"
        kill -9 $pid 2>/dev/null
    else
        echo "  No process found on port ${port}"
    fi
done

echo ""
echo "✅ All Demo Parser services stopped."
