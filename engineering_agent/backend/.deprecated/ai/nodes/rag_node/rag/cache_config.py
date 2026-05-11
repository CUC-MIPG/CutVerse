"""统一缓存和数据配置模块

负责：
1. 统一管理所有缓存目录配置
2. 统一管理数据目录配置
3. 提供缓存清理功能

目录结构规划：
```
backend/
├── .rag_cache/                    # 所有 RAG 缓存（统一目录）
│   ├── caption/                   # VLM 图片描述缓存
│   │   └── {sha256_hash}.txt
│   ├── embedding/                 # Embedding 向量缓存
│   │   └── embeddings.db
│   └── pathway/                   # Pathway 引擎缓存
│       └── {state_files}
│
└── app/
    └── data/                      # 任务数据目录（非缓存）
        └── tasks/
            └── {task_id}/
                └── step{N}/
                    ├── metadata.json
                    ├── runtime_memory.json
                    └── image_*.png
```

环境变量：
- RAG_CACHE_ROOT: 缓存根目录（默认 ./.rag_cache）
- RAG_DATA_ROOT: 数据根目录（默认 ./app/data）
- RAG_TASKS_DIR: 任务数据目录（默认 {RAG_DATA_ROOT}/tasks）

- RAG_CAPTION_CACHE_DIR: Caption 缓存目录（默认 {RAG_CACHE_ROOT}/caption）
- RAG_EMBEDDING_CACHE_DIR: Embedding 缓存目录（默认 {RAG_CACHE_ROOT}/embedding）
- RAG_PATHWAY_CACHE_DIR: Pathway 缓存目录（默认 {RAG_CACHE_ROOT}/pathway）

开关：
- RAG_ENABLE_CAPTION_CACHE: 是否启用 Caption 缓存（默认 true）
- RAG_ENABLE_EMBEDDING_CACHE: 是否启用 Embedding 缓存（默认 true）
- RAG_ENABLE_PATHWAY_CACHE: 是否启用 Pathway 缓存（默认 true）
"""

from __future__ import annotations

import os
import shutil
import logging
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


def _get_bool_env(key: str, default: bool = True) -> bool:
    """从环境变量获取布尔值"""
    value = os.environ.get(key, str(default)).lower()
    return value in ("true", "1", "yes", "on")


