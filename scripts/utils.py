# -*- coding: utf-8 -*-
"""共享工具模块 — 路径解析/时间辅助/通用工具（v3.3 新增）。

本模块集中所有 Manager 复用的"环境感知路径解析"与小型工具函数，
避免在多个文件中复制相同的 tempdir/env 逻辑。
"""
import os
import tempfile
from pathlib import Path


# ============= 路径解析（v3.3 新增统一入口） =============

def resolve_temp_subdir(env_var: str, sub: str) -> Path:
    """解析环境变量覆盖的临时子目录。

    优先级：
    1. 环境变量 <env_var>（如 MID_LEADER_DB_DIR）
    2. 系统 tempdir/<sub>/（避免二进制文件落入 skill 包内）
    """
    env_path = os.environ.get(env_var)
    if env_path:
        return Path(env_path)
    return Path(tempfile.gettempdir()) / "mid-leader-assistant" / sub


def resolve_db_dir() -> Path:
    """数据库目录（兼容 v3.1 的 MID_LEADER_DB_DIR）。"""
    return resolve_temp_subdir("MID_LEADER_DB_DIR", "db")


def resolve_charts_dir() -> Path:
    """图表输出目录（兼容 v3.1 的 MID_LEADER_CHARTS_DIR）。"""
    return resolve_temp_subdir("MID_LEADER_CHARTS_DIR", "charts")


def resolve_exports_dir() -> Path:
    """Excel 导出目录（兼容 v3.2 的 MID_LEADER_EXPORTS_DIR）。"""
    return resolve_temp_subdir("MID_LEADER_EXPORTS_DIR", "exports")


def safe_filename(title: str, ext: str, max_len: int = 30) -> str:
    """构造安全的文件名：保留中英文/数字，其他替换为下划线。

    中文/英文/数字保留，其余（包括空格、路径分隔符）替换为 _。
    """
    cleaned = "".join(
        c if (c.isalnum() or "\u4e00" <= c <= "\u9fff") else "_"
        for c in (title or "")[:max_len]
    )
    cleaned = cleaned.strip("_") or "untitled"
    return f"{cleaned}.{ext.lstrip('.')}"


def ensure_dir(path) -> Path:
    """确保目录存在（递归创建），返回 Path。"""
    p = Path(path) if not isinstance(path, Path) else path
    p.mkdir(parents=True, exist_ok=True)
    return p
