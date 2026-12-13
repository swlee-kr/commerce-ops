from __future__ import annotations

from datetime import date
from typing import Protocol

# 판매처 어댑터가 돌려주는 데이터 종류. 형태는 판매처 원본 그대로(raw)이고, 표준화는 normalize/에서 합니다.
CHANNEL_KINDS = ("orders", "returns", "settlements")
INTERNAL_KINDS = ("products", "inventory")  # 사내 상품 마스터·재고 시스템


class ChannelAdapter(Protocol):
    channel: str

    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        """[start, end] 기간의 kind 데이터를 판매처 원본 형태로 반환."""
        ...


class InternalSource(Protocol):
    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        ...
