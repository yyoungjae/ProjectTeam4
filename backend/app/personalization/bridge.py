"""백엔드 ↔ 개인화 함수 연결부. 계산은 하지 않고, 저장·표시용으로 모양만 바꾼다."""

import math


def medians(profile: dict) -> dict:
    """개인화 기준에 있는 항목별 중앙값을 화면용으로 옮겨 담기만 한다."""
    return {
        name: item["median"]
        for name, item in profile.get("features", {}).items()
        if isinstance(item, dict) and item.get("median") is not None
    }


def to_jsonable(obj):
    """numpy 숫자를 파이썬 숫자로, NaN/inf 를 None 으로 바꿔 JSON 에 저장할 수 있게 한다."""
    if hasattr(obj, "item") and not isinstance(obj, (dict, list, tuple)):
        obj = obj.item()
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj
