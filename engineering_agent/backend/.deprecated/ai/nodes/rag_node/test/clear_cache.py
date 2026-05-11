#!/usr/bin/env python3
"""
删除 Pathway 和 Embedding 缓存的脚本

用法:
    python3 clear_cache.py                    # 删除默认缓存目录
    python3 clear_cache.py --cache-dir /path/to/cache  # 删除指定缓存目录
    python3 clear_cache.py --all              # 删除所有可能的缓存目录
    python3 clear_cache.py --embedding       # 只删除 embedding 缓存
    python3 clear_cache.py --all --embedding # 删除所有缓存（包括 embedding）
"""

import argparse
import shutil
import sys
from pathlib import Path

# 将 backend 目录添加到 Python 路径中
backend_dir = Path(__file__).parent.parent.parent.parent.parent.resolve()
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))


# 默认缓存目录
DEFAULT_CACHE_DIR = "/mnt/efs/data/useit/.pathway_cache_useit_logs"

# Embedding 缓存目录
EMBEDDING_CACHE_DIR = "/mnt/efs/data/useit/.embedding_cache"
EMBEDDING_CACHE_NAME = "openai_embeddings"

# 其他可能的缓存目录
OTHER_CACHE_DIRS = [
    "./Cache",  # Pathway 默认缓存目录
    "/mnt/efs/data/useit/.pathway_cache_useit_logs",  # 生产环境缓存目录
]


def clear_cache(cache_dir: str, verbose: bool = True) -> bool:
    """删除指定的缓存目录。
    
    Args:
        cache_dir: 缓存目录路径
        verbose: 是否显示详细信息
    
    Returns:
        如果成功删除返回 True，否则返回 False
    """
    cache_path = Path(cache_dir)
    
    if not cache_path.exists():
        if verbose:
            print(f"ℹ️  缓存目录不存在，无需删除: {cache_dir}")
        return True
    
    try:
        # 计算目录大小
        total_size = sum(f.stat().st_size for f in cache_path.rglob('*') if f.is_file())
        size_mb = total_size / (1024 * 1024)
        
        if verbose:
            print(f"🗑️  正在删除缓存目录: {cache_dir}")
            print(f"   大小: {size_mb:.2f} MB")
        
        shutil.rmtree(cache_path)
        
        if verbose:
            print(f"✅ 成功删除缓存目录: {cache_dir}")
        return True
    except PermissionError:
        print(f"❌ 权限不足，无法删除: {cache_dir}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"❌ 删除缓存目录失败: {e}", file=sys.stderr)
        return False


def clear_embedding_cache(
    cache_dir: str = EMBEDDING_CACHE_DIR,
    cache_name: str = EMBEDDING_CACHE_NAME,
    verbose: bool = True,
) -> bool:
    """删除 embedding 缓存数据库文件。
    
    Args:
        cache_dir: 缓存目录路径
        cache_name: 缓存数据库名称（不含扩展名）
        verbose: 是否显示详细信息
    
    Returns:
        如果成功删除返回 True，否则返回 False
    """
    cache_path = Path(cache_dir)
    cache_db_path = cache_path / f"{cache_name}.db"
    
    if not cache_db_path.exists():
        if verbose:
            print(f"ℹ️  Embedding 缓存文件不存在，无需删除: {cache_db_path}")
        return True
    
    try:
        # 计算文件大小
        size_mb = cache_db_path.stat().st_size / (1024 * 1024)
        
        if verbose:
            print(f"🗑️  正在删除 Embedding 缓存: {cache_db_path}")
            print(f"   大小: {size_mb:.2f} MB")
        
        cache_db_path.unlink()
        
        if verbose:
            print(f"✅ 成功删除 Embedding 缓存: {cache_db_path}")
        return True
    except PermissionError:
        print(f"❌ 权限不足，无法删除: {cache_db_path}", file=sys.stderr)
        return False
    except Exception as e:
        print(f"❌ 删除 Embedding 缓存失败: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(
        description="删除 Pathway 和 Embedding 缓存",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 clear_cache.py                              # 删除默认 Pathway 缓存目录
  python3 clear_cache.py --cache-dir ./Cache          # 删除指定缓存目录
  python3 clear_cache.py --all                        # 删除所有可能的 Pathway 缓存目录
  python3 clear_cache.py --embedding                 # 只删除 Embedding 缓存
  python3 clear_cache.py --all --embedding            # 删除所有缓存（包括 Embedding）
        """,
    )
    
    parser.add_argument(
        "--cache-dir",
        type=str,
        default=None,
        help=f"要删除的 Pathway 缓存目录路径（默认: {DEFAULT_CACHE_DIR}）",
    )
    
    parser.add_argument(
        "--embedding-cache-dir",
        type=str,
        default=None,
        help=f"Embedding 缓存目录路径（默认: {EMBEDDING_CACHE_DIR}）",
    )
    
    parser.add_argument(
        "--embedding-cache-name",
        type=str,
        default=EMBEDDING_CACHE_NAME,
        help=f"Embedding 缓存数据库名称（默认: {EMBEDDING_CACHE_NAME}）",
    )
    
    parser.add_argument(
        "--all",
        action="store_true",
        help="删除所有可能的 Pathway 缓存目录",
    )
    
    parser.add_argument(
        "--embedding",
        action="store_true",
        help="删除 Embedding 缓存",
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="静默模式，不显示详细信息",
    )
    
    args = parser.parse_args()
    
    success_count = 0
    total_count = 0
    
    # 处理 Pathway 缓存
    if args.all:
        # 删除所有可能的 Pathway 缓存目录
        all_dirs = [DEFAULT_CACHE_DIR] + OTHER_CACHE_DIRS
        if not args.quiet:
            print(f"🗑️  准备删除 {len(all_dirs)} 个可能的 Pathway 缓存目录...\n")
        
        for cache_dir in all_dirs:
            total_count += 1
            if clear_cache(cache_dir, verbose=not args.quiet):
                success_count += 1
            if not args.quiet:
                print()
    elif not args.embedding:
        # 删除指定的 Pathway 缓存目录（默认行为）
        cache_dir = args.cache_dir or DEFAULT_CACHE_DIR
        total_count = 1
        if clear_cache(cache_dir, verbose=not args.quiet):
            success_count = 1
    
    # 处理 Embedding 缓存（如果指定了 --embedding）
    if args.embedding:
        embedding_cache_dir = args.embedding_cache_dir or EMBEDDING_CACHE_DIR
        total_count += 1
        if clear_embedding_cache(
            cache_dir=embedding_cache_dir,
            cache_name=args.embedding_cache_name,
            verbose=not args.quiet,
        ):
            success_count += 1
    
    # 显示总结
    if not args.quiet:
        print("=" * 60)
        if success_count == total_count:
            print(f"✅ 成功删除 {success_count}/{total_count} 个缓存")
        else:
            print(f"⚠️  部分成功: {success_count}/{total_count} 个缓存已删除")
        print("=" * 60)
    
    # 返回退出码
    sys.exit(0 if success_count == total_count else 1)


if __name__ == "__main__":
    main()



