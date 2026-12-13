"""DB 스키마와 upsert 헬퍼. SQLite(로컬)와 MySQL(운영) 모두 지원합니다.

스키마의 주인은 Python 쪽이고, Laravel 관리자 화면은 같은 DB를 읽기(일부 쓰기)만 합니다.
"""
from __future__ import annotations

from sqlalchemy import (Column, Date, DateTime, Integer, MetaData, String, Table, Text,
                        UniqueConstraint, create_engine, func)
from sqlalchemy.engine import Connection, Engine

metadata = MetaData()

raw_payloads = Table(
    "raw_payloads", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("kind", String(30), nullable=False),
    Column("fetched_at", DateTime, server_default=func.now()),
    Column("row_count", Integer, nullable=False),
    Column("payload", Text(length=2**31 - 1), nullable=False),  # 원본 JSON (재처리·디버깅용)
)

products = Table(
    "products", metadata,
    Column("sku", String(40), primary_key=True),
    Column("name", String(200), nullable=False),
    Column("category", String(40), nullable=False),
    Column("price", Integer, nullable=False),
)

orders = Table(
    "orders", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("order_no", String(40), nullable=False),
    Column("item_no", String(40), nullable=False),
    Column("sku", String(40), nullable=False, index=True),
    Column("qty", Integer, nullable=False),
    Column("unit_price", Integer, nullable=False),
    Column("seller_coupon", Integer, nullable=False, default=0),
    Column("shipping_fee", Integer, nullable=False, default=0),
    Column("order_date", Date, nullable=False, index=True),
    Column("confirm_date", Date),
    Column("status", String(20), nullable=False),  # paid | delivered | confirmed | returned
    UniqueConstraint("channel", "item_no", name="uq_orders_item"),
)

refunds = Table(
    "refunds", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("item_no", String(40), nullable=False),
    Column("reason", String(20), nullable=False),  # change_of_mind | defect | wrong_item | other
    Column("raw_reason", String(60)),
    Column("return_fee", Integer, nullable=False, default=0),
    Column("refund_date", Date, nullable=False),
    UniqueConstraint("channel", "item_no", name="uq_refunds_item"),
)

settlements = Table(
    "settlements", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("item_no", String(40), nullable=False),
    Column("settle_date", Date, nullable=False, index=True),
    Column("gross", Integer, nullable=False),
    Column("commission", Integer, nullable=False),
    Column("coupon", Integer, nullable=False),
    Column("shipping", Integer, nullable=False),
    Column("other_deduct", Integer, nullable=False),
    Column("net", Integer, nullable=False),
    UniqueConstraint("channel", "item_no", name="uq_settlements_item"),
)

deposits = Table(
    "deposits", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("deposit_date", Date, nullable=False),
    Column("amount", Integer, nullable=False),
    Column("memo", String(200)),
    UniqueConstraint("channel", "deposit_date", name="uq_deposits_day"),
)

reconcile_results = Table(
    "reconcile_results", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("item_no", String(40), nullable=False),
    Column("order_no", String(40), nullable=False),
    Column("sku", String(40), nullable=False),
    Column("order_date", Date, nullable=False),
    Column("due_date", Date),
    Column("expected", Integer, nullable=False),
    Column("settled", Integer),
    Column("diff", Integer),
    Column("status", String(20), nullable=False, index=True),  # matched | mismatch | missing | pending
    Column("cause", String(40)),
    Column("detail", String(300)),
    Column("checked_on", Date, nullable=False),
    UniqueConstraint("channel", "item_no", name="uq_reconcile_item"),
)

deposit_checks = Table(
    "deposit_checks", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("settle_date", Date, nullable=False),
    Column("settled_total", Integer, nullable=False),
    Column("deposited", Integer),
    Column("diff", Integer),
    Column("status", String(20), nullable=False),  # matched | short | over | missing
    Column("checked_on", Date, nullable=False),
    UniqueConstraint("channel", "settle_date", name="uq_deposit_check"),
)

inventory_snapshots = Table(
    "inventory_snapshots", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("sku", String(40), nullable=False),
    Column("snap_date", Date, nullable=False),
    Column("available", Integer, nullable=False),
    UniqueConstraint("sku", "snap_date", name="uq_inventory_day"),
)

ad_daily = Table(
    "ad_daily", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("channel", String(20), nullable=False),
    Column("sku", String(40), nullable=False),
    Column("ad_date", Date, nullable=False, index=True),
    Column("spend", Integer, nullable=False),
    Column("clicks", Integer, nullable=False, default=0),
    Column("conversions", Integer, nullable=False, default=0),
    Column("revenue", Integer, nullable=False, default=0),
    UniqueConstraint("channel", "sku", "ad_date", name="uq_ad_day"),
)

sku_alerts = Table(
    "sku_alerts", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("sku", String(40), nullable=False),
    Column("rule", String(30), nullable=False),  # stockout_ad_leak | low_stock | roas_drop
    Column("alert_date", Date, nullable=False, index=True),
    Column("severity", String(10), nullable=False),  # high | medium
    Column("owner", String(40), nullable=False),
    Column("message", String(300), nullable=False),
    Column("action", String(200), nullable=False),
    Column("metrics", Text),  # JSON
    Column("status", String(20), nullable=False, default="open"),  # open | resolved
    Column("resolved_at", DateTime),
    Column("resolved_by", String(64)),  # 관리자 화면 로그인 사용자
    UniqueConstraint("sku", "rule", "alert_date", name="uq_alert"),
)

job_runs = Table(
    "job_runs", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("job", String(40), nullable=False),
    Column("run_date", Date, nullable=False),
    Column("started_at", DateTime, nullable=False),
    Column("finished_at", DateTime),
    Column("status", String(20), nullable=False),  # running | success | warning | failed
    Column("row_count", Integer),
    Column("attempts", Integer, nullable=False, default=1),
    Column("message", Text),
)


def get_engine(url: str) -> Engine:
    return create_engine(url, future=True)


def init_db(engine: Engine) -> None:
    metadata.create_all(engine)


def upsert(conn: Connection, table: Table, rows: list[dict], keys: list[str]) -> int:
    """키가 겹치면 갱신, 없으면 삽입. 같은 기간을 다시 수집해도 중복이 생기지 않습니다."""
    if not rows:
        return 0
    dialect = conn.dialect.name
    update_cols = [c for c in rows[0] if c not in keys]
    if dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
        stmt = insert(table)
        stmt = stmt.on_conflict_do_update(
            index_elements=keys, set_={c: stmt.excluded[c] for c in update_cols})
    elif dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert
        stmt = insert(table)
        stmt = stmt.on_duplicate_key_update({c: stmt.inserted[c] for c in update_cols})
    else:  # pragma: no cover
        raise NotImplementedError(dialect)
    for i in range(0, len(rows), 500):
        conn.execute(stmt, rows[i:i + 500])
    return len(rows)
