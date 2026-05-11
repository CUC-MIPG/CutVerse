"""测试缓存后端

使用方法：
    cd backend
    python -m app.services.nodes.rag_node.rag.cache.test_cache
"""

import os
import sys
import hashlib
from pathlib import Path

# 添加 backend 到 Python 路径
backend_dir = Path(__file__).parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(backend_dir))

# 设置默认后端为 SQLite
os.environ.setdefault("CAPTION_CACHE_BACKEND", "sqlite")


def test_sqlite_backend():
    """测试 SQLite 后端"""
    print("\n" + "=" * 60)
    print("🧪 测试 SQLite 缓存后端")
    print("=" * 60)
    
    from app.services.nodes.rag_node.rag.cache import create_caption_cache
    
    # 创建缓存实例
    cache = create_caption_cache("sqlite")
    print(f"✅ 缓存实例创建成功")
    
    # 测试数据
    test_hash = hashlib.sha256(b"test_image_content").hexdigest()
    test_caption = "这是一张测试图片的描述"
    
    # 1. 测试 set
    print("\n📝 测试写入...")
    cache.set(
        content_hash=test_hash,
        caption=test_caption,
        model="gpt-5.1-mini",
        file_path="/test/image.png"
    )
    print("  ✅ 写入成功")
    
    # 2. 测试 get
    print("\n📖 测试读取...")
    result = cache.get(test_hash)
    assert result == test_caption, f"读取失败: {result}"
    print(f"  ✅ 读取成功: {result[:30]}...")
    
    # 3. 测试 exists
    print("\n🔍 测试存在检查...")
    assert cache.exists(test_hash), "存在检查失败"
    assert not cache.exists("nonexistent_hash"), "不存在检查失败"
    print("  ✅ 存在检查成功")
    
    # 4. 测试 get_entry
    print("\n📋 测试获取完整条目...")
    entry = cache.get_entry(test_hash)
    print(f"  content_hash: {entry.content_hash[:20]}...")
    print(f"  caption: {entry.caption[:30]}...")
    print(f"  model: {entry.model}")
    print(f"  file_path: {entry.file_path}")
    print(f"  created_at: {entry.created_at}")
    print("  ✅ 完整条目获取成功")
    
    # 5. 测试 get_stats
    print("\n📊 测试统计信息...")
    stats = cache.get_stats()
    print(f"  后端: {stats['backend']}")
    print(f"  缓存数量: {stats['count']}")
    print(f"  数据库大小: {stats['db_size_mb']} MB")
    print(f"  数据库路径: {stats['db_path']}")
    print("  ✅ 统计信息获取成功")
    
    # 6. 测试批量写入
    print("\n📝 测试批量写入...")
    from app.services.nodes.rag_node.rag.cache.base import CaptionEntry
    
    batch_entries = [
        CaptionEntry(
            content_hash=hashlib.sha256(f"image_{i}".encode()).hexdigest(),
            caption=f"这是第 {i} 张图片的描述",
            model="gpt-5.1-mini",
        )
        for i in range(5)
    ]
    count = cache.set_batch(batch_entries)
    print(f"  ✅ 批量写入成功: {count} 条")
    
    # 7. 再次查看统计
    stats = cache.get_stats()
    print(f"\n📊 最新统计: {stats['count']} 条缓存")
    
    # 8. 测试删除
    print("\n🗑️  测试删除...")
    deleted = cache.delete(test_hash)
    assert deleted, "删除失败"
    assert not cache.exists(test_hash), "删除后仍存在"
    print("  ✅ 删除成功")
    
    # 9. 清空测试数据（可选）
    # print("\n🧹 清空所有缓存...")
    # cleared = cache.clear()
    # print(f"  ✅ 清空成功: {cleared} 条")
    
    print("\n" + "=" * 60)
    print("✅ 所有测试通过！")
    print("=" * 60)


def test_image_captioner_integration():
    """测试 image_captioner 集成"""
    print("\n" + "=" * 60)
    print("🧪 测试 image_captioner 集成（不调用 VLM API）")
    print("=" * 60)
    
    from app.services.nodes.rag_node.rag.cache import get_caption_cache
    
    cache = get_caption_cache()
    
    # 模拟图片 hash
    fake_img_bytes = b"fake_image_content_for_testing"
    import hashlib
    m = hashlib.sha256()
    m.update(fake_img_bytes)
    m.update("gpt-5.1-mini".encode())
    content_hash = m.hexdigest()
    
    # 预先写入缓存
    cache.set(
        content_hash=content_hash,
        caption="这是预设的测试图片描述，来自缓存",
        model="gpt-5.1-mini",
        file_path="test.png"
    )
    
    # 现在调用 image_captioner（应该命中缓存，不调用 API）
    from app.services.nodes.rag_node.rag.indexing.image_captioner import (
        generate_image_caption_with_vlm
    )
    
    caption = generate_image_caption_with_vlm(
        img_bytes=fake_img_bytes,
        file_path="test.png",
        model="gpt-5.1-mini"
    )
    
    print(f"✅ 返回的 caption: {caption}")
    assert "预设的测试图片描述" in caption, "缓存未命中！"
    print("✅ 缓存命中成功！")


def print_current_stats():
    """打印当前缓存统计"""
    print("\n" + "=" * 60)
    print("📊 当前缓存状态")
    print("=" * 60)
    
    from app.services.nodes.rag_node.rag.cache import get_caption_cache
    
    cache = get_caption_cache()
    stats = cache.get_stats()
    
    print(f"\n后端类型: {stats['backend']}")
    print(f"缓存数量: {stats['count']}")
    
    if 'db_size_mb' in stats:
        print(f"数据库大小: {stats['db_size_mb']} MB")
    if 'db_path' in stats:
        print(f"数据库路径: {stats['db_path']}")
    if 'by_model' in stats and stats['by_model']:
        print(f"按模型统计: {stats['by_model']}")
    
    print()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="测试缓存后端")
    parser.add_argument("--stats", action="store_true", help="只显示统计信息")
    parser.add_argument("--integration", action="store_true", help="测试 image_captioner 集成")
    args = parser.parse_args()
    
    if args.stats:
        print_current_stats()
    elif args.integration:
        test_image_captioner_integration()
    else:
        test_sqlite_backend()
        print_current_stats()

