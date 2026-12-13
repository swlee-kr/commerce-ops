"""쿠팡 Wing Open API 어댑터 (source: live 일 때 사용).

인증: HMAC-SHA256(signed-date + method + path + query) 서명을 Authorization 헤더에 담습니다.
경로·필드는 https://developers.coupangcorp.com 문서 기준이며, 실제 계정 응답으로 매핑을 확인하세요.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from datetime import date, datetime, timezone
from urllib.parse import urlencode

import httpx

BASE = "https://api-gateway.coupang.com"


def coupang_authorization(access_key: str, secret_key: str, method: str, path: str, query: str,
                          now: datetime | None = None) -> str:
    signed_date = (now or datetime.now(timezone.utc)).strftime("%y%m%dT%H%M%SZ")
    message = signed_date + method + path + query
    signature = hmac.new(secret_key.encode(), message.encode(), hashlib.sha256).hexdigest()
    return (f"CEA algorithm=HmacSHA256, access-key={access_key}, "
            f"signed-date={signed_date}, signature={signature}")


class CoupangWing:
    channel = "coupang"

    def __init__(self):
        self.access = os.environ["COUPANG_ACCESS_KEY"]
        self.secret = os.environ["COUPANG_SECRET_KEY"]
        self.vendor = os.environ["COUPANG_VENDOR_ID"]
        self.http = httpx.Client(base_url=BASE, timeout=30)

    def _get(self, path: str, params: dict) -> dict:
        query = urlencode(params)
        headers = {"Authorization": coupang_authorization(self.access, self.secret, "GET", path, query),
                   "Content-Type": "application/json;charset=UTF-8"}
        r = self.http.get(f"{path}?{query}", headers=headers)
        r.raise_for_status()
        return r.json()

    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        if kind == "orders":
            out = []
            for status in ("ACCEPT", "INSTRUCT", "DEPARTURE", "DELIVERING", "FINAL_DELIVERY"):
                path = f"/v2/providers/openapi/apis/api/v4/vendors/{self.vendor}/ordersheets"
                token = ""
                while True:
                    body = self._get(path, {"createdAtFrom": start.isoformat(), "createdAtTo": end.isoformat(),
                                            "status": status, "maxPerPage": 50, "nextToken": token})
                    for sheet in body.get("data", []):
                        for item in sheet.get("orderItems", []):
                            out.append({**item, "orderId": sheet["orderId"], "orderedAt": sheet["orderedAt"],
                                        "status": status})
                    token = body.get("nextToken") or ""
                    if not token:
                        break
            return out
        if kind == "settlements":
            path = "/v2/providers/openapi/apis/api/v1/revenue-history"
            out, token = [], ""
            while True:
                body = self._get(path, {"vendorId": self.vendor, "recognitionDateFrom": start.isoformat(),
                                        "recognitionDateTo": end.isoformat(), "token": token, "maxPerPage": 50})
                out += body.get("data", [])
                token = body.get("nextToken") or ""
                if not body.get("hasNext"):
                    break
            return out
        raise NotImplementedError(f"coupang live: {kind}")
