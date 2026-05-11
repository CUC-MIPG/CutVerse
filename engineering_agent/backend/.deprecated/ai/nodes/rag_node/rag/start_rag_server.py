"""
启动 UseIt AI Run Logs 的索引服务

监听任务数据目录，索引其中的 JSON 操作记录和图片。
每个任务包含多个 step，每个 step 有：
- 操作元数据 (metadata.json)
- 运行时记录 (runtime_memory.json)
- 截图文件 (image_*.png)

配置说明：
- 使用统一缓存配置（cache_config.py）
- 支持混合模式（JSON + 多模态图片）
- 缓存已启用（加快重启速度）
"""

from __future__ import annotations

import sys
from pathlib import Path

# pyright: reportImplicitRelativeImport=false

# 将 backend 目录添加到 Python 路径中
backend_dir = Path(__file__).parent.parent.parent.parent.parent.resolve()
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

import os
from dotenv import load_dotenv

# 加载 .env 文件（如果存在）
load_dotenv()

from app.services.nodes.rag_node.rag.indexing import run_indexing_server
from app.services.nodes.rag_node.rag.config import MultimodalConfig
from app.services.nodes.rag_node.rag.cache_config import get_cache_config


# 服务配置（从环境变量读取）
PATHWAY_HOST = os.environ.get("PATHWAY_HOST", "127.0.0.1")
PATHWAY_PORT = int(os.environ.get("PATHWAY_PORT", "8755"))


def main() -> None:
    """启动 UseIt Logs 索引服务
    
    当前配置：
    - 文件类型：索引 JSON 文件和图片
    - 解析器：FastTextParser（快速模式）
    - 缓存：已启用（加快重启速度）
    
    如需添加其他文件类型：
    - Markdown: enabled_types=["json", "markdown"]
    - PDF: enabled_types=["json", "markdown", "pdf"]
    """
    
    # ========== 1. 获取统一缓存配置 ==========
    print("\n" + "=" * 60)
    print("🚀 启动 RAG 索引服务")
    print("=" * 60)
    
    cache_config = get_cache_config()
    
    # 确保所有目录存在
    cache_config.ensure_dirs()
    
    # 打印配置信息
    cache_config.print_config()
    
    # 打印缓存统计
    cache_config.print_cache_stats()
    
    # ========== 2. 获取数据目录配置 ==========
    data_dir = str(cache_config.tasks_dir)
    data_path = Path(data_dir)
    
    print(f"\n📁 数据目录: {data_dir}")
    
    # 检查数据目录
    if not data_path.exists():
        print(f"   ⚠️  目录不存在，正在创建...")
        data_path.mkdir(parents=True, exist_ok=True)
        print(f"   ✅ 目录已创建")
    else:
        # 统计文件
        json_files = list(data_path.glob("**/*.json")) + list(data_path.glob("**/*.JSON"))
        png_files = list(data_path.glob("**/*.png")) + list(data_path.glob("**/*.PNG"))
        task_dirs = [d for d in data_path.iterdir() if d.is_dir()]
        print(f"   ℹ️  任务数: {len(task_dirs)}")
        print(f"   ℹ️  文件数: {len(json_files)} 个 JSON, {len(png_files)} 个 PNG")
        
        if len(json_files) == 0:
            print(f"   ⚠️  警告：目录中没有 JSON 文件")
    
    # ========== 3. 服务配置 ==========
    print(f"\n🌐 服务地址: http://{PATHWAY_HOST}:{PATHWAY_PORT}")
    print()
    
    # ========== 4. 启用类型配置 ==========
    # 使用混合模式：同时索引 JSON 和 PNG 图片
    print("🔄 使用混合模式（JSON + 多模态图片）")
    print("   - JSON 文件（metadata.json, runtime_memory.json）: 使用通用方法读取")
    print("   - PNG 图片: 使用多模态模型生成描述后索引")
    enabled_types_config = ["json", "image"]
    
    print(f"📋 启用配置: {enabled_types_config}")
    print()
    
    # ========== 5. Chroma 配置（可选） ==========
    USE_CHROMA = False
    CHROMA_COLLECTION_NAME = "useit_logs_vectors"
    CHROMA_HOST = "localhost"
    CHROMA_PORT = 8000
    CHROMA_PERSIST_DIRECTORY = None
    
    if USE_CHROMA:
        print("🔷 已启用 Chroma 向量存储")
        if CHROMA_PERSIST_DIRECTORY:
            print(f"   - 持久化目录: {CHROMA_PERSIST_DIRECTORY}")
        else:
            print(f"   - 服务器地址: {CHROMA_HOST}:{CHROMA_PORT}")
        print(f"   - 集合名称: {CHROMA_COLLECTION_NAME}")
    else:
        print("💾 使用内存向量存储（Pathway 默认）")
    print()
    
    # ========== 6. 多模态配置 ==========
    multimodal_config = MultimodalConfig.create_multimodal_mode(
        llm_model="gpt-5.1-mini",
        enable_cache=True,
        max_retries=6,
    )
    print("🖼️  多模态配置: 已启用")
    print(f"   - 模型: {multimodal_config.multimodal_llm_model}")
    print(f"   - 缓存状态: {'✅ 已启用' if multimodal_config.enable_cache else '❌ 未启用'}")
    print()
    
    # ========== 7. 启动服务 ==========
    print("=" * 60)
    print("🚀 正在启动服务...")
    print("=" * 60 + "\n")
    
    run_indexing_server(
        data_dir=data_dir,
        host=PATHWAY_HOST,
        port=PATHWAY_PORT,
        with_cache=True,
        cache_dir=str(cache_config.pathway_cache_dir),
        threaded=False,
        multimodal_config=multimodal_config,
        enabled_types=enabled_types_config,
        use_fast_parser=True,
        # Chroma 配置
        use_chroma=USE_CHROMA,
        chroma_collection_name=CHROMA_COLLECTION_NAME,
        chroma_host=CHROMA_HOST,
        chroma_port=CHROMA_PORT,
        chroma_persist_directory=CHROMA_PERSIST_DIRECTORY,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n✋ 服务已停止")
    except Exception as e:
        print(f"\n\n❌ 服务启动失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
