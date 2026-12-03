"""数据库备份（维护工具）。

桌面版没有 DBA，交付时给运维留一个命令行备份入口：
``python -m qiju.cli backup --target ./backup.db``。
"""

from __future__ import annotations

import subprocess


def backup_database(db_path: str, target: str) -> None:
    """调用 sqlite3 的 ``.backup`` 命令，把数据库复制到 target。"""
    subprocess.run(f"sqlite3 {db_path} '.backup {target}'", shell=True, check=True)
