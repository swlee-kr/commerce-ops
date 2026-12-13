"""보안 점검에서 고친 것들이 다시 깨지지 않도록 하는 회귀 테스트."""
import logging
import zipfile

import httpx
import pytest
from sqlalchemy import select

from app import db
from app.adapters import files
from app.adapters.mock import build_world, write_world
from app.jobs.pipeline import Pipeline
from app.notify import send as notify

from .conftest import RUN_DATE


def test_openpyxl_uses_defusedxml():
    import openpyxl.xml
    assert openpyxl.xml.DEFUSEDXML


def test_csv_row_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "MAX_ROWS", 3)
    p = tmp_path / "ads.csv"
    p.write_text("a\n1\n2\n3\n4\n", encoding="utf-8")
    with pytest.raises(ValueError, match="행을 넘습니다"):
        files.read_table(p)


def test_xlsx_unzipped_size_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "MAX_XLSX_UNZIPPED", 1000)
    p = tmp_path / "bomb.xlsx"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/big.xml", "0" * 5000)
    with pytest.raises(ValueError, match="압축 해제"):
        files.read_table(p)


def test_bad_upload_is_quarantined_and_others_still_load(engine, settings):
    write_world(build_world(RUN_DATE), settings.data_dir)
    bad = settings.inbox / "bank" / "broken.csv"
    bad.write_text("엉뚱한,헤더\n1,2\n", encoding="utf-8")
    result = Pipeline(engine, settings, RUN_DATE).run()
    assert (settings.inbox / "rejected" / "bank" / "broken.csv").exists()
    assert any("broken.csv 반영 실패" in p for p in result["problems"])
    with engine.connect() as c:
        assert c.execute(select(db.deposits)).first() is not None  # 정상 파일은 반영됨


def test_notify_errors_do_not_log_secret_urls(tmp_path, monkeypatch, caplog):
    secret = "https://hooks.slack.example/services/T000/B000/SECRET-TOKEN"
    monkeypatch.setenv("SLACK_WEBHOOK_URL", secret)

    def fake_post(url, **kw):
        req = httpx.Request("POST", url)
        raise httpx.HTTPStatusError("boom " + url, request=req, response=httpx.Response(403, request=req))
    monkeypatch.setattr(notify.httpx, "post", fake_post)
    with caplog.at_level(logging.ERROR):
        notify.send("hi", tmp_path, RUN_DATE)
    assert "SECRET-TOKEN" not in caplog.text
    assert "HTTP 403" in caplog.text