@dataclass
class RAGCacheConfig:
    """RAG 缓存和数据目录配置
    
    使用方法：
    ```python
    from app.services.nodes.rag_node.rag.cache_config import get_cache_config
    
    config = get_cache_config()
    print(config.caption_cache_dir)  # Caption 缓存目录
    print(config.tasks_dir)          # 任务数据目录
    ```
    """
    
    # ========== 缓存目录 ==========
    cache_root: Path = field(default_factory=lambda: Path("./.rag_cache"))
    caption_cache_dir: Path = field(default_factory=lambda: Path("./.rag_cache/caption"))
    embedding_cache_dir: Path = field(default_factory=lambda: Path("./.rag_cache/embedding"))
    pathway_cache_dir: Path = field(default_factory=lambda: Path("./.rag_cache/pathway"))
    
    # ========== 数据目录 ==========
    data_root: Path = field(default_factory=lambda: Path("./app/data"))
    tasks_dir: Path = field(default_factory=lambda: Path("./app/data/tasks"))
    
    # ========== 缓存开关 ==========
    enable_caption_cache: bool = True
    enable_embedding_cache: bool = True
    enable_pathway_cache: bool = True
    
    # ========== 兼容性：旧目录路径（用于迁移） ==========
    legacy_caption_cache_dir: Path = field(default_factory=lambda: Path("./.caption_cache"))
    legacy_embedding_cache_dir: Path = field(default_factory=lambda: Path("./.embedding_cache"))
    legacy_pathway_cache_dir: Path = field(default_factory=lambda: Path("./.pathway_cache"))
    legacy_tasks_dir: Path = field(default_factory=lambda: Path("./app/.cache"))
    
    @classmethod
    def from_env(cls) -> "RAGCacheConfig":
        """从环境变量创建配置"""
        # 缓存根目录
        cache_root = Path(os.environ.get("RAG_CACHE_ROOT", "./.rag_cache"))
        
        # 数据根目录
        data_root = Path(os.environ.get("RAG_DATA_ROOT", "./app/data"))
        
        # 各缓存子目录（优先使用专用环境变量，否则使用 cache_root 下的子目录）
        caption_cache_dir = Path(os.environ.get(
            "RAG_CAPTION_CACHE_DIR",
            os.environ.get("CAPTION_CACHE_DIR", str(cache_root / "caption"))
        ))
        embedding_cache_dir = Path(os.environ.get(
            "RAG_EMBEDDING_CACHE_DIR",
            os.environ.get("EMBEDDING_CACHE_DIR", str(cache_root / "embedding"))
        ))
        pathway_cache_dir = Path(os.environ.get(
            "RAG_PATHWAY_CACHE_DIR",
            os.environ.get("PATHWAY_CACHE_DIR", str(cache_root / "pathway"))
        ))
        
        # 任务数据目录
        tasks_dir = Path(os.environ.get(
            "RAG_TASKS_DIR",
            os.environ.get("RAG_DATA_DIR", str(data_root / "tasks"))
        ))
        
        # 缓存开关
        enable_caption_cache = _get_bool_env("RAG_ENABLE_CAPTION_CACHE", True)
        enable_embedding_cache = _get_bool_env("RAG_ENABLE_EMBEDDING_CACHE", 
                                               _get_bool_env("ENABLE_EMBEDDING_CACHE", True))
        enable_pathway_cache = _get_bool_env("RAG_ENABLE_PATHWAY_CACHE", True)
        
        return cls(
            cache_root=cache_root,
            caption_cache_dir=caption_cache_dir,
            embedding_cache_dir=embedding_cache_dir,
            pathway_cache_dir=pathway_cache_dir,
            data_root=data_root,
            tasks_dir=tasks_dir,
            enable_caption_cache=enable_caption_cache,
            enable_embedding_cache=enable_embedding_cache,
            enable_pathway_cache=enable_pathway_cache,
        )
    
    def ensure_dirs(self) -> None:
        """确保所有目录存在"""
        dirs_to_create = [
            self.cache_root,
            self.caption_cache_dir,
            self.embedding_cache_dir,
            self.pathway_cache_dir,
            self.data_root,
            self.tasks_dir,
        ]
        
        for dir_path in dirs_to_create:
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                logger.warning(f"无法创建目录 {dir_path}: {e}")
    
    def get_task_dir(self, task_id: str) -> Path:
        """获取指定任务的数据目录
        
        Args:
            task_id: 任务 ID
            
        Returns:
            任务数据目录路径（如 ./app/data/tasks/{task_id}）
        """
        return self.tasks_dir / task_id
    
    def get_task_step_dir(self, task_id: str, step: int) -> Path:
        """获取指定任务步骤的数据目录
        
        Args:
            task_id: 任务 ID
            step: 步骤编号
            
        Returns:
            步骤数据目录路径（如 ./app/data/tasks/{task_id}/step{N}）
        """
        return self.tasks_dir / task_id / f"step{step:02d}"
    
    def get_env_vars_template(self) -> str:
        """获取环境变量模板（用于生成 .env 文件）
        
        Returns:
            环境变量模板字符串
        """
        return f"""# RAG 缓存配置
RAG_CACHE_ROOT={self.cache_root}
RAG_CAPTION_CACHE_DIR={self.caption_cache_dir}
RAG_EMBEDDING_CACHE_DIR={self.embedding_cache_dir}
RAG_PATHWAY_CACHE_DIR={self.pathway_cache_dir}

# RAG 数据配置
RAG_DATA_ROOT={self.data_root}
RAG_TASKS_DIR={self.tasks_dir}

# 缓存开关
RAG_ENABLE_CAPTION_CACHE={str(self.enable_caption_cache).lower()}
RAG_ENABLE_EMBEDDING_CACHE={str(self.enable_embedding_cache).lower()}
RAG_ENABLE_PATHWAY_CACHE={str(self.enable_pathway_cache).lower()}
"""
    
    def print_config(self) -> None:
        """打印配置信息"""
        print("\n" + "=" * 60)
        print("📁 RAG 缓存和数据配置")
        print("=" * 60)
        
        print("\n🗂️  缓存目录:")
        print(f"  根目录:     {self.cache_root}")
        print(f"  Caption:    {self.caption_cache_dir} {'✅' if self.enable_caption_cache else '❌'}")
        print(f"  Embedding:  {self.embedding_cache_dir} {'✅' if self.enable_embedding_cache else '❌'}")
        print(f"  Pathway:    {self.pathway_cache_dir} {'✅' if self.enable_pathway_cache else '❌'}")
        
        print("\n📊 数据目录:")
        print(f"  根目录:     {self.data_root}")
        print(f"  任务数据:   {self.tasks_dir}")
        
        print("\n" + "=" * 60)
    
    def get_cache_stats(self) -> dict:
        """获取缓存统计信息"""
        stats = {}
        
        # Caption 缓存统计
        if self.caption_cache_dir.exists():
            files = list(self.caption_cache_dir.glob("*.txt"))
            total_size = sum(f.stat().st_size for f in files)
            stats["caption"] = {
                "files": len(files),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "path": str(self.caption_cache_dir),
            }
        
        # Embedding 缓存统计
        embedding_db = self.embedding_cache_dir / "openai_embeddings.db"
        if embedding_db.exists():
            stats["embedding"] = {
                "files": 1,
                "size_mb": round(embedding_db.stat().st_size / (1024 * 1024), 2),
                "path": str(self.embedding_cache_dir),
            }
        
        # Pathway 缓存统计
        if self.pathway_cache_dir.exists():
            files = list(self.pathway_cache_dir.glob("**/*"))
            files = [f for f in files if f.is_file()]
            total_size = sum(f.stat().st_size for f in files)
            stats["pathway"] = {
                "files": len(files),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "path": str(self.pathway_cache_dir),
            }
        
        # 任务数据统计
        if self.tasks_dir.exists():
            task_dirs = [d for d in self.tasks_dir.iterdir() if d.is_dir()]
            files = list(self.tasks_dir.glob("**/*"))
            files = [f for f in files if f.is_file()]
            total_size = sum(f.stat().st_size for f in files)
            stats["tasks"] = {
                "task_count": len(task_dirs),
                "files": len(files),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "path": str(self.tasks_dir),
            }
        
        return stats
    
    def print_cache_stats(self) -> None:
        """打印缓存统计信息"""
        stats = self.get_cache_stats()
        
        print("\n" + "=" * 60)
        print("📊 缓存统计信息")
        print("=" * 60)
        
        if "caption" in stats:
            s = stats["caption"]
            print(f"\n🖼️  Caption 缓存:")
            print(f"    文件数: {s['files']}")
            print(f"    大小: {s['size_mb']} MB")
        
        if "embedding" in stats:
            s = stats["embedding"]
            print(f"\n🔢 Embedding 缓存:")
            print(f"    大小: {s['size_mb']} MB")
        
        if "pathway" in stats:
            s = stats["pathway"]
            print(f"\n⚡ Pathway 缓存:")
            print(f"    文件数: {s['files']}")
            print(f"    大小: {s['size_mb']} MB")
        
        if "tasks" in stats:
            s = stats["tasks"]
            print(f"\n📁 任务数据:")
            print(f"    任务数: {s['task_count']}")
            print(f"    文件数: {s['files']}")
            print(f"    大小: {s['size_mb']} MB")
        
        print("\n" + "=" * 60)


