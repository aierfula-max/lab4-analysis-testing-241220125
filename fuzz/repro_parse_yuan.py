"""复现 Atheris 崩溃：把 crash 文件当作 UTF-8 文本喂给 parse_yuan。

用法：
    PYTHONPATH=. python fuzz/repro_parse_yuan.py fuzz/artifacts/crash-xxxx
"""

from __future__ import annotations

import sys

from qiju.domain.money import parse_yuan


def main() -> int:
    if len(sys.argv) != 2:
        print("用法: python fuzz/repro_parse_yuan.py <crash-file>")
        return 2
    payload = open(sys.argv[1], "rb").read()
    text = payload.decode("utf-8", errors="replace")
    print(f"input={text!r}")
    try:
        print(f"result={parse_yuan(text)}")
    except ValueError as exc:
        print(f"ValueError: {exc}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
