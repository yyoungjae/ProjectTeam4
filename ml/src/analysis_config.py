# 기본 분석 및 개인 맞춤형 분석 설정 관리

# 기본 분석 모드에서 사용하는 공통 임계값
DEFAULT_CONFIG = {
    "mode": "default",

    # 최저점 도달 기준
    "bottom_angle": 110,

    # 각도 데이터 노이즈 완화
    "smoothing_window": 5,
    "max_missing_frames": 15,
    "min_attempt_excursion": 20
}


def get_default_config():
    """
    기본 분석 모드 설정을 반환한다.
    원본 설정값이 외부에서 변경되지 않도록 복사해서 반환한다.
    """
    return DEFAULT_CONFIG.copy()
