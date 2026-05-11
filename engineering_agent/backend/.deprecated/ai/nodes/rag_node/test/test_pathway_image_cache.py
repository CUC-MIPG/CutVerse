"""
测试 Pathway 原生图片缓存机制

此脚本用于验证 Pathway 自带的 PATHWAY_PERSISTENT_STORAGE 缓存
是否能避免重复执行 VLM 读图。

测试流程：
1. 第一次启动：VLM 会对图片执行一次推理，缓存写入 test_cache
2. 停止服务
3. 再次启动：预期直接使用缓存，不会再次调用 VLM
"""

from __future__ import annotations

import sys
import os
from pathlib import Path

# 将 backend 目录添加到 Python 路径中
backend_dir = Path(__file__).parent.parent.parent.parent.parent.resolve()
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import pathway as pw
from pathway.xpacks.llm.parsers import ImageParser
from pathway.xpacks.llm import llms
from pathway.xpacks.llm.vector_store import VectorStoreServer
from pathway.udfs import DefaultCache, ExponentialBackoffRetryStrategy

# 使用包装器修复 BytesIO 问题
from app.services.nodes.rag_node.rag.pathway_rag.parsers import ImageParserWrapper

# ========== 配置 ==========
# 测试数据目录（监听目录）
TEST_DATA_DIR = str(Path(__file__).parent / "useit")

# Pathway 持久化存储目录（缓存目录）
TEST_CACHE_DIR = str(Path(__file__).parent / "test_cache")

# 服务配置
TEST_HOST = "127.0.0.1"
TEST_PORT = 8755  # 使用不同端口避免冲突

# ========== 设置环境变量 ==========
def setup_environment():
    """设置必要的环境变量"""
    import logging
    
    # 启用 INFO 级别日志，查看缓存相关信息
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 设置 Pathway 持久化存储（用于 UDF 缓存）
    os.environ["PATHWAY_PERSISTENT_STORAGE"] = TEST_CACHE_DIR
    
    # 确保缓存目录存在
    cache_path = Path(TEST_CACHE_DIR)
    cache_path.mkdir(parents=True, exist_ok=True)
    print(f"💾 Pathway UDF 缓存目录: {TEST_CACHE_DIR}")
    
    # 确保数据目录存在
    data_path = Path(TEST_DATA_DIR)
    if not data_path.exists():
        print(f"⚠️  数据目录不存在: {TEST_DATA_DIR}")
        print("   请创建测试数据目录，包含一个 step 子目录")
        print("   step 目录中应包含：")
        print("     - 一张 PNG 截图")
        print("     - 两个 JSON 文件（metadata.json, runtime_memory.json）")
        sys.exit(1)
    
    # 统计文件
    json_files = list(data_path.glob("**/*.json")) + list(data_path.glob("**/*.JSON"))
    png_files = list(data_path.glob("**/*.png")) + list(data_path.glob("**/*.PNG"))
    print(f"📁 数据目录: {TEST_DATA_DIR}")
    print(f"   ℹ️  现有文件: {len(json_files)} 个 JSON, {len(png_files)} 个 PNG")
    
    if len(png_files) == 0:
        print(f"   ⚠️  警告：目录中没有 PNG 图片文件")
    
    return len(png_files) > 0


