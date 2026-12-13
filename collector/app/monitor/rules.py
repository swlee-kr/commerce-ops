"""C04 SKU 이상 징후 룰. 판정은 전부 규칙으로 하고, 임계치는 config/rules.yaml 에서 읽습니다.

- stockout_ad_leak : 재고 0인데 광고비가 나감          → 마케터: 광고 일시중지
- low_stock        : 재고 ÷ 최근 7일 평균 판매 < N일    → MD: 추가 발주
- roas_drop        : 최근 N일 ROAS가 기준 대비 X% 하락  → 마케터: 소재·입찰 점검
"""
from __future__ import annotations

import json
from datetime import date, timedelta

from sqlalchemy.engine import Connection

from .. import db
from ..config import Settings
from ..money import fmt
from . import features


def _roas(days: list[features.SkuDay]) -> tuple[float | None, int]:
    spend = sum(d.spend for d in days)
    return (sum(d.ad_revenue for d in days) / spend if spend else None), spend


def evaluate(series: features.SkuSeries, as_of: date, s: Settings) -> list[dict]:
    m = s.rules["monitor"]
    owners = s.rules["owners"]
    today = series.days.get(as_of, features.SkuDay())
    alerts = []

    def alert(rule, severity, owner, message, action, metrics):
        alerts.append({"sku": series.sku, "rule": rule, "alert_date": as_of, "severity": severity,
                       "owner": owners[owner], "message": message, "action": action,
                       "metrics": json.dumps(metrics, ensure_ascii=False), "status": "open"})

    # 1) 품절 광고 누수
    if today.stock == 0 and today.spend >= m["stockout_ad_spend_min"]:
        streak, leaked, d = 0, 0, as_of
        while series.days.get(d) and series.days[d].stock == 0:
            streak += 1
            leaked += series.days[d].spend
            d -= timedelta(days=1)
        alert("stockout_ad_leak", "high", "marketer",
              f"{series.name}: {streak}일째 품절인데 광고 집행 중 (누적 {fmt(leaked)})",
              "광고 캠페인 일시중지, 재입고 일정 MD 확인",
              {"stockout_days": streak, "leaked_spend": leaked, "spend_today": today.spend})

    # 2) 재고 부족 임박
    week = series.window(as_of, 7)
    avg_units = sum(d.units for d in week) / 7
    if today.stock and avg_units > 0:
        cover = today.stock / avg_units
        if cover < m["low_stock_cover_days"]:
            alert("low_stock", "high" if cover < 1.5 else "medium", "md",
                  f"{series.name}: 재고 {today.stock}개, 약 {cover:.1f}일치 남음",
                  "추가 발주·입고 일정 조율" + (", 광고 증액 보류" if today.spend else ""),
                  {"stock": today.stock, "avg_units_7d": round(avg_units, 2), "days_of_cover": round(cover, 2)})

    # 3) ROAS 급락 (품절이면 1)에서 이미 잡으므로 제외)
    if today.stock != 0:
        recent_roas, _ = _roas(series.window(as_of, m["roas_recent_days"]))
        base_days = series.window(as_of - timedelta(days=m["roas_recent_days"]), m["roas_baseline_days"])
        base_roas, base_spend = _roas(base_days)
        if (recent_roas is not None and base_roas and base_spend >= m["roas_min_baseline_spend"]
                and recent_roas < base_roas * (1 - m["roas_drop_ratio"])):
            drop = 1 - recent_roas / base_roas
            alert("roas_drop", "medium", "marketer",
                  f"{series.name}: ROAS {base_roas:.0%} → {recent_roas:.0%} ({drop:.0%} 하락)",
                  "소재·입찰가·상세페이지 변경 이력 점검",
                  {"baseline_roas": round(base_roas, 3), "recent_roas": round(recent_roas, 3),
                   "drop": round(drop, 3)})
    return alerts


def run(conn: Connection, s: Settings, as_of: date) -> list[dict]:
    alerts = []
    for series in features.load(conn, as_of).values():
        alerts += evaluate(series, as_of, s)
    # 담당자가 이미 처리(resolved)한 알림 상태는 덮어쓰지 않도록 status 는 신규일 때만 넣습니다.
    existing = {(r.sku, r.rule) for r in conn.execute(
        db.sku_alerts.select().where(db.sku_alerts.c.alert_date == as_of))}
    new = [a for a in alerts if (a["sku"], a["rule"]) not in existing]
    if new:
        conn.execute(db.sku_alerts.insert(), new)
    return alerts
