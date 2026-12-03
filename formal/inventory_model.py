"""ESBMC-Python 模型：库存 hold/release 的原子性与不变量。

对应 infrastructure/repositories/inventory.py 的两条条件 UPDATE：
  hold:    sold + n <= total 且 stop_sale = 0
  release: sold >= n
验证成功后，任何一次成功操作都不会让 0 <= sold <= total 被破坏。
"""

MAX_ROOMS: int = 20


def hold(sold: int, total: int, count: int) -> int:
    """返回操作后的 sold；-1 表示条件不满足（更新 0 行）。"""
    if count <= 0:
        return -1
    if sold + count > total:
        return -1
    return sold + count


def release(sold: int, count: int) -> int:
    """返回操作后的 sold；-1 表示释放超过已售。"""
    if count <= 0:
        return -1
    if sold < count:
        return -1
    return sold - count


def check_hold() -> None:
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
    after: int = hold(sold, total, count)
    if after != -1:
        assert after == sold + count
        assert after >= sold
        assert after <= total


def check_release() -> None:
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
    after: int = release(sold, count)
    if after != -1:
        assert after == sold - count
        assert after >= 0
        assert after <= total


check_hold()
check_release()