# ========== 缓存清理函数 ==========

def clear_caption_cache(config: Optional[RAGCacheConfig] = None) -> None:
    """清空 Caption 缓存"""
    if config is None:
        config = get_cache_config()
    
    if config.caption_cache_dir.exists():
        try:
            shutil.rmtree(config.caption_cache_dir)
            config.caption_cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"已清空 Caption 缓存: {config.caption_cache_dir}")
        except Exception as e:
            logger.error(f"清空 Caption 缓存失败: {e}")
            raise
    else:
        logger.info(f"Caption 缓存目录不存在: {config.caption_cache_dir}")


def clear_embedding_cache(config: Optional[RAGCacheConfig] = None) -> None:
    """清空 Embedding 缓存"""
    if config is None:
        config = get_cache_config()
    
    embedding_db = config.embedding_cache_dir / "openai_embeddings.db"
    if embedding_db.exists():
        try:
            embedding_db.unlink()
            logger.info(f"已清空 Embedding 缓存: {embedding_db}")
        except Exception as e:
            logger.error(f"清空 Embedding 缓存失败: {e}")
            raise
    else:
        logger.info(f"Embedding 缓存文件不存在: {embedding_db}")


def clear_pathway_cache(config: Optional[RAGCacheConfig] = None) -> None:
    """清空 Pathway 缓存"""
    if config is None:
        config = get_cache_config()
    
    if config.pathway_cache_dir.exists():
        try:
            shutil.rmtree(config.pathway_cache_dir)
            config.pathway_cache_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"已清空 Pathway 缓存: {config.pathway_cache_dir}")
        except Exception as e:
            logger.error(f"清空 Pathway 缓存失败: {e}")
            raise
    else:
        logger.info(f"Pathway 缓存目录不存在: {config.pathway_cache_dir}")


