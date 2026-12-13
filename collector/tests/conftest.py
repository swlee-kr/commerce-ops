from datetime import date

import pytest

from app import db
from app.config import load_settings

RUN_DATE = date(2026, 12, 13)


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_SUMMARY", "off")
    monkeypatch.delenv("SLACK_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    s = load_settings(data_dir=tmp_path, database_url=f"sqlite:///{tmp_path / 'test.db'}")
    s.rules["collect"]["retry_backoff_sec"] = 0
    return s


@pytest.fixture
def engine(settings):
    e = db.get_engine(settings.database_url)
    db.init_db(e)
    return e
