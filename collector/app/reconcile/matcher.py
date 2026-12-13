"""C01 정산 대조.

1) 주문 단위: 우리가 계산한 예상 정산액 vs 판매처 정산 내역 → 일치/차액/미정산/대기
   차액이면 어느 항목(수수료, 쿠폰, 배송비, 기타 차감)이 다른지로 원인을 붙입니다.
2) 입금 단위: 판매처 정산 합계 vs 통장 실입금 → 일치/부족/초과/미입금
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.engine import Connection

from .. import db
from ..config import Settings
from ..money import fmt
from .expected import COMPONENTS, Breakdown, due_date, expected_breakdown

CAUSE = {
    "gross": "판매가 불일치",
    "commission": "수수료율 차이",
    "coupon": "쿠폰 분담 처리 차이",
    "shipping": "배송비 정산 차이",
    "other_deduct": "반품 회수비/기타 차감",
}
LABEL = {"gross": "판매금액", "commission": "수수료", "coupon": "쿠폰 차감",
         "shipping": "배송비 정산", "other_deduct": "기타 차감"}


def classify(expected: Breakdown, settled: dict | None, due: date | None, as_of: date,
             s: Settings) -> tuple[str, int | None, str | None, str | None]:
    """(status, diff, cause, detail)"""
    tol = s.rules["reconcile"]["tolerance_won"]
    if settled is None:
        if due is None or due + timedelta(days=s.rules["reconcile"]["grace_days"]) >= as_of:
            return "pending", None, None, None
        return "missing", -expected.net, "미정산", f"정산 예정일 {due} 경과, 판매처 정산 내역 없음"
    diff = settled["net"] - expected.net
    if abs(diff) <= tol:
        return "matched", diff, None, None
    deltas = {k: settled[k] - getattr(expected, k) for k in COMPONENTS}
    key = max(deltas, key=lambda k: abs(deltas[k]))
    if abs(deltas[key]) <= tol:
        return "mismatch", diff, "원인 불명", "항목별 금액은 같으나 합계가 다름"
    detail = f"{LABEL[key]}: 예상 {fmt(getattr(expected, key))} / 실제 {fmt(settled[key])}"
    return "mismatch", diff, CAUSE[key], detail


def run(conn: Connection, s: Settings, as_of: date) -> dict:
    cats = dict(conn.execute(select(db.products.c.sku, db.products.c.category)).all())
    refunds = {(r.channel, r.item_no): r._asdict() for r in conn.execute(select(db.refunds))}
    settled = {(r.channel, r.item_no): r._asdict() for r in conn.execute(select(db.settlements))}

    results = []
    for o in conn.execute(select(db.orders)).mappings():
        o = dict(o)
        key = (o["channel"], o["item_no"])
        refund = refunds.get(key)
        exp = expected_breakdown(o, cats.get(o["sku"], "default"), refund, s)
        due = due_date(o, refund, s)
        st = settled.get(key)
        status, diff, cause, detail = classify(exp, st, due, as_of, s)
        results.append({"channel": o["channel"], "item_no": o["item_no"], "order_no": o["order_no"],
                        "sku": o["sku"], "order_date": o["order_date"], "due_date": due,
                        "expected": exp.net, "settled": st["net"] if st else None, "diff": diff,
                        "status": status, "cause": cause, "detail": detail, "checked_on": as_of})
    db.upsert(conn, db.reconcile_results, results, ["channel", "item_no"])

    # 입금 대조
    totals: dict[tuple, int] = defaultdict(int)
    for st in settled.values():
        totals[(st["channel"], st["settle_date"])] += st["net"]
    deposits = {(r.channel, r.deposit_date): r.amount for r in conn.execute(select(db.deposits))}
    tol = s.rules["reconcile"]["tolerance_won"]
    checks = []
    for (ch, sd), total in sorted(totals.items()):
        if sd >= as_of:
            continue
        got = deposits.get((ch, sd))
        if got is None:
            status, diff = "missing", -total
        else:
            diff = got - total
            status = "matched" if abs(diff) <= tol else ("short" if diff < 0 else "over")
        checks.append({"channel": ch, "settle_date": sd, "settled_total": total, "deposited": got,
                       "diff": diff, "status": status, "checked_on": as_of})
    db.upsert(conn, db.deposit_checks, checks, ["channel", "settle_date"])

    summary = defaultdict(int)
    for r in results:
        summary[r["status"]] += 1
    summary["deposit_issues"] = sum(c["status"] != "matched" for c in checks)
    return dict(summary)