def clear_all_cache(config: Optional[RAGCacheConfig] = None) -> None:
    """清空所有缓存"""
    if config is None:
        config = get_cache_config()
    
    logger.info("开始清空所有缓存...")
    clear_caption_cache(config)
    clear_embedding_cache(config)
    clear_pathway_cache(config)
    logger.info("所有缓存已清空")


def migrate_legacy_cache(config: Optional[RAGCacheConfig] = None) -> None:
    """迁移旧版缓存到新目录结构
    
    将以下旧目录迁移到新结构：
    - .caption_cache/ → .rag_cache/caption/
    - .embedding_cache/ → .rag_cache/embedding/
    - .pathway_cache/ → .rag_cache/pathway/
    - app/.cache/ → app/data/tasks/
    """
    if config is None:
        config = get_cache_config()
    
    migrations = [
        (config.legacy_caption_cache_dir, config.caption_cache_dir, "Caption"),
        (config.legacy_embedding_cache_dir, config.embedding_cache_dir, "Embedding"),
        (config.legacy_pathway_cache_dir, config.pathway_cache_dir, "Pathway"),
        (config.legacy_tasks_dir, config.tasks_dir, "Tasks"),
    ]
    
    for old_dir, new_dir, name in migrations:
        if old_dir.exists() and old_dir != new_dir:
            if new_dir.exists():
                logger.warning(f"{name}: 新目录已存在，跳过迁移 ({old_dir} → {new_dir})")
                continue
            
            try:
                new_dir.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old_dir), str(new_dir))
                logger.info(f"{name}: 已迁移 {old_dir} → {new_dir}")
            except Exception as e:
                logger.error(f"{name}: 迁移失败 - {e}")


# ========== 单例配置 ==========

_cache_config: Optional[RAGCacheConfig] = None


def get_cache_config() -> RAGCacheConfig:
    """获取缓存配置单例"""
    global _cache_config
    if _cache_config is None:
        _cache_config = RAGCacheConfig.from_env()
    return _cache_config


def reset_cache_config() -> None:
    """重置缓存配置（用于测试）"""
    global _cache_config
    _cache_config = None


# ========== 导出 ==========

__all__ = [
    "RAGCacheConfig",
    "get_cache_config",
    "reset_cache_config",
    "clear_caption_cache",
    "clear_embedding_cache",
    "clear_pathway_cache",
    "clear_all_cache",
    "migrate_legacy_cache",
]

