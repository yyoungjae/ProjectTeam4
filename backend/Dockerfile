# 백엔드 이미지. 저장소 루트에서 빌드한다 (docker-compose.yml 의 context: .)
# 팀원 코드(ml/, personalization/)를 저장소와 같은 배치로 함께 넣는다.
FROM python:3.13-slim

# opencv·mediapipe 가 필요로 하는 시스템 라이브러리
#  - libegl1, libgles2: mediapipe(libmediapipe.so)가 EGL/GLES 를 씀
#  - libgl1, libglib2.0-0, libsm6, libxext6: opencv
#  - libportaudio2: sounddevice(mediapipe 의존성)
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libgl1 libegl1 libgles2 libglib2.0-0 libsm6 libxext6 libportaudio2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 라이브러리 설치를 먼저 해 두면, 코드만 바뀔 때는 이 단계를 다시 안 돌린다
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# MediaPipe 모델 (git 에 없음). 영상 분석 코드(ml/)가 저장소 루트의 models/ 에서 찾는다
ADD https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task models/pose_landmarker_lite.task

COPY backend backend
COPY ml ml
COPY personalization personalization

WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
