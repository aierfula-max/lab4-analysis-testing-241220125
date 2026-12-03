"""退款口径（qiju.domain.cancellation）的边界矩阵。

选定“取消/未入住/提前退房退款”这一个子功能做细粒度测试：
- 18:00 前后、入住日前后各 1 秒；
- 单晚/多晚、首晚价格不同；
- 酒店取消/平台强制/拒单/未入住/提前退房。
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pytest

from qiju.domain.cancellation import (
    cancel_quote,
    early_checkout_quote,
    no_show_quote,
    reject_quote,
)
from qiju.domain.clock import HOTEL_TZ
from qiju.domain.entities import Hotel, Order, OrderNight, RoomType
from qiju.domain.enums import CancelReason, OrderStatus, RefundEvent


def make_order(check_in: date = date(2026, 10, 10), nights: int = 2) -> Order:
    hotel = Hotel(
        id="h1", name="测试酒店", city="南京", address="路 1 号",
        phone="02580000001", created_at=datetime(2026, 1, 1, tzinfo=HOTEL_TZ),
    )
    room = RoomType(
        id="r1", hotel_id=hotel.id, name="大床房", capacity=2,
        total_rooms=10, base_price_cents=30000,
    )
    detail = [
        OrderNight(
            day=check_in + timedelta(days=index),
            price_cents=10000 * (index + 1),
            room_count=2,
            subtotal_cents=20000 * (index + 1),
        )
        for index in range(nights)
    ]
    return Order(
        id="o1", order_no="QJ20261010abcdef", user_id="u1", hotel_id=hotel.id,
        room_type_id=room.id, check_in=check_in, check_out=check_in + timedelta(days=nights),
        room_count=2, total_cents=sum(item.subtotal_cents for item in detail),
        status=OrderStatus.CONFIRMED, request_id="matrix",
        created_at=datetime(2026, 10, 1, tzinfo=HOTEL_TZ), nights=detail,
    )


@pytest.mark.parametrize(
    ("offset_seconds", "expected_deduction"),
    [(-86400, 0), (-1, 0), (0, 0), (1, 20000), (3600, 20000)],
)
def test_customer_cancel_18_boundary(offset_seconds, expected_deduction):
    order = make_order()
    deadline = datetime.combine(order.check_in, time(18, 0), tzinfo=HOTEL_TZ)
    quote = cancel_quote(order, deadline + timedelta(seconds=offset_seconds), CancelReason.CUSTOMER)
    assert quote.deducted_cents == expected_deduction
    assert quote.refundable_cents == order.total_cents - expected_deduction


def test_customer_cancel_previous_day_is_free():
    order = make_order()
    quote = cancel_quote(
        order, datetime(2026, 10, 9, 23, 59, 59, tzinfo=HOTEL_TZ), CancelReason.CUSTOMER
    )
    assert quote.refundable_cents == order.total_cents
    assert quote.deducted_cents == 0


def test_customer_cancel_after_check_in_day_rejected():
    order = make_order()
    from qiju.domain.errors import StateConflict

    with pytest.raises(StateConflict):
        cancel_quote(
            order, datetime(2026, 10, 11, 9, 0, tzinfo=HOTEL_TZ), CancelReason.CUSTOMER
        )


def test_timeout_and_hotel_and_admin_are_full_refund():
    order = make_order()
    moment = datetime(2026, 10, 10, 20, 0, tzinfo=HOTEL_TZ)
    for reason, event in (
        (CancelReason.TIMEOUT, RefundEvent.CANCEL),
        (CancelReason.HOTEL_CLOSED, RefundEvent.HOTEL_CLOSED),
        (CancelReason.ADMIN_FORCE, RefundEvent.ADMIN_FORCE),
    ):
        quote = cancel_quote(order, moment, reason)
        assert quote.refundable_cents == order.total_cents
        assert quote.deducted_cents == 0
        assert quote.event is event


def test_reject_quote_is_full_refund():
    order = make_order()
    assert reject_quote(order).refundable_cents == order.total_cents


def test_no_show_charges_first_night_only():
    order = make_order()
    quote = no_show_quote(order)
    assert quote.deducted_cents == 20000
    assert quote.refundable_cents == order.total_cents - 20000


@pytest.mark.parametrize("actual_offset", [1, 2, 3, 4])
def test_early_checkout_releases_only_unused_nights(actual_offset):
    order = make_order(nights=4)
    actual = order.check_in + timedelta(days=actual_offset)
    quote = early_checkout_quote(order, actual)
    expected = sum(n.subtotal_cents for n in order.nights if n.day >= actual)
    assert quote.refundable_cents == expected
    assert quote.deducted_cents == 0


@pytest.mark.parametrize("actual_offset", [0, -1])
def test_early_checkout_before_check_in_rejected(actual_offset):
    order = make_order()
    from qiju.domain.errors import StateConflict

    with pytest.raises(StateConflict):
        early_checkout_quote(order, order.check_in + timedelta(days=actual_offset))


def test_early_checkout_on_or_after_planned_date_is_zero_refund():
    order = make_order()
    assert early_checkout_quote(order, order.check_out).refundable_cents == 0
    assert early_checkout_quote(order, order.check_out + timedelta(days=2)).refundable_cents == 0
