"""C01 예상 정산액 계산.

    정상 주문:  판매가×수량 − 수수료((판매가×수량 − 판매자쿠폰)×카테고리 요율) − 판매자쿠폰
               + (선결제 배송비 − 배송비 수수료)
    반품 주문:  − 판매자 부담 회수비 (불량·오배송일 때만, 단순 변심은 고객 부담)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta

from ..config import Settings
from ..money import won

COMPONENTS = ("gross", "commission", "coupon", "shipping", "other_deduct")


@dataclass
class Breakdown:
    gross: int = 0
    commission: int = 0
    coupon: int = 0
    shipping: int = 0
    other_deduct: int = 0

    @property
    def net(self) -> int:
        return self.gross - self.commission - self.coupon + self.shipping - self.other_deduct

    def as_dict(self) -> dict:
        return asdict(self)


def expected_breakdown(order: dict, category: str, refund: dict | None, s: Settings) -> Breakdown:
    ch = order["channel"]
    if refund:
        borne = refund["reason"] in s.rules["refund"]["seller_borne_reasons"]
        return Breakdown(other_deduct=refund["return_fee"] if borne else 0)
    gross = order["unit_price"] * order["qty"]
    coupon = order["seller_coupon"]
    ship = order["shipping_fee"]
    return Breakdown(
        gross=gross,
        commission=won((gross - coupon) * s.commission_rate(ch, category)),
        coupon=coupon,
        shipping=ship - won(ship * s.channel(ch)["shipping_commission"]),
    )


def due_date(order: dict, refund: dict | None, s: Settings) -> date | None:
    """판매처가 정산해 줘야 하는 날. 구매확정/반품 전이면 None(아직 정산 대상 아님)."""
    base = refund["refund_date"] if refund else order.get("confirm_date")
    if base is None:
        return None
    return base + timedelta(days=s.channel(order["channel"])["settle_lag_days"])
