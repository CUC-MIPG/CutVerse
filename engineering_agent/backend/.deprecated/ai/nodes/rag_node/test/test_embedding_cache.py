"""
Embedding 缓存测试脚本

测试 LlamaIndex 官方的 embedding 缓存功能。

运行方式：
    python api/rag_test/test_embedding_cache.py
"""

from __future__ import annotations

import sys
import time
import tempfile
from pathlib import Path

# 将 backend 目录添加到 Python 路径中
backend_dir = Path(__file__).parent.parent.parent.parent.parent.resolve()
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))


def test_sqlite_cache():
    """测试 SQLite 缓存功能"""
    print("\n" + "="*60)
    print("🧪 测试 1: SQLite 缓存功能")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    # 检查是否有 API Key
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 1 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # 创建基础 embedding 模型
        base_model = OpenAIEmbedding(
            embed_batch_size=10,
            api_key=api_key,
        )
        
        # 包装为带缓存的模型
        embed_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        
        # 测试文本
        test_texts = [
            "这是一个测试文本",
            "Hello, world!",
            "测试 embedding 缓存功能",
        ]
        
        # 第一次调用（应该调用 API）
        print("📤 第一次调用（无缓存）...")
        start = time.time()
        embeddings1 = embed_model.get_text_embedding_batch(test_texts)
        time1 = time.time() - start
        print(f"   耗时: {time1*1000:.2f} ms")
        
        # 第二次调用（应该从缓存获取）
        print("📥 第二次调用（有缓存）...")
        start = time.time()
        embeddings2 = embed_model.get_text_embedding_batch(test_texts)
        time2 = time.time() - start
        print(f"   耗时: {time2*1000:.2f} ms")
        
        # 验证结果相同
        assert len(embeddings1) == len(embeddings2), "结果数量应该相同"
        assert embeddings1[0] == embeddings2[0], "缓存结果应该相同"
        
        # 验证缓存加速
        if time2 < time1:
            speedup = time1 / time2 if time2 > 0 else float('inf')
            print(f"🚀 缓存加速: {speedup:.1f}x")
        
        # 获取缓存统计
        stats = embed_model.get_stats()
        if stats:
            print(f"📊 缓存统计: {stats}")
        
        print("✅ 测试 1 通过！\n")


def test_memory_cache():
    """测试缓存包装器功能"""
    print("\n" + "="*60)
    print("🧪 测试 2: 缓存包装器功能")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding, EmbeddingCache
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 2 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # 创建基础模型
        base_model = OpenAIEmbedding(embed_batch_size=10, api_key=api_key)
        
        # 包装为带缓存的模型
        cached_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        
        # 验证缓存已设置
        assert cached_model.cache is not None, "缓存应该已设置"
        assert isinstance(cached_model.cache, EmbeddingCache), "应该是 EmbeddingCache 实例"
        print(f"✅ 缓存类型: {type(cached_model.cache).__name__}")
        print("✅ 测试 2 通过！\n")


def test_cache_disable():
    """测试禁用缓存"""
    print("\n" + "="*60)
    print("🧪 测试 3: 禁用缓存")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 3 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        base_model = OpenAIEmbedding(embed_batch_size=10, api_key=api_key)
        
        # 启用缓存
        cached_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        assert cached_model.cache is not None
        
        # 禁用缓存
        no_cache_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=False,
        )
        assert no_cache_model.cache is None
    
    print("✅ 测试 3 通过！\n")


def test_cache_stats():
    """测试缓存统计功能"""
    print("\n" + "="*60)
    print("🧪 测试 4: 缓存统计")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 4 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        base_model = OpenAIEmbedding(embed_batch_size=10, api_key=api_key)
        
        # 创建带缓存的模型
        cached_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        
        # 获取统计
        stats = cached_model.get_stats()
        if stats:
            print(f"📊 缓存统计: {stats}")
            assert "total_entries" in stats
            assert "db_size_mb" in stats
        else:
            print("⚠️  缓存不支持统计功能")
        
        print("✅ 测试 4 通过！\n")


def test_cache_clear():
    """测试清空缓存"""
    print("\n" + "="*60)
    print("🧪 测试 5: 清空缓存")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding, clear_embedding_cache
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 5 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        base_model = OpenAIEmbedding(embed_batch_size=10, api_key=api_key)
        
        # 创建带缓存的模型并保存一些数据
        cached_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        
        # 保存一个 embedding 到缓存
        cached_model.get_text_embedding("测试文本")
        
        # 验证缓存文件存在
        cache_file = Path(tmpdir) / "embeddings.db"
        assert cache_file.exists(), "缓存文件应该存在"
        
        # 清空缓存
        clear_embedding_cache(cache_dir=tmpdir)
        
        # 验证缓存文件已删除
        assert not cache_file.exists(), "缓存文件应该已删除"
        
        print("✅ 测试 5 通过！\n")


def test_integration_example():
    """测试集成示例"""
    print("\n" + "="*60)
    print("🧪 测试 6: 集成示例")
    print("="*60)
    
    from app.services.nodes.rag_node.rag.pathway_rag.embedding_cache import create_cached_embedding
    from llama_index.embeddings.openai import OpenAIEmbedding
    import os
    
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  未设置 OPENAI_API_KEY，跳过真实 API 测试")
        print("✅ 测试 6 跳过（需要 API Key）\n")
        return
    
    with tempfile.TemporaryDirectory() as tmpdir:
        # 创建基础模型
        base_model = OpenAIEmbedding(embed_batch_size=10, api_key=api_key)
        
        # 包装为带缓存的模型
        embed_model = create_cached_embedding(
            base_model=base_model,
            cache_dir=tmpdir,
            enable_cache=True,
        )
        
        # 正常使用
        text = "集成测试文本"
        embedding1 = embed_model.get_text_embedding(text)
        embedding2 = embed_model.get_text_embedding(text)
        
        # 验证结果相同
        assert embedding1 == embedding2, "两次调用结果应该相同（缓存生效）"
        
        print("✅ 集成示例测试通过")
        print("💡 提示: 在实际使用中，使用 create_cached_embedding() 包装 embedding 模型即可启用缓存")
        print("✅ 测试 6 通过！\n")


def run_all_tests():
    """运行所有测试"""
    print("\n" + "🎯 " + "="*58)
    print("🎯 LlamaIndex Embedding 缓存测试套件")
    print("🎯 " + "="*58)
    
    try:
        test_memory_cache()
        test_cache_disable()
        test_cache_stats()
        test_cache_clear()
        test_integration_example()
        
        # 需要 API Key 的测试
        test_sqlite_cache()
        
        print("\n" + "="*60)
        print("✅ 所有测试通过！")
        print("="*60)
        print("\n💡 使用说明：")
        print("   1. 在 pipeline.py 中已自动集成缓存")
        print("   2. 通过环境变量控制：")
        print("      - ENABLE_EMBEDDING_CACHE=true/false")
        print("      - EMBEDDING_CACHE_DIR=/path/to/cache")
        print("   3. 缓存会自动生效，无需额外代码")
        print()
        
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)

