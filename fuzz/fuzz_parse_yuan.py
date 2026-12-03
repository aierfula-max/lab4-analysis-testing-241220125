"""Atheris 模糊测试：金额解析 parse_yuan。

运行：
    PYTHONPATH=. python fuzz/fuzz_parse_yuan.py -max_total_time=120 \
        -dict=fuzz/money.dict fuzz/corpus

崩溃会写到当前目录（或 -artifact_prefix 指定目录）。parse_yuan 对非法输入
应只抛 ValueError；其他异常（TypeError/InvalidOperation/Overflow）都算崩溃。
"""

from __future__ import annotations

import sys

import atheris

with atheris.instrument_imports():
    from qiju.domain.money import parse_yuan


def test_one_input(data: bytes) -> None:
    provider = atheris.FuzzedDataProvider(data)
    text = provider.ConsumeUnicodeNoSurrogates(80)
    try:
        parse_yuan(text)
    except ValueError:
        return


def main() -> None:
    atheris.Setup(sys.argv, test_one_input)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
