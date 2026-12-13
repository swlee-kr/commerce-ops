"""SKU 기준으로 주문·재고·광고 데이터를 합칩니다 (판매처별로 흩어진 데이터를 SKU로 join)."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from .. import db


@dataclass
class SkuDay:
    units: int = 0
    stock: int | None = None
    spend: int = 0
    ad_revenue: int = 0


@dataclass
class SkuSeries:
    sku: str
    name: str
    days: dict[date, SkuDay] = field(default_factory=lambda: defaultdict(SkuDay))

    def window(self, end: date, n: int) -> list[SkuDay]:
        return [self.days[end - timedelta(days=i)] for i in range(n)]


def load(conn: Connection, as_of: date, lookback: int = 30) -> dict[str, SkuSeries]:
    start = as_of - timedelta(days=lookback)
    series = {r.sku: SkuSeries(r.sku, r.name) for r in conn.execute(select(db.products))}

    def get(sku):
        return series.setdefault(sku, SkuSeries(sku, sku))

    o = db.orders.c
    for sku, day, units in conn.execute(
            select(o.sku, o.order_date, func.sum(o.qty))
            .where(o.order_date.between(start, as_of)).group_by(o.sku, o.order_date)):
        get(sku).days[day].units = int(units)
    i = db.inventory_snapshots.c
    for sku, day, avail in conn.execute(
            select(i.sku, i.snap_date, i.available).where(i.snap_date.between(start, as_of))):
        get(sku).days[day].stock = avail
    a = db.ad_daily.c
    for sku, day, spend, rev in conn.execute(
            select(a.sku, a.ad_date, func.sum(a.spend), func.sum(a.revenue))
            .where(a.ad_date.between(start, as_of)).group_by(a.sku, a.ad_date)):
        sd = get(sku).days[day]
        sd.spend, sd.ad_revenue = int(spend), int(rev)
    return series
