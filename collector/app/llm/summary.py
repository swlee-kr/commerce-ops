"""일일 리포트 문장 만들기.

판정(차액·이상 징후)은 전부 규칙과 계산이 하고, LLM은 그 결과를 사람이 읽기 좋은 문장으로만 정리합니다.
숫자는 LLM이 만들지 않도록 계산된 사실만 넘기고, API를 못 쓰면 템플릿 요약으로 대신합니다.
"""
from __future__ import annotations

import json
import logging
import os

from ..money import fmt

log = logging.getLogger(__name__)
MODEL = os.getenv("LLM_MODEL", "claude-opus-5-5")

SYSTEM = (
    "너는 이커머스 운영팀의 일일 리포트 작성자다. 주어진 JSON 사실만 사용해 한국어로 짧게 정리한다. "
    "숫자를 새로 만들거나 추측하지 않는다. 형식: 첫 줄에 한 문장 요약, 이어서 '정산'과 'SKU' 두 소제목 아래 "
    "담당자가 오늘 할 일을 3줄 이내 불릿으로. 전체 600자 이내."
)


def template_summary(facts: dict) -> str:
    r = facts["reconcile"]
    lines = [f"[{facts['as_of']} 운영 리포트] 정산 차액 {r['mismatch']}건, 미정산 {r['missing']}건, "
             f"입금 이상 {r['deposit_issues']}건 / SKU 알림 {len(facts['alerts'])}건"]
    if facts.get("by_cause"):
        lines.append("■ 정산 차액 원인별")
        for c in facts["by_cause"]:
            lines.append(f"- {c['cause']}: {c['count']}건, 합계 {fmt(c['sum'])}")
    if facts["top_diffs"]:
        lines.append("■ 차액 큰 주문")
        for d in facts["top_diffs"]:
            lines.append(f"- [{d['channel']}] {d['item_no']} {d['cause']}: {fmt(d['diff'])} ({d['detail']})")
    for dep in facts["deposit_issues"]:
        lines.append(f"- [{dep['channel']}] {dep['settle_date']} 입금 {dep['status']}: {fmt(dep['diff'])}")
    if facts["alerts"]:
        lines.append("■ SKU")
        for a in facts["alerts"]:
            lines.append(f"- ({a['owner']}) {a['message']} → {a['action']}")
    return "\n".join(lines)


def llm_summary(facts: dict) -> str | None:
    if os.getenv("LLM_SUMMARY", "on") == "off":
        return None
    try:
        import anthropic  # optional: uv sync --extra llm
    except ImportError:
        return None
    try:
        client = anthropic.Anthropic()
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "low"},
            system=SYSTEM,
            messages=[{"role": "user", "content": json.dumps(facts, ensure_ascii=False, default=str)}],
        )
    except anthropic.AuthenticationError:
        log.info("Claude 인증 정보 없음 → 템플릿 요약 사용")
        return None
    except anthropic.APIStatusError as e:
        log.warning("Claude API 오류 %s → 템플릿 요약 사용", e.status_code)
        return None
    except anthropic.APIConnectionError:
        log.warning("Claude API 연결 실패 → 템플릿 요약 사용")
        return None
    if response.stop_reason == "refusal":
        return None
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return text or None


def summarize(facts: dict) -> tuple[str, str]:
    """(본문, 출처) — 출처는 'llm' 또는 'template'. 원본 표는 템플릿으로 항상 함께 붙입니다."""
    base = template_summary(facts)
    text = llm_summary(facts)
    return (f"{text}\n\n---\n{base}", "llm") if text else (base, "template")
