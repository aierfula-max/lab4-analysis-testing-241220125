"""数据库备份（维护工具）。

桌面版没有 DBA，交付时给运维留一个命令行备份入口：
``python -m qiju.cli backup --target ./backup.db``。
"""

from __future__ import annotations

import subprocess


def backup_database(db_path: str, target: str) -> None:
    """调用 sqlite3 的 ``.backup`` 命令，把数据库复制到 target。

    参数以列表形式传入，不经过 shell；``target`` 里即使有 ``;``/``'``
    也只会被当成文件名，而不是命令分隔符。
    """
    subprocess.run(
        ["sqlite3", db_path, f".backup {target}"],
        check=True,
    )
