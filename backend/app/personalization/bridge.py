"""백엔드 ↔ 건우 함수 연결부. 형식만 바꾸고 계산은 하지 않는다.

- 건우 함수는 CSV 경로만 받으므로, 렙 목록(dict)을 임시 CSV 로 써서 넘기고 끝나면 지운다.
- 건우 결과를 JSON 으로 저장할 수 있게 숫자 모양만 바꾼다 (numpy → 파이썬 숫자, NaN → None).
"""

import math
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pandas as pd

from app.core.team_code import REPO_ROOT
from app.personalization import baseline

# 기본 기준: 건우 README 예시처럼 이 샘플로 build_baseline 을 부른 결과를 쓴다.
# 건우님이 default_profile() 을 주면 preset_profile() 안을 그 호출로 바꾼다.
PRESET_CSV = REPO_ROOT / "ml" / "handoff_to_roleB" / "squat_test_02_combined_features.csv"


@contextmanager
def reps_csv(reps: list[dict]) -> Iterator[Path]:
    """렙 목록을 임시 CSV 로 써 두고, with 블록이 끝나면 지운다."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "reps.csv"
        pd.DataFrame(reps).to_csv(path, index=False)
        yield path


def build_profile_from_reps(reps: list[dict]) -> dict:
    """내 세트의 렙 목록으로 건우 build_baseline 을 부른다. 쓸 렙이 없으면 ValueError."""
    with reps_csv(reps) as path:
        return baseline.build_baseline([path])


def preset_profile() -> dict:
    return baseline.build_baseline([PRESET_CSV])


def medians(profile: dict) -> dict:
    """건우 기준에 있는 항목별 중앙값을 화면용으로 옮겨 담기만 한다."""
    return {
        name: item["median"]
        for name, item in profile.get("features", {}).items()
        if item.get("median") is not None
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
