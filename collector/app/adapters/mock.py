"""API 키 없이 돌려볼 수 있는 가상 쇼핑몰 데이터.

판매처별 원본(raw) 형태를 흉내 내고, 정산 차액·품절 광고 누수 같은 문제를 일부러 심어 둡니다.
심어 둔 문제 목록(anomalies)은 world.json에 함께 저장되어, 테스트에서 '전부 찾아냈는지' 확인합니다.
"""
from __future__ import annotations

import csv
import json
import math
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from ..money import won

CATEGORIES = {
    "top": ("TS", "반팔 티셔츠", (19900, 29900)),
    "bottom": ("PT", "와이드 팬츠", (39000, 59000)),
    "outer": ("OT", "경량 자켓", (89000, 159000)),
    "acc": ("AC", "캔버스 벨트", (15000, 25000)),
}
HERO_SKU = "TS-003"       # 열흘간 품절되는데 광고는 계속 나가는 주력 상품
LOW_SKU = "PT-002"        # 재고 부족 임박
ROAS_DROP_SKU = "OT-001"  # 최근 3일 ROAS 급락
AD_SKUS = [HERO_SKU, ROAS_DROP_SKU, "TS-001", "TS-005", "PT-001", "PT-004", "OT-003", "AC-002"]

NAVER_REASON = {"change_of_mind": "INTENT_CHANGED", "defect": "BROKEN", "wrong_item": "WRONG_DELIVERY"}
COUPANG_REASON = {"change_of_mind": "CHANGEMIND", "defect": "DEFECT", "wrong_item": "WRONGITEM"}

# 판매처가 실제로 적용하는 요율. 쿠팡 acc는 계약 변경으로 설정값(11.5%)보다 높게 떼 간다고 가정.
ACTUAL_COMMISSION = {"naver": {"default": 0.0563}, "coupang": {"default": 0.108, "acc": 0.12}}
ACC_RATE_BEFORE = 0.115  # 인상 전 요율 = config/rules.yaml 의 설정값
SHIP_RATE = {"naver": 0.0363, "coupang": 0.03}
SETTLE_LAG = {"naver": 1, "coupang": 7}
RETURN_FEE = 6000
SELLER_BORNE = {"defect", "wrong_item"}


def _poisson(rng: random.Random, lam: float) -> int:
    l, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= l:
            return k
        k += 1


def _iso(d: date, hour: int = 10) -> str:
    return datetime(d.year, d.month, d.day, hour, 0, 0).isoformat() + "+09:00"


