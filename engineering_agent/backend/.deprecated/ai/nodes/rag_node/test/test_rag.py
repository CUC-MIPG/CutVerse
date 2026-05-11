"""
RAG 查询测试脚本

使用新的 FastAPI 端点测试 RAG 查询功能。
"""
import requests
import json

# FastAPI 后端地址（默认端口 8001）
url = "http://127.0.0.1:8001/api/rag/query"

payload = {
    "question": "给出线路的长度情况，根据step编号列写表格",
    "host": "127.0.0.1",
    "port": 8755,
    "top_k": 5,
    "task_id": "17a128b1-c600-4fcb-bd33-220142be54c4",
}

print(f"🔍 发送查询请求到: {url}")
print(f"📝 问题: {payload['question']}")
print()

try:
    response = requests.post(url, json=payload, headers={"Content-Type": "application/json"})
    response.raise_for_status()
    result = response.json()
    print("✅ 查询成功:")
    print(json.dumps(result, ensure_ascii=False, indent=2))
except requests.exceptions.ConnectionError:
    print("❌ 连接失败: 请确保后端服务正在运行")
    print("   启动命令: cd backend && python -m app.main")
except requests.exceptions.HTTPError as e:
    print(f"❌ HTTP 错误: {e}")
    print(f"   响应: {response.text}")
except Exception as e:
    print(f"❌ 错误: {e}")