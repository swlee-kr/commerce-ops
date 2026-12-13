from datetime import date

from app.money import won
from app.reconcile.expected import Breakdown, due_date, expected_breakdown
from app.reconcile.matcher import classify

ORDER = {"channel": "coupang", "unit_price": 25900, "qty": 2, "seller_coupon": 2000, "shipping_fee": 0,
         "confirm_date": date(2026, 12, 1)}


def test_won_rounds_half_up():
    assert won(0.5) == 1 and won(2.5) == 3 and won(-0.4) == 0


def test_expected_normal_order(settings):
    b = expected_breakdown(ORDER, "top", None, settings)
    # (51,800 - 2,000) × 10.8% = 5,378.4 → 5,378
    assert b == Breakdown(gross=51800, commission=5378, coupon=2000, shipping=0, other_deduct=0)
    assert b.net == 51800 - 5378 - 2000


def test_expected_uses_category_rate_and_shipping_commission(settings):
    o = {**ORDER, "channel": "naver", "unit_price": 19900, "qty": 1, "seller_coupon": 0, "shipping_fee": 3000}
    b = expected_breakdown(o, "acc", None, settings)
    assert b.commission == won(19900 * 0.0563)
    assert b.shipping == 3000 - won(3000 * 0.0363)
    b2 = expected_breakdown({**ORDER, "unit_price": 20000, "qty": 1, "seller_coupon": 0}, "acc", None, settings)
    assert b2.commission == 2300  # 쿠팡 acc 11.5%


def test_refund_return_fee_depends_on_reason(settings):
    seller = expected_breakdown(ORDER, "top", {"reason": "defect", "return_fee": 6000}, settings)
    customer = expected_breakdown(ORDER, "top", {"reason": "change_of_mind", "return_fee": 6000}, settings)
    assert seller.net == -6000 and customer.net == 0


def test_due_date(settings):
    assert due_date(ORDER, None, settings) == date(2026, 12, 8)  # 쿠팡 +7일
    assert due_date({**ORDER, "confirm_date": None}, None, settings) is None


def _settled(b: Breakdown, **over):
    d = {**b.as_dict(), **over}
    d["net"] = d["gross"] - d["commission"] - d["coupon"] + d["shipping"] - d["other_deduct"]
    return d


def test_classify_matched_and_tolerance(settings):
    b = Breakdown(gross=10000, commission=1080)
    assert classify(b, _settled(b), date(2026, 12, 1), date(2026, 12, 5), settings)[0] == "matched"
    assert classify(b, _settled(b, commission=1090), None, date(2026, 12, 5), settings)[0] == "matched"  # 10원 이하


def test_classify_names_the_component_that_differs(settings):
    b = Breakdown(gross=30000, commission=3240, coupon=0, shipping=2910)
    status, diff, cause, detail = classify(b, _settled(b, coupon=2000), None, date(2026, 12, 5), settings)
    assert (status, diff, cause) == ("mismatch", -2000, "쿠폰 분담 처리 차이")
    assert "2,000원" in detail
    assert classify(b, _settled(b, shipping=0), None, date(2026, 12, 5), settings)[2] == "배송비 정산 차이"
    assert classify(b, _settled(b, commission=3600), None, date(2026, 12, 5), settings)[2] == "수수료율 차이"


def test_classify_missing_vs_pending(settings):
    b = Breakdown(gross=10000, commission=1080)
    as_of = date(2026, 12, 10)
    assert classify(b, None, None, as_of, settings)[0] == "pending"               # 아직 구매확정 전
    assert classify(b, None, date(2026, 12, 9), as_of, settings)[0] == "pending"   # 유예 기간 안
    status, diff, cause, _ = classify(b, None, date(2026, 12, 5), as_of, settings)
    assert (status, diff, cause) == ("missing", -b.net, "미정산")
