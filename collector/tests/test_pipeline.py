"""가상 데이터에 심어 둔 문제를 파이프라인이 '전부, 그리고 그것만' 찾아내는지 확인합니다."""
from sqlalchemy import func, select

from app import db
from app.adapters.mock import build_world, write_world
from app.jobs.pipeline import Pipeline

from .conftest import RUN_DATE

CAUSE_OF = {"coupon": "쿠폰 분담 처리 차이", "return_fee": "반품 회수비/기타 차감",
            "shipping": "배송비 정산 차이", "commission": "수수료율 차이", "missing": "미정산"}


def run_pipeline(engine, settings):
    world = build_world(RUN_DATE)
    write_world(world, settings.data_dir)
    result = Pipeline(engine, settings, RUN_DATE).run()
    return world, result


def test_finds_every_planted_settlement_problem_and_nothing_else(engine, settings):
    world, result = run_pipeline(engine, settings)
    planted = {(a["channel"], a["item_no"]): CAUSE_OF[a["type"]]
               for a in world["anomalies"] if a["type"] in CAUSE_OF}
    with engine.connect() as c:
        r = db.reconcile_results.c
        found = {(x.channel, x.item_no): x.cause for x in
                 c.execute(select(r.channel, r.item_no, r.cause).where(r.status.in_(["mismatch", "missing"])))}
    assert found == planted
    assert result["problems"] == []


def test_finds_deposit_problems(engine, settings):
    world, _ = run_pipeline(engine, settings)
    planted = {(a["channel"], a["date"], a["type"]) for a in world["anomalies"] if a["type"].startswith("deposit")}
    with engine.connect() as c:
        dc = db.deposit_checks.c
        found = {(x.channel, x.settle_date.isoformat(), "deposit_" + x.status) for x in
                 c.execute(select(dc.channel, dc.settle_date, dc.status).where(dc.status != "matched"))}
    assert found == planted


def test_finds_every_planted_sku_problem(engine, settings):
    world, result = run_pipeline(engine, settings)
    planted = {(a["sku"], a["type"]) for a in world["anomalies"]
               if a["type"] in ("stockout_ad_leak", "low_stock", "roas_drop")}
    with engine.connect() as c:
        found = {(x.sku, x.rule) for x in c.execute(select(db.sku_alerts))}
    assert found == planted
    assert "품절" in result["report"]
    assert (settings.outbox / "2026-12-12_운영_리포트.md").exists()


def test_rerun_is_idempotent_and_keeps_resolved_alerts(engine, settings):
    run_pipeline(engine, settings)
    with engine.begin() as c:
        c.execute(db.sku_alerts.update().values(status="resolved"))
        before = {t.name: c.execute(select(func.count()).select_from(t)).scalar()
                  for t in (db.orders, db.settlements, db.reconcile_results, db.sku_alerts, db.ad_daily)}
    run_pipeline(engine, settings)  # 같은 날 다시 실행 (inbox 파일도 다시 생성됨)
    with engine.connect() as c:
        after = {t.name: c.execute(select(func.count()).select_from(t)).scalar()
                 for t in (db.orders, db.settlements, db.reconcile_results, db.sku_alerts, db.ad_daily)}
        statuses = {s for (s,) in c.execute(select(db.sku_alerts.c.status))}
    assert after == before
    assert statuses == {"resolved"}


def test_failed_step_is_recorded_and_reported(engine, settings, monkeypatch):
    write_world(build_world(RUN_DATE), settings.data_dir)
    p = Pipeline(engine, settings, RUN_DATE)

    def boom(conn):
        raise ConnectionError("판매처 API 타임아웃")
    monkeypatch.setattr(p, "collect", boom)
    result = p.run()
    with engine.connect() as c:
        row = c.execute(select(db.job_runs).where(db.job_runs.c.job == "collect")).one()
    assert (row.status, row.attempts) == ("failed", settings.rules["collect"]["retries"])
    assert "collect 실패" in result["report"]
