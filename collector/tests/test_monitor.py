from datetime import date, timedelta

from app.monitor.features import SkuDay, SkuSeries
from app.monitor.rules import evaluate

AS_OF = date(2026, 12, 12)


def series(fn) -> SkuSeries:
    s = SkuSeries("SKU-1", "테스트 상품")
    for i in range(30):
        d = AS_OF - timedelta(days=i)
        s.days[d] = fn(i)
    return s


def rules_of(alerts):
    return {a["rule"] for a in alerts}


def test_healthy_sku_has_no_alerts(settings):
    s = series(lambda i: SkuDay(units=5, stock=100, spend=20000, ad_revenue=100000))
    assert evaluate(s, AS_OF, settings) == []


def test_stockout_ad_leak_counts_streak_and_spend(settings):
    s = series(lambda i: SkuDay(units=0, stock=0, spend=10000, ad_revenue=0) if i < 4
               else SkuDay(units=5, stock=50, spend=20000, ad_revenue=100000))
    alerts = evaluate(s, AS_OF, settings)
    assert rules_of(alerts) == {"stockout_ad_leak"}  # 품절이면 ROAS 하락은 따로 안 띄움
    assert "4일째" in alerts[0]["message"] and "40,000원" in alerts[0]["message"]


def test_stockout_without_ads_is_not_a_leak(settings):
    s = series(lambda i: SkuDay(units=0, stock=0, spend=0) if i < 3 else SkuDay(units=5, stock=50))
    assert evaluate(s, AS_OF, settings) == []


def test_low_stock_uses_7day_average(settings):
    s = series(lambda i: SkuDay(units=4, stock=5 if i == 0 else 100))
    alerts = evaluate(s, AS_OF, settings)
    assert rules_of(alerts) == {"low_stock"}
    assert alerts[0]["severity"] == "high"  # 5 / 4 = 1.25일치
    s2 = series(lambda i: SkuDay(units=4, stock=10 if i == 0 else 100))
    assert evaluate(s2, AS_OF, settings)[0]["severity"] == "medium"  # 2.5일치


def test_roas_drop_needs_enough_baseline_spend(settings):
    drop = series(lambda i: SkuDay(units=5, stock=100, spend=20000, ad_revenue=20000 if i < 3 else 100000))
    assert rules_of(evaluate(drop, AS_OF, settings)) == {"roas_drop"}
    tiny = series(lambda i: SkuDay(units=5, stock=100, spend=1000, ad_revenue=1000 if i < 3 else 5000))
    assert evaluate(tiny, AS_OF, settings) == []