def build_world(end: date, days: int = 40, seed: int = 42) -> dict:
    """end 전날까지 days일치 데이터를 생성. end는 '오늘'(파이프라인 실행일)."""
    rng = random.Random(seed)
    start = end - timedelta(days=days)
    last = end - timedelta(days=1)
    day_list = [start + timedelta(days=i) for i in range(days)]

    products = []
    for cat, (prefix, name, (lo, hi)) in CATEGORIES.items():
        for i in range(1, 6):
            price = rng.randrange(lo, hi + 1, 1000) - 100
            products.append({"sku": f"{prefix}-{i:03d}", "name": f"{name} {i}호",
                             "category": cat, "price": price})
    by_sku = {p["sku"]: p for p in products}

    # ---- 재고와 판매량 시뮬레이션
    stockout = (last - timedelta(days=9), last)  # 영웅 상품: 열흘째 품절 중(분석일까지 계속)
    inventory, sold = [], {}
    for p in products:
        lam = rng.uniform(1.5, 5.0) if p["sku"] != HERO_SKU else 6.0
        p["_lam"] = lam
        stock = int(lam * 25)
        for d in day_list:
            if p["sku"] == HERO_SKU and stockout[0] <= d <= stockout[1]:
                stock, units = 0, 0
            else:
                if p["sku"] == HERO_SKU and d == stockout[1] + timedelta(days=1):
                    stock = int(lam * 25)  # 재입고
                units = min(_poisson(rng, lam), stock)
                stock -= units
                if stock < lam * 6:
                    stock += int(lam * 20)  # 자동 재입고
            sold[(p["sku"], d)] = units
            inventory.append({"sku": p["sku"], "date": d.isoformat(), "available": stock})
    # 부족 임박 SKU: 마지막 날 재고를 평균 판매량의 1.2일치로 강제
    low_lam = by_sku[LOW_SKU]["_lam"]
    for row in inventory:
        if row["sku"] == LOW_SKU and row["date"] == last.isoformat():
            row["available"] = max(1, int(low_lam * 1.2))

    # ---- 주문·반품
    naver_orders, coupang_orders, naver_returns, coupang_returns = [], [], [], []
    truth = []  # 정산 계산용 내부 표현
    seq = {"naver": 2026_0000_0000, "coupang": 9_100_000_000}
    for d in day_list:
        for p in products:
            units = sold[(p["sku"], d)]
            while units > 0:
                qty = 2 if units >= 2 and rng.random() < 0.15 else 1
                units -= qty
                ch = "naver" if rng.random() < 0.6 else "coupang"
                seq[ch] += 1
                item_no = str(seq[ch])
                order_no = str(seq[ch] // 10 * 7)
                gross = p["price"] * qty
                coupon = rng.choice([1000, 2000, 3000]) if gross > 20000 and rng.random() < 0.2 else 0
                ship = 3000 if gross < 30000 else 0
                refund = None
                confirm = None
                if rng.random() < 0.08:
                    reason = rng.choices(["change_of_mind", "defect", "wrong_item"], [60, 25, 15])[0]
                    refund = {"reason": reason, "date": d + timedelta(days=rng.randint(5, 9))}
                    if refund["date"] > last:
                        refund = None
                if refund is None:
                    c = d + timedelta(days=rng.randint(3, 8))
                    confirm = c if c <= last else None
                status = "returned" if refund else ("confirmed" if confirm else "delivered")
                t = {"channel": ch, "item_no": item_no, "order_no": order_no, "sku": p["sku"],
                     "category": p["category"], "qty": qty, "price": p["price"], "coupon": coupon,
                     "ship": ship, "order_date": d, "confirm": confirm, "refund": refund}
                truth.append(t)
                if ch == "naver":
                    naver_orders.append({
                        "productOrderId": item_no, "orderId": order_no,
                        "sellerProductCode": p["sku"], "productName": p["name"], "quantity": qty,
                        "unitPrice": p["price"], "sellerBurdenDiscountAmount": coupon,
                        "deliveryFeeAmount": ship, "orderDate": _iso(d),
                        "decisionDate": _iso(confirm, 23) if confirm else None,
                        "productOrderStatus": {"returned": "RETURNED", "confirmed": "PURCHASE_DECIDED",
                                               "delivered": "DELIVERED"}[status]})
                    if refund:
                        naver_returns.append({
                            "productOrderId": item_no, "claimType": "RETURN",
                            "returnReason": NAVER_REASON[refund["reason"]],
                            "claimDeliveryFeeAmount": RETURN_FEE,
                            "claimRequestDate": _iso(refund["date"])})
                else:
                    coupang_orders.append({
                        "orderId": int(order_no), "orderItemId": int(item_no),
                        "externalVendorSkuCode": p["sku"], "vendorItemName": p["name"],
                        "shippingCount": qty, "salesPrice": p["price"], "sellerDiscountPrice": coupon,
                        "shippingPrice": ship, "orderedAt": d.isoformat() + "T11:00:00",
                        "confirmedAt": confirm.isoformat() + "T23:00:00" if confirm else None,
                        "status": {"returned": "RETURNED", "confirmed": "FINAL_DELIVERY",
                                   "delivered": "DELIVERING"}[status]})
                    if refund:
                        coupang_returns.append({
                            "orderItemId": int(item_no), "receiptType": "RETURN",
                            "reasonCode": COUPANG_REASON[refund["reason"]],
                            "returnShippingCharge": RETURN_FEE,
                            "createdAt": refund["date"].isoformat() + "T15:00:00"})

    # ---- 판매처 정산 (판매처 '실제' 규칙으로 계산 + 문제 주입)
    anomalies: list[dict] = []
    lines = []
    for t in truth:
        ch = t["channel"]
        base = t["confirm"] or (t["refund"]["date"] if t["refund"] else None)
        if base is None:
            continue
        sd = base + timedelta(days=SETTLE_LAG[ch])
        if sd > last:
            continue
        if t["refund"]:
            fee = RETURN_FEE if t["refund"]["reason"] in SELLER_BORNE else 0
            line = dict(gross=0, commission=0, coupon=0, shipping=0, other=fee)
        else:
            gross = t["price"] * t["qty"]
            rates = ACTUAL_COMMISSION[ch]
            rate = rates.get(t["category"], rates["default"])
            # 쿠팡 acc 요율 인상(11.5% → 12%)은 최근 2주 정산분부터 적용됐다고 가정
            raised = ch == "coupang" and t["category"] == "acc" and sd >= last - timedelta(days=14)
            if ch == "coupang" and t["category"] == "acc" and not raised:
                rate = ACC_RATE_BEFORE
            line = dict(gross=gross,
                        commission=won((gross - t["coupon"]) * rate),
                        coupon=t["coupon"],
                        shipping=t["ship"] - won(t["ship"] * SHIP_RATE[ch]),
                        other=0)
            if raised:
                anomalies.append({"type": "commission", "channel": ch, "item_no": t["item_no"]})
        lines.append({"t": t, "settle_date": sd, **line})

    used: set[str] = set()

    def pick(n, cond, rng_=rng):
        cands = [l for l in lines if l["t"]["item_no"] not in used and cond(l)]
        chosen = rng_.sample(cands, min(n, len(cands)))
        for c in chosen:
            used.add(c["t"]["item_no"])
        return chosen

    for l in pick(4, lambda l: l["t"]["channel"] == "coupang" and not l["t"]["refund"]
                  and l["t"]["coupon"] == 0 and l["t"]["category"] != "acc"):
        l["coupon"] = 2000  # 판매처는 판매자 부담 쿠폰으로 처리, 우리 원장은 판매처 부담으로 기록
        anomalies.append({"type": "coupon", "channel": "coupang", "item_no": l["t"]["item_no"]})
    for l in pick(3, lambda l: l["t"]["channel"] == "coupang" and l["t"]["refund"]
                  and l["t"]["refund"]["reason"] == "change_of_mind"):
        l["other"] = RETURN_FEE  # 고객 부담 반품인데 회수비가 판매자에게 차감됨
        anomalies.append({"type": "return_fee", "channel": "coupang", "item_no": l["t"]["item_no"]})
    for l in pick(3, lambda l: l["t"]["channel"] == "naver" and not l["t"]["refund"] and l["t"]["ship"] > 0):
        l["shipping"] = 0  # 배송비 정산 누락
        anomalies.append({"type": "shipping", "channel": "naver", "item_no": l["t"]["item_no"]})
    missing = pick(3, lambda l: l["t"]["channel"] == "naver" and not l["t"]["refund"]
                   and l["settle_date"] <= last - timedelta(days=5))
    for l in missing:
        anomalies.append({"type": "missing", "channel": "naver", "item_no": l["t"]["item_no"]})
    missing_ids = {l["t"]["item_no"] for l in missing}

    naver_settle, coupang_settle, deposit_totals = [], [], {}
    for l in lines:
        t = l["t"]
        if t["item_no"] in missing_ids:
            continue
        net = l["gross"] - l["commission"] - l["coupon"] + l["shipping"] - l["other"]
        key = (t["channel"], l["settle_date"])
        deposit_totals[key] = deposit_totals.get(key, 0) + net
        if t["channel"] == "naver":
            naver_settle.append({
                "productOrderId": t["item_no"], "settleDate": l["settle_date"].isoformat(),
                "saleAmount": l["gross"], "commissionAmount": l["commission"],
                "sellerDiscountAmount": l["coupon"], "deliveryFeeSettleAmount": l["shipping"],
                "etcDeductAmount": l["other"], "settleAmount": net})
        else:
            coupang_settle.append({
                "orderItemId": int(t["item_no"]), "recognitionDate": l["settle_date"].isoformat(),
                "saleAmount": l["gross"], "serviceFee": l["commission"], "sellerDiscount": l["coupon"],
                "deliveryFeeSettle": l["shipping"], "deductAmount": l["other"], "settlementAmount": net})

    # ---- 통장 입금 (문제 주입: 쿠팡 1회 15만 원 덜 들어옴, 네이버 1회 입금 누락)
    bank = []
    keys = sorted(deposit_totals)
    coupang_days = [k for k in keys if k[0] == "coupang" and k[1] <= last - timedelta(days=3)]
    naver_days = [k for k in keys if k[0] == "naver" and k[1] <= last - timedelta(days=3)]
    short_key = rng.choice(coupang_days)
    missing_key = rng.choice(naver_days)
    anomalies.append({"type": "deposit_short", "channel": "coupang", "date": short_key[1].isoformat(),
                      "amount": 150000})
    anomalies.append({"type": "deposit_missing", "channel": "naver", "date": missing_key[1].isoformat()})
    for k in keys:
        if k == missing_key:
            continue
        amt = deposit_totals[k] - (150000 if k == short_key else 0)
        bank.append({"거래일자": k[1].isoformat(),
                     "입금자명": "네이버파이낸셜(주)" if k[0] == "naver" else "쿠팡(주)",
                     "입금액": amt, "적요": "정산대금"})

    # ---- 광고 (판매처별 SKU 일일 리포트)
    ads = []
    for sku in AD_SKUS:
        p = by_sku[sku]
        base_roas = 9.0 if sku == HERO_SKU else 5.0 if sku == ROAS_DROP_SKU else rng.uniform(3, 6)
        base_spend = 40000 if sku == HERO_SKU else rng.randrange(15000, 35000, 1000)
        for d in day_list:
            for ch, share in (("naver", 0.55), ("coupang", 0.45)):
                spend = won(base_spend * share * rng.uniform(0.85, 1.15))
                roas = base_roas * rng.uniform(0.85, 1.15)
                if sku == HERO_SKU and stockout[0] <= d <= stockout[1]:
                    spend, roas = won(spend * 0.6), 0.0  # 품절인데 광고는 계속 나감
                if sku == ROAS_DROP_SKU and d > last - timedelta(days=3):
                    roas = base_roas * 0.3
                revenue = won(spend * roas)
                ads.append({"날짜": d.isoformat(), "매체": "네이버" if ch == "naver" else "쿠팡",
                            "상품코드": sku, "광고비": spend, "클릭수": int(spend / rng.uniform(250, 450)),
                            "전환수": round(revenue / p["price"], 2), "전환매출액": revenue})
    anomalies += [
        {"type": "stockout_ad_leak", "sku": HERO_SKU, "from": stockout[0].isoformat(),
         "to": stockout[1].isoformat()},
        {"type": "low_stock", "sku": LOW_SKU},
        {"type": "roas_drop", "sku": ROAS_DROP_SKU},
    ]

    for p in products:
        p.pop("_lam", None)
    return {
        "generated_for": end.isoformat(), "start": start.isoformat(), "last": last.isoformat(),
        "products": products, "inventory": inventory,
        "naver": {"orders": naver_orders, "returns": naver_returns, "settlements": naver_settle},
        "coupang": {"orders": coupang_orders, "returns": coupang_returns, "settlements": coupang_settle},
        "bank": bank, "ads": ads, "anomalies": anomalies,
    }


def write_world(world: dict, data_dir: Path) -> Path:
    """world.json과, 사람이 업로드했을 법한 광고/통장 CSV를 inbox에 씁니다."""
    mock_dir = data_dir / "mock"
    mock_dir.mkdir(parents=True, exist_ok=True)
    path = mock_dir / "world.json"
    path.write_text(json.dumps(world, ensure_ascii=False), encoding="utf-8")
    end = world["generated_for"]
    for sub, rows in (("ads", world["ads"]), ("bank", world["bank"])):
        d = data_dir / "inbox" / sub
        d.mkdir(parents=True, exist_ok=True)
        with open(d / f"{sub}_{end}.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    return path


def _in(d: str | None, start: date, end: date) -> bool:
    return d is not None and start.isoformat() <= d[:10] <= end.isoformat()


class MockChannel:
    DATE_FIELD = {
        "naver": {"orders": "orderDate", "returns": "claimRequestDate", "settlements": "settleDate"},
        "coupang": {"orders": "orderedAt", "returns": "createdAt", "settlements": "recognitionDate"},
    }

    def __init__(self, channel: str, world: dict):
        self.channel = channel
        self.world = world

    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        field = self.DATE_FIELD[self.channel][kind]
        return [r for r in self.world[self.channel][kind] if _in(r[field], start, end)]


class MockInternal:
    def __init__(self, world: dict):
        self.world = world

    def fetch(self, kind: str, start: date, end: date) -> list[dict]:
        if kind == "products":
            return self.world["products"]
        return [r for r in self.world["inventory"] if _in(r["date"], start, end)]


def load_world(data_dir: Path) -> dict:
    path = data_dir / "mock" / "world.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} 가 없습니다. 먼저 `python -m app.cli seed` 를 실행하세요.")
    return json.loads(path.read_text(encoding="utf-8"))
