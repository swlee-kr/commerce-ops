"""네이버 커머스 API 어댑터 (source: live 일 때 사용).

인증: client_id + timestamp 를 client_secret(bcrypt salt)으로 bcrypt 해시 → base64 → 토큰 발급.
엔드포인트·필드는 https://apicenter.commerce.naver.com 문서 기준이며, 판매자 계정으로 실제 호출해
응답 필드명을 확인한 뒤 normalize/naver.py 의 매핑을 맞추세요. (mock 데이터는 같은 필드명을 씁니다.)
"""
from __future__ import annotations

import base64
import os
import time
from datetime import date, datetime, timedelta

import httpx

BASE = "https://api.commerce.naver.com/external"


class NaverCommerce:
    channel = "naver"

    def __init__(self, client_id: str | None = None, client_secret: str | None = None):
        self.client_id = client_id or os.environ["NAVER_CLIENT_ID"]
        self.client_secret = client_secret or os.environ["NAVER_CLIENT_SECRET"]
        self._token: str | None = None
        self._token_exp = 0.0
        self.http = httpx.Client(base_url=BASE, timeout=30)

    def _sign(self, ts: int) -> str:
        import bcrypt  # optional dependency: uv sync --extra live
        hashed = bcrypt.hashpw(f"{self.client_id}_{ts}".encode(), self.client_secret.encode())
        return base64.b64encode(hashed).decode()

    def _auth(self) -> dict:
        if not self._token or time.time() > self._token_exp - 60:
            ts = int(time.time() * 1000)
            r = self.http.post("/v1/oauth2/token", data={
                "client_id": self.client_id, "timestamp": ts, "client_secret_sign": self._sign(ts),
                "grant_type": "client_credentials", "type": "SELF"})
            r.raise_for_status()
            body = r.json()
            self._token, self._token_exp = body["access_token"], time.time() + body["expires_in"]
        return {"Authorization": f"Bearer {self._token}"}

    def _changed_product_order_ids(self, start: date, end: date) -> list[str]:
        ids: list[str] = []
        day = start
        while day <= end:  # 변경 내역 조회는 최대 24시간 범위
            frm = datetime(day.year, day.month, day.day).isoformat() + ".000+09:00"
            to = (datetime(day.year, day.month, day.day) + timedelta(days=1)).isoformat() + ".000+09:00"
            r = self.http.get("/v1/pay-order/seller/product-orders/last-changed-statuses",
                              params={"lastChangedFrom": frm, "lastChangedTo": to}, headers=self._auth())
            r.raise_for_status()
            ids += [x["productOrderId"] for x in (r.json().get("data") or {}).get("lastChangeStatuses", [])]
            day += timedelta(days=1)
        return ids

    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        if kind == "orders":
            ids = self._changed_product_order_ids(start, end)
            out = []
            for i in range(0, len(ids), 300):
                r = self.http.post("/v1/pay-order/seller/product-orders/query",
                                   json={"productOrderIds": ids[i:i + 300]}, headers=self._auth())
                r.raise_for_status()
                out += r.json().get("data", [])
            return out
        # TODO: 반품(클레임)·정산 API는 판매자 계정 권한에 따라 경로가 다릅니다. 문서 확인 후 구현.
        raise NotImplementedError(f"naver live: {kind}")
