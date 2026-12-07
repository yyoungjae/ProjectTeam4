"""요청이 서버에 도착한 시각을 남기는 미들웨어.

FastAPI 는 업로드 영상(본문)을 다 받은 뒤에 API 함수를 부른다. 그래서 함수 안에서 시간을 재면
"업로드가 끝난 시각"이 된다. 미들웨어는 요청 헤더가 도착하자마자(= 업로드가 시작될 때) 실행되므로
여기서 시각을 남겨 두면 업로드에 걸린 시간까지 휴식 시간에 넣을 수 있다.
"""

from datetime import datetime, timezone


class RequestStartedAtMiddleware:
    """request.state.started_at 에 요청이 도착한 시각(UTC)을 넣는다."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            scope.setdefault("state", {})["started_at"] = datetime.now(timezone.utc)
        await self.app(scope, receive, send)
