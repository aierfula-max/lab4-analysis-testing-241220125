"""ESBMC-Python 变异模型：去掉 hold 的 total 守卫后，超卖不变量被推翻。

用于证明 inventory_model.py 的性质不是空断言：
  - 原模型 6 条性质全部通过；
  - 这里删掉 ``sold + count > total`` 守卫，ESBMC 立即给出超卖反例。
"""

MAX_ROOMS: int = 20


def hold_without_guard(sold: int, total: int, count: int) -> int:
    if count <= 0:
        return -1
    return sold + count


def check() -> None:
    sold: int = nondet_int()
    total: int = nondet_int()
    count: int = nondet_int()
    __ESBMC_assume(sold >= 0)
    __ESBMC_assume(sold <= MAX_ROOMS)
    __ESBMC_assume(total >= 0)
    __ESBMC_assume(total <= MAX_ROOMS)
    __ESBMC_assume(sold <= total)
    __ESBMC_assume(count >= 1)
    __ESBMC_assume(count <= MAX_ROOMS)
    after: int = hold_without_guard(sold, total, count)
    assert after <= total


check()
