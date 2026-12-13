"""판매처마다 다른 필드명·상태값·사유 코드를 하나의 표준 형태로 바꿉니다."""
from __future__ import annotations

from datetime import date

from .adapters.files import ADS_HEADERS, BANK_HEADERS, map_headers, to_int


def d(s: str | None) -> date | None:
    return date.fromisoformat(s[:10]) if s else None


ORDER_STATUS = {
    "naver": {"PAYED": "paid", "DELIVERING": "delivered", "DELIVERED": "delivered",
              "PURCHASE_DECIDED": "confirmed", "RETURNED": "returned", "CANCELED": "returned"},
    "coupang": {"ACCEPT": "paid", "INSTRUCT": "paid", "DEPARTURE": "delivered", "DELIVERING": "delivered",
                "FINAL_DELIVERY": "confirmed", "RETURNED": "returned"},
}
RETURN_REASON = {
    "naver": {"INTENT_CHANGED": "change_of_mind", "COLOR_AND_SIZE": "change_of_mind",
              "BROKEN": "defect", "PRODUCT_UNSATISFIED": "defect",
              "WRONG_DELIVERY": "wrong_item", "WRONG_OPTION": "wrong_item"},
    "coupang": {"CHANGEMIND": "change_of_mind", "DEFECT": "defect", "WRONGITEM": "wrong_item"},
}


def orders(channel: str, raw: list[dict]) -> list[dict]:
    out = []
    for r in raw:
        if channel == "naver":
            out.append({"channel": channel, "order_no": str(r["orderId"]), "item_no": str(r["productOrderId"]),
                        "sku": r["sellerProductCode"], "qty": int(r["quantity"]),
                        "unit_price": int(r["unitPrice"]),
                        "seller_coupon": int(r.get("sellerBurdenDiscountAmount") or 0),
                        "shipping_fee": int(r.get("deliveryFeeAmount") or 0),
                        "order_date": d(r["orderDate"]), "confirm_date": d(r.get("decisionDate")),
                        "status": ORDER_STATUS[channel].get(r["productOrderStatus"], "paid")})
        else:
            out.append({"channel": channel, "order_no": str(r["orderId"]), "item_no": str(r["orderItemId"]),
                        "sku": r["externalVendorSkuCode"], "qty": int(r["shippingCount"]),
                        "unit_price": int(r["salesPrice"]),
                        "seller_coupon": int(r.get("sellerDiscountPrice") or 0),
                        "shipping_fee": int(r.get("shippingPrice") or 0),
                        "order_date": d(r["orderedAt"]), "confirm_date": d(r.get("confirmedAt")),
                        "status": ORDER_STATUS[channel].get(r["status"], "paid")})
    return out


def returns(channel: str, raw: list[dict]) -> list[dict]:
    out = []
    for r in raw:
        if channel == "naver":
            code, fee, when, item = (r["returnReason"], r.get("claimDeliveryFeeAmount"),
                                     r["claimRequestDate"], r["productOrderId"])
        else:
            code, fee, when, item = (r["reasonCode"], r.get("returnShippingCharge"),
                                     r["createdAt"], r["orderItemId"])
        out.append({"channel": channel, "item_no": str(item),
                     "reason": RETURN_REASON[channel].get(code, "other"), "raw_reason": code,
                     "return_fee": int(fee or 0), "refund_date": d(when)})
    return out


def settlements(channel: str, raw: list[dict]) -> list[dict]:
    out = []
    for r in raw:
        if channel == "naver":
            row = dict(item_no=r["productOrderId"], settle_date=r["settleDate"], gross=r["saleAmount"],
                       commission=r["commissionAmount"], coupon=r["sellerDiscountAmount"],
                       shipping=r["deliveryFeeSettleAmount"], other_deduct=r["etcDeductAmount"],
                       net=r["settleAmount"])
        else:
            row = dict(item_no=r["orderItemId"], settle_date=r["recognitionDate"], gross=r["saleAmount"],
                       commission=r["serviceFee"], coupon=r["sellerDiscount"], shipping=r["deliveryFeeSettle"],
                       other_deduct=r["deductAmount"], net=r["settlementAmount"])
        row = {k: (int(v) if k not in ("item_no", "settle_date") else v) for k, v in row.items()}
        row.update(channel=channel, item_no=str(row["item_no"]), settle_date=d(row["settle_date"]))
        out.append(row)
    return out


CHANNEL_ALIASES = {"네이버": "naver", "naver": "naver", "스마트스토어": "naver", "쿠팡": "coupang", "coupang": "coupang"}


def channel_of(text: str, keywords: dict[str, str]) -> str | None:
    for ch, kw in keywords.items():
        if kw in str(text):
            return ch
    return CHANNEL_ALIASES.get(str(text).strip().lower()) or CHANNEL_ALIASES.get(str(text).strip())


def ads(rows: list[dict]) -> list[dict]:
    out = []
    for raw in rows:
        r = map_headers(raw, ADS_HEADERS)
        ch = channel_of(r["channel"], {})
        if ch is None:
            raise ValueError(f"알 수 없는 매체: {r['channel']}")
        out.append({"channel": ch, "sku": str(r["sku"]).strip(), "ad_date": d(str(r["date"])),
                    "spend": to_int(r["spend"]), "clicks": to_int(r.get("clicks")),
                    "conversions": to_int(r["conversions"]), "revenue": to_int(r["revenue"])})
    return out


def bank(rows: list[dict], keywords: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """통장 내역 → 판매처 입금. 판매처로 못 알아본 줄은 따로 돌려줍니다."""
    out, unknown = {}, []
    for raw in rows:
        r = map_headers(raw, BANK_HEADERS)
        ch = channel_of(r["payer"], keywords)
        if ch is None:
            unknown.append(raw)
            continue
        key = (ch, d(str(r["date"])))
        prev = out.get(key)
        amount = to_int(r["amount"]) + (prev["amount"] if prev else 0)
        out[key] = {"channel": ch, "deposit_date": key[1], "amount": amount, "memo": r.get("memo")}
    return list(out.values()), unknown


def inventory(raw: list[dict]) -> list[dict]:
    return [{"sku": r["sku"], "snap_date": d(r["date"]), "available": int(r["available"])} for r in raw]
