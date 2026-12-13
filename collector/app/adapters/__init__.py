from __future__ import annotations

from ..config import Settings
from .mock import MockChannel, MockInternal, load_world


def build_sources(settings: Settings):
    """설정(source)에 따라 판매처 어댑터와 사내 데이터 소스를 만듭니다."""
    if settings.rules.get("source", "mock") == "mock":
        world = load_world(settings.data_dir)
        return [MockChannel("naver", world), MockChannel("coupang", world)], MockInternal(world)
    from .coupang import CoupangWing
    from .naver import NaverCommerce
    # 사내 상품/재고 시스템 연동은 회사마다 달라 여기서는 mock 으로 둡니다.
    return [NaverCommerce(), CoupangWing()], MockInternal(load_world(settings.data_dir))
