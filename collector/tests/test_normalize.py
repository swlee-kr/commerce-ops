from datetime import date, datetime, timezone

import pytest

from app import normalize
from app.adapters.coupang import coupang_authorization


def test_ads_accepts_korean_and_english_headers():
    rows = normalize.ads([
        {"날짜": "2026-12-01", "매체": "쿠팡", "상품코드": "TS-001", "광고비": "12,000", "전환수": "3",
         "전환매출액": "59,700원"},
        {"date": "2026-12-01", "channel": "naver", "sku": "TS-001", "spend": 5000, "conversions": 1,
         "revenue": 19900},
    ])
    assert rows[0] == {"channel": "coupang", "sku": "TS-001", "ad_date": date(2026, 12, 1), "spend": 12000,
                       "clicks": 0, "conversions": 3, "revenue": 59700}
    assert rows[1]["channel"] == "naver"


def test_ads_missing_column_is_a_clear_error():
    with pytest.raises(ValueError, match="필수 컬럼"):
        normalize.ads([{"날짜": "2026-12-01", "매체": "쿠팡"}])


def test_bank_groups_by_channel_day_and_reports_unknown():
    kw = {"naver": "네이버", "coupang": "쿠팡"}
    rows, unknown = normalize.bank([
        {"거래일자": "2026-12-01", "입금자명": "쿠팡(주)", "입금액": "100,000", "적요": "정산"},
        {"거래일자": "2026-12-01", "입금자명": "쿠팡(주)", "입금액": "50,000", "적요": "정산"},
        {"거래일자": "2026-12-01", "입금자명": "홍길동", "입금액": "1,000", "적요": ""},
    ], kw)
    assert rows == [{"channel": "coupang", "deposit_date": date(2026, 12, 1), "amount": 150000, "memo": "정산"}]
    assert len(unknown) == 1


def test_order_status_and_reason_mapping():
    o = normalize.orders("coupang", [{
        "orderId": 1, "orderItemId": 2, "externalVendorSkuCode": "AC-001", "shippingCount": 1, "salesPrice": 15900,
        "sellerDiscountPrice": 0, "shippingPrice": 3000, "orderedAt": "2026-12-01T11:00:00",
        "confirmedAt": None, "status": "DELIVERING"}])[0]
    assert (o["status"], o["item_no"], o["confirm_date"]) == ("delivered", "2", None)
    r = normalize.returns("naver", [{"productOrderId": "9", "returnReason": "WRONG_DELIVERY",
                                     "claimDeliveryFeeAmount": 6000, "claimRequestDate": "2026-12-02T10:00:00+09:00"}])
    assert r[0]["reason"] == "wrong_item"


def test_coupang_signature_is_deterministic():
    now = datetime(2026, 12, 13, 1, 2, 3, tzinfo=timezone.utc)
    h = coupang_authorization("ak", "sk", "GET", "/v2/x", "a=1", now)
    assert h.startswith("CEA algorithm=HmacSHA256, access-key=ak, signed-date=261213T010203Z, signature=")
    assert h == coupang_authorization("ak", "sk", "GET", "/v2/x", "a=1", now)
