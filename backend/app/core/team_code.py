"""팀원 코드(ml/, Personal Algorithm/)를 저장소 루트에서 그대로 불러오기 위한 경로 설정.

팀원 코드는 백엔드로 복사하지 않는다. 저장소 루트를 import 경로에 넣고 불러오기만 한다.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]  # backend/app/core → 저장소 루트


def use_repo_root() -> None:
    if str(REPO_ROOT) not in sys.path:
        sys.path.append(str(REPO_ROOT))
