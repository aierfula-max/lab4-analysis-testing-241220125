"""ESBMC-Python 反例模型：update_room_type 的时钟源不一致（R1）。

真实代码用 ``date.today()`` 取“今天”，而业务日期来自注入的 ``Clock``。
测试/回放把业务时钟固定在 2026-10-30，系统日期却在 2026-12-03 之后，
于是“未来已售”被算成 0，校验被绕过。

模型把 4 天的已售数写成 s0..s3，business_today=0、system_today=2，
s0=5、s1=s2=s3=0，target=4：
  - 业务口径 max_sold(0) = 5 -> 应拒绝；
  - 代码口径 max_sold(2) = 0 -> 接受。
断言“接受时必须满足 target >= max_sold(business)”会被 ESBMC 推翻。
"""


def max2(a: int, b: int) -> int:
    if a > b:
        return a
    return b


def max_sold(s0: int, s1: int, s2: int, s3: int, start: int) -> int:
    if start <= 0:
        return max2(max2(s0, s1), max2(s2, s3))
    if start == 1:
        return max2(max2(s1, s2), s3)
    if start == 2:
        return max2(s2, s3)
    return s3


def code_accepts(target: int, s0: int, s1: int, s2: int, s3: int, system_today: int) -> bool:
    return target >= max_sold(s0, s1, s2, s3, system_today)


def check() -> None:
    s0: int = 5
    s1: int = 0
    s2: int = 0
    s3: int = 0
    business_today: int = 0
    system_today: int = 2
    target: int = 4
    accepted: bool = code_accepts(target, s0, s1, s2, s3, system_today)
    assert not accepted
    assert target >= max_sold(s0, s1, s2, s3, business_today)


check()
