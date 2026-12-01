import csv
import shutil
import sys
import tempfile
from pathlib import Path

import cv2
import mediapipe as mp


BASE_DIR = Path(__file__).resolve().parent.parent.parent
VIDEO_NAME = sys.argv[1] if len(sys.argv) > 1 else "squat_test"

MODEL_PATH = BASE_DIR / "models" / "pose_landmarker_lite.task"
VIDEO_PATH = BASE_DIR / "videos" / "input" / f"{VIDEO_NAME}.mp4"
OUTPUT_CSV = BASE_DIR / "results" / f"{VIDEO_NAME}_landmarks.csv"
OUTPUT_VIDEO = BASE_DIR / "videos" / "output" / f"{VIDEO_NAME}_result.mp4"

BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode


def get_runtime_model_path():
    """MediaPipe가 읽을 수 있는 모델 경로를 반환한다.

    Windows MediaPipe 실행 파일은 한글 경로의 모델 파일을 열지 못하는
    경우가 있어, 그때만 임시 영문 경로에 사본을 만들어 사용한다.
    원본 모델 파일은 수정하지 않는다.
    """
    if str(MODEL_PATH).isascii():
        return MODEL_PATH

    cache_dir = Path(tempfile.gettempdir()) / "squat_analysis_models"
    runtime_path = cache_dir / MODEL_PATH.name
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        if (
            not runtime_path.exists()
            or runtime_path.stat().st_size != MODEL_PATH.stat().st_size
        ):
            shutil.copy2(MODEL_PATH, runtime_path)
    except OSError as error:
        print("MediaPipe용 임시 모델 파일을 준비할 수 없습니다.")
        print(error)
        return None
    return runtime_path


def main():
    if not MODEL_PATH.is_file():
        print("PoseLandmarker 모델 파일을 찾을 수 없습니다.")
        print("모델 위치:", MODEL_PATH)
        return 1

    if not VIDEO_PATH.is_file():
        print("입력 영상을 찾을 수 없습니다.")
        print("영상 위치:", VIDEO_PATH)
        return 1

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    runtime_model_path = get_runtime_model_path()
    if runtime_model_path is None:
        return 1

    options = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(runtime_model_path)),
        running_mode=RunningMode.VIDEO,
        num_poses=1,
    )

    cap = cv2.VideoCapture(str(VIDEO_PATH))
    writer = None
    try:
        if not cap.isOpened():
            print("영상을 열 수 없습니다.")
            return 1

        fps = cap.get(cv2.CAP_PROP_FPS)
        first_ok, first_frame = cap.read()
        if not first_ok:
            print("영상의 첫 프레임을 읽을 수 없습니다.")
            return 1
        height, width = first_frame.shape[:2]
        if fps <= 0:
            fps = 30.0
        if width <= 0 or height <= 0:
            print("영상 해상도를 읽을 수 없습니다.")
            return 1

        writer = cv2.VideoWriter(
            str(OUTPUT_VIDEO), cv2.VideoWriter_fourcc(*"mp4v"), fps,
            (width, height),
        )
        if not writer.isOpened():
            print("결과 영상을 만들 수 없습니다.")
            print("출력 위치:", OUTPUT_VIDEO)
            return 1

        frame_index = 0
        detected_frames = 0
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as file:
            csv_writer = csv.writer(file)
            csv_writer.writerow([
                "frame", "timestamp_ms", "landmark_id", "x", "y", "z",
                "visibility", "presence", "width", "height",
            ])

            with PoseLandmarker.create_from_options(options) as landmarker:
                while True:
                    if frame_index == 0:
                        success, frame = True, first_frame
                    else:
                        success, frame = cap.read()
                    if not success:
                        break
                    if frame.shape[:2] != (height, width):
                        raise ValueError("영상 중간에 프레임 크기가 변경되었습니다.")

                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    mp_image = mp.Image(
                        image_format=mp.ImageFormat.SRGB,
                        data=rgb_frame,
                    )
                    timestamp_ms = int(frame_index * 1000 / fps)
                    result = landmarker.detect_for_video(mp_image, timestamp_ms)

                    if result.pose_landmarks:
                        detected_frames += 1
                        for landmark_id, landmark in enumerate(
                            result.pose_landmarks[0]
                        ):
                            csv_writer.writerow([
                                frame_index, timestamp_ms, landmark_id,
                                landmark.x, landmark.y, landmark.z,
                                landmark.visibility, landmark.presence,
                                width, height,
                            ])
                            x = int(landmark.x * width)
                            y = int(landmark.y * height)
                            if 0 <= x < width and 0 <= y < height:
                                cv2.circle(frame, (x, y), 4, (0, 255, 0), -1)
                    else:
                        csv_writer.writerow([
                            frame_index, timestamp_ms, -1, "", "", "", "", "",
                            width, height,
                        ])

                    writer.write(frame)
                    frame_index += 1
                    if frame_index % 30 == 0:
                        print(f"{frame_index} 프레임 처리 완료")
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    print("\n분석 완료!")
    print("전체 프레임:", frame_index)
    print("관절 인식 프레임:", detected_frames)
    print("CSV 저장 위치:", OUTPUT_CSV)
    print("결과 영상 위치:", OUTPUT_VIDEO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
