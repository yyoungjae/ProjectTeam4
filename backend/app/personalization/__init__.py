"""건우(2번) 개인화 알고리즘을 저장소의 'Personal Algorithm/' 폴더에서 그대로 불러온다.

백엔드는 분석·판정을 하지 않는다. 건우 코드는 복사하지 않고 import 만 한다.
폴더 이름에 공백이 있어서 import 문 대신 importlib 로 부른다. (대소문자 구분)
"""

import importlib

from app.core.team_code import use_repo_root

use_repo_root()
baseline = importlib.import_module("Personal Algorithm.baseline")
