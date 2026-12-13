"""매일 도는 파이프라인: 수집 → 파일 반영 → 정규화 → 정산 대조 → SKU 탐지 → 리포트.

각 단계는 재시도하고 job_runs 에 기록합니다. 실패하면 알림을 보내고, 뒤 단계는 있는 데이터로 계속 돕니다.
"""
from __future__ import annotations

import json
import logging
import time
import traceback
from datetime import date, datetime, timedelta
from typing import Callable

from sqlalchemy import func, select
from sqlalchemy.engine import Connection, Engine

from .. import db, normalize
from ..adapters import build_sources
from ..adapters.base import CHANNEL_KINDS
from ..adapters.files import archive, pending_files, read_table
from ..config import Settings
from ..llm.summary import summarize
from ..monitor import rules
from ..notify.send import send
from ..reconcile import matcher

log = logging.getLogger(__name__)


class Pipeline:
    def __init__(self, engine: Engine, settings: Settings, run_date: date):
        self.engine, self.s, self.run_date = engine, settings, run_date
        self.as_of = run_date - timedelta(days=1)  # 어제까지의 데이터로 판단
        self.problems: list[str] = []
        self.raw: dict = {}

    # ---- 공통: 재시도 + 실행 기록
    def step(self, name: str, fn: Callable[[Connection], int | dict | list]):
        cfg = self.s.rules["collect"]
        with self.engine.begin() as conn:
            run_id = conn.execute(db.job_runs.insert().values(
                job=name, run_date=self.run_date, started_at=datetime.now(), status="running")).inserted_primary_key[0]
        attempt, result, error = 0, None, None
        while attempt < cfg["retries"]:
            attempt += 1
            try:
                with self.engine.begin() as conn:
                    result = fn(conn)
                error = None
                break
            except Exception as e:  # noqa: BLE001 - 어떤 실패든 기록하고 재시도
                error = f"{type(e).__name__}: {e}"
                log.warning("%s 실패 (%d/%d): %s", name, attempt, cfg["retries"], error)
                if attempt < cfg["retries"]:
                    time.sleep(cfg["retry_backoff_sec"] * attempt)
        rows = result if isinstance(result, int) else (len(result) if isinstance(result, list) else None)
        msg = error or (json.dumps(result, ensure_ascii=False, default=str) if isinstance(result, dict) else None)
        with self.engine.begin() as conn:
            conn.execute(db.job_runs.update().where(db.job_runs.c.id == run_id).values(
                finished_at=datetime.now(), status="failed" if error else "success",
                row_count=rows, attempts=attempt, message=(msg or "")[:2000] or None))
        if error:
            self.problems.append(f"{name} 실패: {error}")
            log.error("%s\n%s", error, traceback.format_exc(limit=1))
        return result

    # ---- 단계들
    def collect(self, conn: Connection) -> int:
        channels, internal = build_sources(self.s)
        start = self.run_date - timedelta(days=self.s.rules["collect"]["window_days"])
        n = 0
        for ad in channels:
            for kind in CHANNEL_KINDS:
                rows = ad.fetch(kind, start, self.as_of)
                self.raw[(ad.channel, kind)] = rows
                conn.execute(db.raw_payloads.insert().values(
                    channel=ad.channel, kind=kind, row_count=len(rows),
                    payload=json.dumps(rows, ensure_ascii=False, default=str)))
                n += len(rows)
        self.raw[("internal", "products")] = internal.fetch("products", start, self.as_of)
        self.raw[("internal", "inventory")] = internal.fetch("inventory", start, self.as_of)
        return n

    def ingest_files(self, conn: Connection) -> int:
        keywords = {ch: c["deposit_keyword"] for ch, c in self.s.rules["channels"].items()}
        n = 0
        for sub in ("ads", "bank"):
            for path in pending_files(self.s.inbox, sub):
                # 파일 하나가 잘못돼도 나머지는 반영되도록 파일마다 따로 처리하고, 실패한 파일은 rejected/ 로 격리
                try:
                    with conn.begin_nested():
                        if sub == "ads":
                            n += db.upsert(conn, db.ad_daily, normalize.ads(read_table(path)),
                                           ["channel", "sku", "ad_date"])
                        else:
                            rows, unknown = normalize.bank(read_table(path), keywords)
                            n += db.upsert(conn, db.deposits, rows, ["channel", "deposit_date"])
                            if unknown:
                                self.problems.append(f"{path.name}: 판매처를 알 수 없는 입금 {len(unknown)}건")
                    archive(path, self.s.inbox)
                except Exception as e:  # noqa: BLE001
                    archive(path, self.s.inbox, folder="rejected")
                    self.problems.append(f"{path.name} 반영 실패({type(e).__name__}: {str(e)[:200]}) → rejected/ 로 이동")
        return n

    def normalize(self, conn: Connection) -> int:
        n = db.upsert(conn, db.products, [
            {k: p[k] for k in ("sku", "name", "category", "price")}
            for p in self.raw.get(("internal", "products"), [])], ["sku"])
        n += db.upsert(conn, db.inventory_snapshots,
                       normalize.inventory(self.raw.get(("internal", "inventory"), [])), ["sku", "snap_date"])
        for (ch, kind), rows in self.raw.items():
            if ch == "internal":
                continue
            if kind == "orders":
                n += db.upsert(conn, db.orders, normalize.orders(ch, rows), ["channel", "item_no"])
            elif kind == "returns":
                n += db.upsert(conn, db.refunds, normalize.returns(ch, rows), ["channel", "item_no"])
            elif kind == "settlements":
                n += db.upsert(conn, db.settlements, normalize.settlements(ch, rows), ["channel", "item_no"])
        return n

    def check_volume(self, conn: Connection) -> dict:
        """전일 주문 수가 평소보다 크게 적으면 수집 누락을 의심합니다."""
        o = db.orders.c
        counts = dict(conn.execute(
            select(o.order_date, func.count()).where(
                o.order_date.between(self.as_of - timedelta(days=7), self.as_of)).group_by(o.order_date)).all())
        today = counts.get(self.as_of, 0)
        prev = [counts.get(self.as_of - timedelta(days=i), 0) for i in range(1, 8)]
        avg = sum(prev) / 7
        ok = avg == 0 or today >= avg * self.s.rules["collect"]["volume_drop_ratio"]
        if not ok:
            self.problems.append(f"전일 주문 {today}건 (직전 7일 평균 {avg:.0f}건) — 수집 누락 의심")
        return {"orders_yesterday": today, "avg_7d": round(avg, 1), "ok": ok}

    def reconcile(self, conn: Connection) -> dict:
        return matcher.run(conn, self.s, self.as_of)

    def monitor(self, conn: Connection) -> list:
        return rules.run(conn, self.s, self.as_of)

    def facts(self, conn: Connection, recon: dict, alerts: list) -> dict:
        r = db.reconcile_results.c
        top = conn.execute(select(r.channel, r.item_no, r.diff, r.cause, r.detail)
                           .where(r.status == "mismatch").order_by(func.abs(r.diff).desc()).limit(5)).mappings()
        dc = db.deposit_checks.c
        deps = conn.execute(select(dc.channel, dc.settle_date, dc.status, dc.diff)
                            .where(dc.status != "matched").order_by(dc.settle_date)).mappings()
        by_cause = conn.execute(select(r.cause, func.count(), func.sum(r.diff))
                                .where(r.status.in_(["mismatch", "missing"])).group_by(r.cause)
                                .order_by(func.sum(r.diff))).all()
        return {"as_of": self.as_of.isoformat(),
                "by_cause": [{"cause": c, "count": n, "sum": int(s or 0)} for c, n, s in by_cause],
                "reconcile": {k: recon.get(k, 0) for k in ("matched", "mismatch", "missing", "pending",
                                                           "deposit_issues")},
                "top_diffs": [dict(x) for x in top], "deposit_issues": [dict(x) for x in deps],
                "alerts": [{k: a[k] for k in ("sku", "rule", "severity", "owner", "message", "action")}
                           for a in alerts],
                "problems": self.problems}

    def run(self, notify: bool = True) -> dict:
        self.step("collect", self.collect)
        self.step("ingest_files", self.ingest_files)
        self.step("normalize", self.normalize)
        volume = self.step("check_volume", self.check_volume)
        recon = self.step("reconcile", self.reconcile) or {}
        alerts = self.step("monitor", self.monitor) or []
        with self.engine.connect() as conn:
            facts = self.facts(conn, recon, alerts)
        text, source = summarize(facts)
        if self.problems:
            text = "⚠ 파이프라인 경고\n" + "\n".join(f"- {p}" for p in self.problems) + "\n\n" + text
        sent = send(text, self.s.outbox, self.as_of) if notify else []
        return {"as_of": self.as_of.isoformat(), "reconcile": recon, "alerts": len(alerts),
                "volume": volume, "problems": self.problems, "summary_source": source, "sent": sent,
                "report": text}
