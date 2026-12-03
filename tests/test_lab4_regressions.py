"""实验四：由分析与测试定位到的缺陷的回归用例。

这些用例在“带缺陷版本”上会失败，修复后全部通过；它们同时也是
``2.3 缺陷修复`` 的验收证据。
"""

from __future__ import annotations

import gc
import os
import subprocess
from datetime import timedelta

import pytest

from qiju.application import audit_service as audit_module
from qiju.application import build
from qiju.application.audit_service import LogFilter
from qiju.domain.clock import FixedClock
from qiju.domain.errors import NotFound, StateConflict
from qiju.domain.money import parse_yuan
from qiju.infrastructure.backup import backup_database
from qiju.infrastructure.seed import seed_demo
from tests.factories import NOW
from tests.helpers import book, sold


def test_log_filter_cannot_inject_sql(org):
    """D1：action 过滤条件必须是参数，不能拼进 SQL 文本。"""
    book(org, org.customer, request_id="d1-a")
    book(
        org,
        org.customer,
        request_id="d1-b",
        check_in=NOW.date() + timedelta(days=5),
        check_out=NOW.date() + timedelta(days=7),
    )
    benign = org.app.audit.query(org.manager_a, LogFilter(action="ORDER_CREATE"))
    assert benign
    payload = "ORDER_CREATE' OR '1'='1"
    attacked = org.app.audit.query(org.manager_a, LogFilter(action=payload))
    # 参数化查询下，注入串只是一个匹配不到任何记录的普通字符串；
    # 拼接 SQL 时 OR 1=1 会返回全部日志。
    assert attacked == []


def test_update_missing_room_type_raises_not_found(org):
    """D2：房型不存在时应返回 404，而不是对 None 取属性。"""
    with pytest.raises(NotFound):
        org.app.hotels.update_room_type(
            org.manager_a, "room-type-does-not-exist", total_rooms=3
        )


def test_export_csv_closes_file_on_failure(org, tmp_path, monkeypatch):
    """D3：导出中途失败也必须关闭文件（异常路径同样要释放）。"""
    class ExplodingWriter:
        def writerow(self, _row):
            raise RuntimeError("模拟磁盘写入失败")

    monkeypatch.setattr(audit_module.csv, "writer", lambda _handle: ExplodingWriter())
    before = len(os.listdir("/proc/self/fd"))
    errors = []
    for index in range(20):
        try:
            org.app.audit.export_csv(org.manager_a, tmp_path / f"logs-{index}.csv")
        except RuntimeError as exc:  # 保留 traceback，模拟日志系统持有异常
            errors.append(exc)
    after = len(os.listdir("/proc/self/fd"))
    leaked = after - before
    errors.clear()
    gc.collect()
    assert leaked == 0, f"异常路径泄漏了 {leaked} 个文件描述符"


def test_cancel_is_idempotent_and_does_not_release_twice(org):
    """D4：重复取消同一订单不能再次释放库存（double release）。"""
    first = book(org, org.customer, request_id="d4-a")
    book(org, org.customer, request_id="d4-b", confirm_duplicate=True)
    day = first.check_in
    assert sold(org, org.king.id, day) == 2
    org.app.orders.cancel_by_customer(org.customer, first.order_no)
    assert sold(org, org.king.id, day) == 1
    with pytest.raises(StateConflict):
        org.app.orders.cancel_by_customer(org.customer, first.order_no)
    assert sold(org, org.king.id, day) == 1


def test_cli_export_log_rejects_traversal(tmp_path, monkeypatch):
    """D5：export-log 的 --out 不能跳出 exports/ 目录。"""
    from qiju.cli import export_log

    db = tmp_path / "qiju.db"
    app = build(str(db), FixedClock(NOW))
    seed_demo(app, now=NOW)
    app.close()
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError):
        export_log(str(db), "../escaped.csv")
    assert not (tmp_path.parent / "escaped.csv").exists()


def test_backup_rejects_shell_metacharacters(tmp_path):
    """D6：备份参数不能进入 shell，否则可执行任意命令。"""
    marker = tmp_path / "pwned"
    with pytest.raises((ValueError, OSError, subprocess.CalledProcessError)):
        backup_database("qiju.db", f"x'; touch {marker}; '")
    assert not marker.exists()


@pytest.mark.parametrize(
    "text",
    ["Infinity", "+Infinity", "-Infinity", "NaN", "sNaN", "1e999999999", "1e-999999999"],
)
def test_parse_yuan_rejects_non_finite_or_huge(text):
    """R2：非有限值/超大指数必须转为 ValueError，不能把底层异常抛给界面。"""
    with pytest.raises(ValueError):
        parse_yuan(text)


def test_parse_yuan_accepts_normal_values():
    assert parse_yuan("¥1,234.50") == 123450
    assert parse_yuan(" 0 ") == 0


def test_invitation_code_is_consumed_atomically(org):
    """LLM 发现的并发问题：邀请码条件更新必须能报告“已被抢先使用”。"""
    invitation = org.app.auth.issue_invitation(org.admin, org.hotel_b.id)
    now = org.clock.now()
    assert (
        org.app.ctx.repos.invitations.mark_used(
            invitation.code, org.customer.user.id, now
        )
        is True
    )
    assert (
        org.app.ctx.repos.invitations.mark_used(
            invitation.code, org.customer2.user.id, now
        )
        is False
    )
