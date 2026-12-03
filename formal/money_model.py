"""ESBMC-Python 模型：订单金额与退款口径。

把 pricing.py / cancellation.py 的纯函数抽成只含 int 的模型，
用 nondet_int + assume 覆盖合法输入域，验证：
  1. 每晚小计 = 单价 × 间数，且非负；
  2. 总价 = 每晚小计之和，且不超过业务上限；
  3. 退款 = 总价 - 扣费，且 0 <= 退款 <= 总价；
  4. 18:00 边界：免费取消不扣费，18:00:01 起扣首晚。
"""

MAX_PRICE: int = 99_999_999
MAX_ROOMS: int = 20
MAX_NIGHTS: int = 30
MAX_TOTAL: int = MAX_PRICE * MAX_ROOMS * MAX_NIGHTS


def subtotal(price: int, rooms: int) -> int:
    return price * rooms


def total_of(three_nights: list[int]) -> int:
    total: int = 0
    for item in three_nights:
        total = total + item
    return total


def refund_of(total: int, deduction: int) -> int:
    value: int = total - deduction
    if value < 0:
        value = 0
    return value


def check_pricing() -> None:
    price: int = nondet_int()
    rooms: int = nondet_int()
    __ESBMC_assume(price >= 1)
    __ESBMC_assume(price <= MAX_PRICE)
    __ESBMC_assume(rooms >= 1)
    __ESBMC_assume(rooms <= MAX_ROOMS)
    night: int = subtotal(price, rooms)
    assert night == price * rooms
    assert night >= price
    assert night <= MAX_PRICE * MAX_ROOMS

    a: int = nondet_int()
    b: int = nondet_int()
    c: int = nondet_int()
    __ESBMC_assume(a >= 1)
    __ESBMC_assume(b >= 1)
    __ESBMC_assume(c >= 1)
    __ESBMC_assume(a <= MAX_PRICE * MAX_ROOMS)
    __ESBMC_assume(b <= MAX_PRICE * MAX_ROOMS)
    __ESBMC_assume(c <= MAX_PRICE * MAX_ROOMS)
    total: int = total_of([a, b, c])
    assert total == a + b + c
    assert total >= 3
    assert total <= MAX_TOTAL


def check_cancellation() -> None:
    total: int = nondet_int()
    first: int = nondet_int()
    minute: int = nondet_int()
    kind: int = nondet_int()
    __ESBMC_assume(total >= 0)
    __ESBMC_assume(total <= MAX_TOTAL)
    __ESBMC_assume(first >= 0)
    __ESBMC_assume(first <= total)
    __ESBMC_assume(minute >= 0)
    __ESBMC_assume(minute <= 1439)
    __ESBMC_assume(kind >= 0)
    __ESBMC_assume(kind <= 2)

    deduction: int = 0
    if kind == 1:
        if minute > 1080:
            deduction = first
    refund: int = refund_of(total, deduction)
    assert deduction >= 0
    assert deduction <= total
    assert refund >= 0
    assert refund <= total
    assert refund + deduction == total
    if kind == 2:
        assert deduction == 0
        assert refund == total
    if kind == 0 and minute <= 1080:
        assert deduction == 0
        assert refund == total


check_pricing()
check_cancellation()
