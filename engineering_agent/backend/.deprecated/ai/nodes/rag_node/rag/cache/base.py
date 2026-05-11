"""缓存后端抽象基类

定义统一的缓存接口，所有后端实现必须继承此类。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from datetime import datetime


@dataclass
class CaptionEntry:
    """Caption 缓存条目"""
    content_hash: str
    caption: str
    model: str = "gpt-5.1-mini"
    file_path: Optional[str] = None
    created_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content_hash": self.content_hash,
            "caption": self.caption,
            "model": self.model,
            "file_path": self.file_path,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class CaptionCacheBackend(ABC):
    """Caption 缓存后端抽象基类
    
    所有缓存后端必须实现以下方法：
    - get: 获取缓存
    - set: 设置缓存
    - delete: 删除缓存
    - exists: 检查缓存是否存在
    - clear: 清空所有缓存
    - get_stats: 获取统计信息
    """
    
    @abstractmethod
    def get(self, content_hash: str) -> Optional[str]:
        """获取缓存的 caption
        
        Args:
            content_hash: 内容哈希（sha256(图片内容 + 模型名)）
        
        Returns:
            caption 文本，如果不存在返回 None
        """
        pass
    
    @abstractmethod
    def set(
        self,
        content_hash: str,
        caption: str,
        model: str = "gpt-5.1-mini",
        file_path: Optional[str] = None,
    ) -> None:
        """设置缓存
        
        Args:
            content_hash: 内容哈希
            caption: 图片描述文本
            model: 使用的模型名称
            file_path: 原始文件路径（可选，便于调试）
        """
        pass
    
    @abstractmethod
    def delete(self, content_hash: str) -> bool:
        """删除缓存
        
        Args:
            content_hash: 内容哈希
        
        Returns:
            是否删除成功
        """
        pass
    
    @abstractmethod
    def exists(self, content_hash: str) -> bool:
        """检查缓存是否存在
        
        Args:
            content_hash: 内容哈希
        
        Returns:
            是否存在
        """
        pass
    
    @abstractmethod
    def clear(self) -> int:
        """清空所有缓存
        
        Returns:
            删除的条目数量
        """
        pass
    
    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息
        
        Returns:
            统计信息字典，包含 count, size_mb 等
        """
        pass
    
    def get_entry(self, content_hash: str) -> Optional[CaptionEntry]:
        """获取完整的缓存条目（可选实现）
        
        Args:
            content_hash: 内容哈希
        
        Returns:
            CaptionEntry 对象，如果不存在返回 None
        """
        caption = self.get(content_hash)
        if caption:
            return CaptionEntry(content_hash=content_hash, caption=caption)
        return None
    
    def set_batch(self, entries: List[CaptionEntry]) -> int:
        """批量设置缓存（默认实现，子类可覆盖以优化）
        
        Args:
            entries: CaptionEntry 列表
        
        Returns:
            成功设置的数量
        """
        count = 0
        for entry in entries:
            try:
                self.set(
                    content_hash=entry.content_hash,
                    caption=entry.caption,
                    model=entry.model,
                    file_path=entry.file_path,
                )
                count += 1
            except Exception:
                pass
        return count


__all__ = ["CaptionCacheBackend", "CaptionEntry"]

