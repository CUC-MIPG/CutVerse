"""
RAG Node - 基于 RAG 的智能查询和报告生成模块

工作流程：
1. 根据用户 query，AI 生成具体的查询 queries
2. 调用 RAG API 获取相关文档和图片
3. AI 根据检索结果生成详细报告
"""

from .rag_node import RAGNode, RAGNodeConfig

__all__ = ["RAGNode", "RAGNodeConfig"]


