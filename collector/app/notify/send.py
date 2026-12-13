"""알림 발송. Slack 웹훅 → 텔레그램 → 파일(outbox) 순으로, 설정된 곳에 보냅니다."""
from __future__ import annotations

import logging
import os
from datetime import date
from pathlib import Path

import httpx

log = logging.getLogger(__name__)


def send(text: str, outbox: Path, as_of: date, title: str = "운영 리포트") -> list[str]:
    sent = []
    outbox.mkdir(parents=True, exist_ok=True)
    path = outbox / f"{as_of.isoformat()}_{title.replace(' ', '_')}.md"
    path.write_text(text, encoding="utf-8")
    sent.append(f"file:{path.name}")

    if url := os.getenv("SLACK_WEBHOOK_URL"):
        try:
            httpx.post(url, json={"text": text}, timeout=10).raise_for_status()
            sent.append("slack")
        except httpx.HTTPError as e:
            log.error("Slack 발송 실패: %s", _safe(e))
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        try:
            httpx.post(f"https://api.telegram.org/bot{token}/sendMessage",
                       json={"chat_id": chat, "text": text[:4000]}, timeout=10).raise_for_status()
            sent.append("telegram")
        except httpx.HTTPError as e:
            log.error("텔레그램 발송 실패: %s", _safe(e))
    return sent


def _safe(e: httpx.HTTPError) -> str:
    """웹훅 URL과 봇 토큰은 URL 안에 든 비밀값이라, 오류 메시지(URL 포함) 대신 종류와 상태 코드만 남깁니다."""
    if isinstance(e, httpx.HTTPStatusError):
        return f"HTTP {e.response.status_code}"
    return type(e).__name__
