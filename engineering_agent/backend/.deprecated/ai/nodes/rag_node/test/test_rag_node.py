"""
RAG Node 测试脚本

测试 RAG Node 的完整工作流：
1. 查询扩展
2. RAG 检索
3. 报告生成
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from rag_node import RAGNode, RAGNodeConfig


async def test_rag_node():
    """测试 RAG Node"""
    
    # 配置
    config = RAGNodeConfig(
        rag_api_host="127.0.0.1",
        rag_api_port=8001,
        indexing_host="127.0.0.1",
        indexing_port=8755,
        task_id="17a128b1-c600-4fcb-bd33-220142be54c4",
        top_k=5,
        model="gpt-5.1",
    )
    
    node = RAGNode(config)
    
    print("=" * 70)
    print("🔍 RAG Node 测试")
    print("=" * 70)
    
    # 测试问题
    test_questions = [
        "给出线路的长度情况，根据step编号列写表格",
        # "总结一下所有的操作步骤",
    ]
    
    for question in test_questions:
        print(f"\n📝 问题: {question}")
        print("-" * 70)
        
        report_content = []
        
        async for event in node.run(question, expand_query=True, include_images=True):
            event_type = event.get("type")
            content = event.get("content")
            
            if event_type == "token":
                # 流式输出报告内容
                print(content, end="", flush=True)
                report_content.append(content)
                
            elif event_type == "status":
                print(f"\n⏳ {content}")
                
            elif event_type == "queries":
                print(f"🔄 扩展查询:")
                for i, q in enumerate(content, 1):
                    print(f"   {i}. {q}")
                    
            elif event_type == "retrieval_info":
                print(f"📊 检索到 {content['chunks_count']} 个文档块，{content['screenshots_count']} 张截图")
                
            elif event_type == "screenshots":
                print(f"\n\n📷 相关截图 ({len(content)} 张):")
                for i, path in enumerate(content[:5], 1):  # 只显示前5张
                    print(f"   {i}. {path}")
                if len(content) > 5:
                    print(f"   ... 还有 {len(content) - 5} 张")
                    
            elif event_type == "error":
                print(f"\n❌ 错误: {content}")
        
        print("\n" + "-" * 70)
        print(f"✅ 报告生成完成，共 {len(''.join(report_content))} 字符")
        print("=" * 70)


async def test_query_expansion_only():
    """只测试查询扩展功能"""
    
    config = RAGNodeConfig(model="gpt-5.1-mini")
    node = RAGNode(config)
    
    print("=" * 70)
    print("🔄 查询扩展测试")
    print("=" * 70)
    
    test_questions = [
        "这个项目的整体设计方案是什么？",
        "给出线路长度的详细信息",
        "总结一下所有操作步骤并分析效果",
    ]
    
    for question in test_questions:
        print(f"\n原始问题: {question}")
        queries = await node.expand_queries(question)
        print("扩展后的查询:")
        for i, q in enumerate(queries, 1):
            print(f"  {i}. {q}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="RAG Node 测试")
    parser.add_argument(
        "--mode",
        choices=["full", "expand"],
        default="full",
        help="测试模式: full=完整流程, expand=只测试查询扩展"
    )
    parser.add_argument(
        "-q", "--question",
        type=str,
        default=None,
        help="自定义测试问题"
    )
    parser.add_argument(
        "-t", "--task_id",
        type=str,
        default="17a128b1-c600-4fcb-bd33-220142be54c4",
        help="Task ID"
    )
    
    args = parser.parse_args()
    
    if args.mode == "expand":
        asyncio.run(test_query_expansion_only())
    else:
        asyncio.run(test_rag_node())


