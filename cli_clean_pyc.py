#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 skill 内的 Python 缓存（__pycache__ + .pyc + .pytest_cache）。

v3.1 新增：解决"禁止上传二进制文件"问题（与 stock-valuation-screener 同类）。
Python 字节码缓存是 .pyc 二进制文件，会触发上传被拒。

用法：
  python cli_clean_pyc.py             # 清理当前 skill
  python cli_clean_pyc.py --dry-run   # 仅显示，不删除
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent


def clean(root: Path, dry_run: bool = False) -> tuple[int, int, int]:
    """清理 root 下所有 __pycache__ / .pyc / .pytest_cache。

    Returns: (清理目录数, 清理文件数, 隐藏目录数)
    """
    n_dirs = 0
    n_files = 0
    n_hidden = 0
    # __pycache__ 目录
    for cache_dir in root.rglob("__pycache__"):
        if not cache_dir.is_dir():
            continue
        pyc_files = list(cache_dir.glob("*.pyc"))
        if dry_run:
            print(f"[DRY-RUN] __pycache__: {cache_dir.relative_to(root)}（{len(pyc_files)} 个 .pyc）")
            n_dirs += 1
            n_files += len(pyc_files)
        else:
            for f in pyc_files:
                f.unlink(missing_ok=True)
            cache_dir.rmdir()
            n_dirs += 1
            n_files += len(pyc_files)
            print(f"[CLEAN] __pycache__: {cache_dir.relative_to(root)}")
    # 散落的 .pyc
    for pyc in root.rglob("*.pyc"):
        if "__pycache__" in str(pyc):
            continue
        if dry_run:
            print(f"[DRY-RUN] 散落 .pyc: {pyc.relative_to(root)}")
            n_files += 1
        else:
            pyc.unlink(missing_ok=True)
            n_files += 1
            print(f"[CLEAN] 散落 .pyc: {pyc.relative_to(root)}")
    # .pytest_cache（隐藏目录）
    for cache in root.rglob(".pytest_cache"):
        if not cache.is_dir():
            continue
        n_hidden += 1
        if dry_run:
            print(f"[DRY-RUN] .pytest_cache: {cache.relative_to(root)}")
        else:
            import shutil
            shutil.rmtree(cache, ignore_errors=True)
            print(f"[CLEAN] .pytest_cache: {cache.relative_to(root)}")
    return n_dirs, n_files, n_hidden


def main():
    parser = argparse.ArgumentParser(description="清理 skill 内 Python 缓存")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--path", default=str(SKILL_DIR))
    args = parser.parse_args()

    root = Path(args.path)
    if not root.exists():
        print(f"[ERROR] 路径不存在: {root}")
        return 1
    print(f"清理路径: {root}")
    print("-" * 60)
    n_dirs, n_files, n_hidden = clean(root, dry_run=args.dry_run)
    print("-" * 60)
    mode = "预览" if args.dry_run else "完成"
    print(f"[{mode}] __pycache__ {n_dirs} 个 + .pyc {n_files} 个 + .pytest_cache {n_hidden} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
