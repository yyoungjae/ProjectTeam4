"""[1번 담당] 영상 → rep별 측정값. ml/video_analyzer.py 의 analyze 를 그대로 부른다.

백엔드는 분석하지 않는다. 영상 경로를 넘기고 돌려받은 dict 를 그대로 저장한다.
MediaPipe 는 무거워서 실제로 분석할 때만 불러온다 (서버 시작·테스트를 가볍게).
실패하면 영상 분석 코드가 예외에 error_code 를 달아 던지고, process_set 이 그대로 저장한다.
"""

from app.core.team_code import use_repo_root


def analyze(video_path: str) -> dict:
    use_repo_root()
    from ml.video_analyzer import analyze as analyze_video  # 영상 분석 함수

    return analyze_video(video_path)


def depth_comparison(analysis: dict) -> dict:
    use_repo_root()
    from ml.src.depth_correction import build_depth_correction

    goal = analysis.get("depth_goal_deg")
    return build_depth_correction(
        analysis,
        parallel_goal=analysis.get("parallel_goal") is True or goal is None,
        depth_goal_deg=goal,
    )