def create_pipeline():
    """创建使用 Pathway 原生 ImageParser 的 pipeline"""
    print("\n" + "=" * 60)
    print("🔧 创建 Pipeline（使用 Pathway 原生 ImageParser）")
    print("=" * 60)
    
    # 获取 OpenAI API Key
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("⚠️  警告: 未设置 OPENAI_API_KEY 环境变量")
        print("   将尝试从配置文件读取...")
        # 可以添加从配置文件读取的逻辑
    
    # 创建多模态 LLM（使用 DefaultCache 启用缓存）
    print("\n📝 配置多模态 LLM...")
    multimodal_llm = llms.OpenAIChat(
        model="gpt-5.1-mini",  # 使用支持视觉的模型
        api_key=api_key,
        retry_strategy=ExponentialBackoffRetryStrategy(max_retries=6),
        cache_strategy=DefaultCache(),  # ⭐ 关键：启用 Pathway 原生缓存
        temperature=0.3,
    )
    print(f"   ✅ 模型: gpt-5.1-mini")
    print(f"   ✅ 缓存策略: DefaultCache (需要 PATHWAY_PERSISTENT_STORAGE)")
    print(f"   ✅ PATHWAY_PERSISTENT_STORAGE: {os.environ.get('PATHWAY_PERSISTENT_STORAGE', '未设置')}")
    
    # 创建 ImageParser（使用包装器修复 BytesIO 问题）
    print("\n🖼️  创建 ImageParser...")
    # ⚠️ 注意：ImageParser 的缓存应该在 LLM 层面（multimodal_llm 已配置 DefaultCache）
    # ImageParser 本身的 cache_strategy 可能会缓存 BytesIO 对象，导致问题
    # 所以这里不设置 cache_strategy，让 LLM 层面的缓存生效即可
    # 🔑 使用 ImageParserWrapper 修复 BytesIO 转换问题
    image_parser = ImageParserWrapper(
        llm=multimodal_llm,  # multimodal_llm 已经配置了 DefaultCache()，会在 LLM 调用层面缓存
        parse_prompt="请描述这张图片的内容，如果图片中包含数字信息，请优先给出该重要信息。",
        cache_strategy=None,  # 不在 ImageParser 层面缓存，避免缓存 BytesIO 对象导致的问题
        retry_strategy=ExponentialBackoffRetryStrategy(max_retries=6),
    )
    print(f"   ✅ ImageParser 已创建（使用包装器修复 BytesIO 问题，LLM 层面已启用缓存）")
    
    # 创建数据源（监听文件系统，只读取图片文件）
    print("\n📂 创建文件系统数据源...")
    
    # 读取所有二进制文件（包括图片）
    all_files = pw.io.fs.read(
        TEST_DATA_DIR,
        format="binary",
        mode="streaming",
        with_metadata=True,
        pattern="**/*.png",  # 只读取 PNG 文件
    )
    print("   ✅ 已创建图片数据源（PNG 文件）")
    
    # 创建 embedding（使用 Pathway 原生 embedder）
    print("\n🔢 创建 Embedding...")
    from pathway.xpacks.llm.embedders import OpenAIEmbedder
    
    # OpenAIEmbedder 本身就是一个 pw.UDF，可以直接使用
    embedder = OpenAIEmbedder(
        model="text-embedding-3-small",
        api_key=api_key,
        cache_strategy=DefaultCache(),  # 启用缓存
    )
    
    print("   ✅ OpenAIEmbedder 已创建")
    
    # 创建 splitter（使用 Pathway 原生 splitter）
    print("\n✂️  创建 Text Splitter...")
    from pathway.xpacks.llm.splitters import TokenCountSplitter
    splitter = TokenCountSplitter(
        max_tokens=512,
        encoding_name="cl100k_base",
    )
    print("   ✅ TokenCountSplitter 已创建")
    
    # 创建 VectorStoreServer（使用标准构造函数，避免 from_llamaindex_components 的数据流问题）
    print("\n🚀 创建 VectorStoreServer...")
    print("   ⭐ 使用 ImageParser 作为 parser，Pathway 会自动处理图片解析")
    
    pipeline = VectorStoreServer(
        all_files,  # 直接传入二进制数据源
        embedder=embedder,  # Pathway 原生 embedder（已经是 UDF）
        parser=image_parser,  # ⭐ 关键：使用 ImageParser 解析图片
        splitter=splitter,  # Pathway 原生 splitter
    )
    
    print("   ✅ VectorStoreServer 已创建")
    print("\n" + "=" * 60)
    
    return pipeline


def main():
    """主函数"""
    print("=" * 60)
    print("🧪 Pathway 原生图片缓存测试")
    print("=" * 60)
    print()
    
    # 设置环境
    has_images = setup_environment()
    if not has_images:
        print("\n❌ 测试数据目录中没有图片文件，无法进行测试")
        return
    
    print(f"\n🌐 服务地址: http://{TEST_HOST}:{TEST_PORT}")
    print(f"💾 缓存目录: {TEST_CACHE_DIR}")
    
    # 检查缓存目录
    cache_path = Path(TEST_CACHE_DIR)
    if cache_path.exists():
        cache_files = list(cache_path.glob("**/*"))
        cache_size = sum(f.stat().st_size for f in cache_files if f.is_file())
        print(f"   ℹ️  现有缓存: {len(cache_files)} 个文件, {cache_size / 1024:.1f} KB")
        if cache_size > 0:
            print(f"   ⚠️  检测到已有缓存，这将测试缓存命中场景")
    else:
        print(f"   ℹ️  缓存目录将在首次索引时创建")
    
    print()
    
    # 创建 pipeline
    pipeline = create_pipeline()
    
    # 启动服务
    print("\n" + "=" * 60)
    print("🚀 启动 Pathway 服务...")
    print("=" * 60)
    print("\n💡 提示：")
    print("   1. 首次启动时，VLM 会对图片执行推理（查看日志确认）")
    print("   2. 停止服务（Ctrl+C）")
    print("   3. 再次启动服务，应该直接使用缓存，不会再次调用 VLM")
    print("   4. 查看日志中的缓存命中信息")
    print("\n" + "-" * 60)
    print()
    
    try:
        pipeline.run_server(
            host=TEST_HOST,
            port=TEST_PORT,
            with_cache=True,  # 启用缓存
            cache_backend=pw.persistence.Backend.filesystem(TEST_CACHE_DIR),
            threaded=False,  # 前台运行
        )
    except KeyboardInterrupt:
        print("\n\n✋ 服务已停止")
    except Exception as e:
        print(f"\n\n❌ 服务启动失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

