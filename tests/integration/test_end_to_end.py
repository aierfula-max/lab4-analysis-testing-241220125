"""集成测试：真实 SQLite 文件 + 自底向上/自顶向下各一组。

单元测试用内存库、按服务切分；这里验证“仓储 → 应用服务 → 领域规则 →
审计/报表”跨层组合后的行为，包括事务回滚与文件落盘。
"""

from __future__ import annotations

import csv
from datetime import timedelta
from pathlib import Path

import pytest

from qiju.application import Session, build
from qiju.application.audit_service import LogFilter
from qiju.application.booking_service import BookingRequest
from qiju.domain.clock import FixedClock
from qiju.domain.entities import Guest
from qiju.domain.enums import OrderStatus, RejectReason
from qiju.domain.errors import SoldOut
from qiju.infrastructure.seed import DEMO_PASSWORD, seed_demo
from tests.factories import NOW

PASSWORDS = {
    "13600000001": DEMO_PASSWORD,
    "13700000001": "Front@2026",
    "13900000001": "Manager@2026",
    "13800000000": "Admin@2026",
}


@pytest.fixture()
def live_app(tmp_path: Path):
    db = tmp_path / "qiju.db"
    app = build(str(db), FixedClock(NOW))
    seed_demo(app, now=NOW)
    yield app, db
    app.close()


def login(app, phone: str) -> Session:
    return app.auth.login(phone, PASSWORDS[phone])


def test_full_customer_journey_persists_to_disk(live_app):
    """自顶向下：登录 → 搜索 → 下单 → 确认 → 取消 → 退款 → 报表。"""
    app, db = live_app
    customer = login(app, "13600000001")
    front = login(app, "13700000001")
    manager = login(app, "13900000001")
    today = NOW.date()

    results = app.booking.search(
        city="南京",
        check_in=today + timedelta(days=1),
        check_out=today + timedelta(days=3),
        guests=2,
    )
    assert results
    picked = results[0]
    order = app.booking.create_order(
        customer,
        BookingRequest(
            room_type_id=picked.room_type.id,
            check_in=today + timedelta(days=1),
            check_out=today + timedelta(days=3),
            room_count=1,
            guests=[Guest("集成测试", "13600000001")],
            request_id="integration-1",
        ),
    )
    assert order.status is OrderStatus.PENDING
    app.orders.confirm(front, order.order_no)
    canceled, refund = app.orders.cancel_by_customer(customer, order.order_no)
    assert canceled.status is OrderStatus.CANCELED
    assert refund.refundable_cents == order.total_cents

    summary = app.reports.summary(
        manager, start=today, end=today + timedelta(days=7), hotel_id=order.hotel_id
    )
    assert summary.refund_cents >= refund.refundable_cents
    assert db.exists() and db.stat().st_size > 0
    logs = app.audit.query(manager, LogFilter(object_id=order.id))
    assert {log.action for log in logs} >= {"ORDER_CREATE", "ORDER_CONFIRM", "ORDER_CANCEL"}


def test_booking_rolls_back_all_nights_on_partial_sold_out(live_app):
    """自底向上：库存仓储的条件 UPDATE → 预订服务事务回滚。"""
    app, _ = live_app
    customer = login(app, "13600000001")
    manager = login(app, "13900000001")
    today = NOW.date()
    check_in = today + timedelta(days=1)
    check_out = today + timedelta(days=4)
    room_type = app.hotels.create_room_type(
        manager,
        name="回滚测试房",
        capacity=1,
        total_rooms=2,
        base_price_cents=20000,
    )
    # 第二天只剩 1 间，先被人订满。
    app.inventory.set_day(
        manager,
        room_type_id=room_type.id,
        day=check_in,
        total_rooms=2,
        price_cents=20000,
    )
    app.inventory.set_day(
        manager,
        room_type_id=room_type.id,
        day=check_in + timedelta(days=1),
        total_rooms=1,
        price_cents=20000,
    )
    app.booking.create_order(
        customer,
        BookingRequest(
            room_type_id=room_type.id,
            check_in=check_in + timedelta(days=1),
            check_out=check_in + timedelta(days=2),
            room_count=1,
            guests=[Guest("占满", "13600000001")],
            request_id="integration-fill",
        ),
    )
    before = {
        day: app.ctx.repos.inventory.get(room_type.id, day).sold_rooms
        for day in (check_in, check_in + timedelta(days=1))
    }
    with pytest.raises(SoldOut):
        app.booking.create_order(
            customer,
            BookingRequest(
                room_type_id=room_type.id,
                check_in=check_in,
                check_out=check_out,
                room_count=1,
                guests=[Guest("回滚", "13600000001")],
                request_id="integration-rollback",
            ),
        )
    after = {
        day: app.ctx.repos.inventory.get(room_type.id, day).sold_rooms
        for day in (check_in, check_in + timedelta(days=1))
    }
    assert after == before  # 第一天已扣的库存必须回滚


def test_reject_and_export_are_consistent(live_app, tmp_path: Path):
    """审计导出跨越订单、日志、CSV 三层。"""
    app, _ = live_app
    customer = login(app, "13600000001")
    front = login(app, "13700000001")
    manager = login(app, "13900000001")
    order = app.booking.create_order(
        customer,
        BookingRequest(
            room_type_id=app.booking.search(
                city="南京", check_in=NOW.date() + timedelta(days=1),
                check_out=NOW.date() + timedelta(days=2), guests=1,
            )[0].room_type.id,
            check_in=NOW.date() + timedelta(days=1),
            check_out=NOW.date() + timedelta(days=2),
            room_count=1,
            guests=[Guest("导出", "13600000001")],
            request_id="integration-export",
        ),
    )
    app.orders.reject(front, order.order_no, reason=RejectReason.OTHER, note="客人电话 13600000001")
    target = tmp_path / "audit.csv"
    count = app.audit.export_csv(manager, target)
    assert count > 0
    with target.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    assert rows[0][0] == "日志ID"
    assert len(rows) == count + 1
    assert "13600000001" not in target.read_text(encoding="utf-8-sig")
    assert "136****0001" in target.read_text(encoding="utf-8-sig")


def test_scheduler_and_reconciliation_share_the_same_clock(live_app):
    """调度器、报表、订单服务必须读同一个注入时钟（R1 回归的跨层版本）。"""
    app, _ = live_app
    customer = login(app, "13600000001")
    front = login(app, "13700000001")
    order = app.booking.create_order(
        customer,
        BookingRequest(
            room_type_id=app.booking.search(
                city="南京", check_in=NOW.date() + timedelta(days=1),
                check_out=NOW.date() + timedelta(days=2), guests=1,
            )[0].room_type.id,
            check_in=NOW.date() + timedelta(days=1),
            check_out=NOW.date() + timedelta(days=2),
            room_count=1,
            guests=[Guest("调度", "13600000001")],
            request_id="integration-scheduler",
        ),
    )
    app.orders.confirm(front, order.order_no)
    app.ctx.clock.set(NOW + timedelta(days=2))
    report = app.scheduler.run()
    assert report.no_shows >= 1
    assert app.orders.get(customer, order.order_no).status is OrderStatus.NO_SHOW
    assert report.diffs == []
