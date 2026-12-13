"""사용법:
    python -m app.cli init-db
    python -m app.cli seed [--date 2026-12-13]      # 가상 데이터 + inbox CSV 생성
    python -m app.cli run  [--date 2026-12-13]      # 파이프라인 1회 실행 (date = 실행일, 어제까지 분석)
    python -m app.cli schedule                      # 매일 07:30 자동 실행 (APScheduler)
"""
from __future__ import annotations

import argparse
import logging
import os
from datetime import date

from . import db
from .adapters.mock import build_world, write_world
from .config import load_settings
from .jobs.pipeline import Pipeline


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="collector")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    for name in ("seed", "run"):
        sp = sub.add_parser(name)
        sp.add_argument("--date", type=date.fromisoformat, default=date.today())
    sub.choices["run"].add_argument("--no-notify", action="store_true")
    sub.add_parser("schedule")
    args = p.parse_args(argv)

    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    s = load_settings()
    engine = db.get_engine(s.database_url)
    db.init_db(engine)

    if args.cmd == "init-db":
        print(f"DB 준비 완료: {engine.url.render_as_string(hide_password=True)}")  # 비밀번호는 로그에 남기지 않음
    elif args.cmd == "seed":
        world = build_world(args.date)
        path = write_world(world, s.data_dir)
        print(f"가상 데이터 생성: {path} (주문 {len(world['naver']['orders']) + len(world['coupang']['orders'])}건, "
              f"심어 둔 문제 {len(world['anomalies'])}건)")
    elif args.cmd == "run":
        result = Pipeline(engine, s, args.date).run(notify=not args.no_notify)
        print(result["report"])
        print(f"\n[요약 출처: {result['summary_source']}] 발송: {', '.join(result['sent']) or '없음'}")
    elif args.cmd == "schedule":
        from apscheduler.schedulers.blocking import BlockingScheduler
        sched = BlockingScheduler(timezone="Asia/Seoul")
        hour, minute = map(int, os.getenv("RUN_AT", "07:30").split(":"))
        sched.add_job(lambda: Pipeline(engine, s, date.today()).run(), "cron", hour=hour, minute=minute,
                      id="daily", misfire_grace_time=3600, coalesce=True)
        print(f"스케줄러 시작: 매일 {hour:02d}:{minute:02d} (Asia/Seoul)")
        sched.start()


if __name__ == "__main__":
    main()
