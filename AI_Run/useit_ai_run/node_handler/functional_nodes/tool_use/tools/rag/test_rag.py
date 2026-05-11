#!/usr/bin/env python
"""
RAG Tool 独立测试脚本

测试 RAG 检索功能，包括 Query Extend 和并行检索。
"""

import asyncio
import sys
import os

# 添加项目根目录到 Python 路径
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../../.."))
sys.path.insert(0, project_root)

# 加载环境变量
from dotenv import load_dotenv
load_dotenv(os.path.join(project_root, ".env"))

# 使用完整的模块路径导入
from useit_ai_run.node_handler.functional_nodes.tool_use.tools.rag.tool import RAGTool


async def test_rag_streaming():
    """测试 RAG 流式搜索"""
    print("=" * 60)
    print("RAG Tool Streaming Test")
    print("=" * 60)
    
    # 创建 RAGTool 实例
    rag_tool = RAGTool(
        rag_url=os.getenv("RAG_URL", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        enable_query_extend=True,
        max_sub_queries=3,
        top_k=5,
    )
    
    query = "Grounding GUI Anything abstract"
    print(f"\nQuery: {query}")
    print("-" * 60)
    
    # 流式搜索
    print("\n[Streaming Progress Events]")
    async for event in rag_tool.search_streaming(query, top_k=5):
        event_type = event.get("type", "")
        
        if event_type == "rag_progress":
            stage = event.get("stage", "")
            message = event.get("message", "")
            print(f"  [{stage}] {message}")
            
            # 显示子查询
            if "queries" in event:
                for q in event["queries"]:
                    status = q.get("status", "")
                    query_text = q.get("query", "")[:50]
                    results = q.get("results_count", 0)
                    print(f"    - [{status}] {query_text}... ({results} results)")
        
        elif event_type == "rag_complete":
            result = event.get("result", {})
            print("\n" + "=" * 60)
            print("[Search Complete]")
            print("=" * 60)
            
            # 显示子查询
            sub_queries = result.get("sub_queries", [])
            if sub_queries:
                print(f"\nSub-queries ({len(sub_queries)}):")
                for i, sq in enumerate(sub_queries, 1):
                    print(f"  {i}. {sq}")
            
            # 显示结果
            chunks = result.get("chunks", [])
            print(f"\nFound {len(chunks)} chunks:")
            for i, chunk in enumerate(chunks, 1):
                score = chunk.get("score", 0)
                content = chunk.get("content", "")[:200]
                path = chunk.get("path", "N/A")
                print(f"\n--- Chunk {i} (score: {score:.2f}) ---")
                print(f"Path: {path}")
                print(f"Content: {content}...")
            
            # 显示元数据
            metadata = result.get("metadata", {})
            print(f"\n[Metadata]")
            print(f"  Total results: {metadata.get('total_results', 0)}")
            print(f"  Extend time: {metadata.get('extend_time', 0)}s")
            print(f"  Search time: {metadata.get('search_time', 0)}s")
            print(f"  Total time: {metadata.get('total_time', 0)}s")
    
    # 关闭资源
    await rag_tool.close()


async def test_rag_simple():
    """测试 RAG 简单搜索（不带流式）"""
    print("\n" + "=" * 60)
    print("RAG Tool Simple Test (invoke)")
    print("=" * 60)
    
    rag_tool = RAGTool(
        rag_url=os.getenv("RAG_URL", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        enable_query_extend=True,
        max_sub_queries=3,
    )
    
    query = "Grounding GUI Anything abstract"
    print(f"\nQuery: {query}")
    print("-" * 60)
    
    # 调用 invoke（返回 LLM 格式化文本）
    result = await rag_tool.invoke(query, top_k=5)
    print("\n[LLM Formatted Result]")
    print(result)
    
    await rag_tool.close()


async def main():
    print("\n🔍 Starting RAG Tool Tests...\n")
    
    # 显示配置
    rag_url = os.getenv("RAG_URL", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")[:20] + "..." if os.getenv("OPENAI_API_KEY") else "NOT SET"
    
    print(f"RAG_URL: {rag_url}")
    print(f"OPENAI_API_KEY: {openai_key}")
    
    if not rag_url:
        print("\n⚠️  Warning: RAG_URL not set, will use mock results")
    
    # 运行流式测试
    await test_rag_streaming()
    
    # 运行简单测试
    # await test_rag_simple()
    
    print("\n✅ Tests completed!")


if __name__ == "__main__":
    asyncio.run(main())
