import csv
import sys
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


def extract_landmarks(video_path, output_csv, *, output_video=None, verbose=False):
    video_path, output_csv = Path(video_path), Path(output_csv)
    output_video = Path(output_video) if output_video is not None else None
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"PoseLandmarker 모델 파일이 없습니다: {MODEL_PATH}")
    if not video_path.is_file():
        raise FileNotFoundError(f"입력 영상 파일이 없습니다: {video_path}")

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    if output_video is not None:
        output_video.parent.mkdir(parents=True, exist_ok=True)

    # Windows MediaPipe는 비 ASCII 모델 경로 대신 메모리 버퍼를 사용한다.
    model_options = (
        BaseOptions(model_asset_path=str(MODEL_PATH))
        if str(MODEL_PATH).isascii()
        else BaseOptions(model_asset_buffer=MODEL_PATH.read_bytes())
    )
    options = PoseLandmarkerOptions(
        base_options=model_options,
        running_mode=RunningMode.VIDEO,
        num_poses=1,
    )

    cap = cv2.VideoCapture(str(video_path))
    writer = None
    try:
        if not cap.isOpened():
            raise ValueError("영상을 열 수 없습니다.")

        fps = cap.get(cv2.CAP_PROP_FPS)
        first_ok, first_frame = cap.read()
        if not first_ok:
            raise ValueError("영상의 첫 프레임을 읽을 수 없습니다.")
        height, width = first_frame.shape[:2]
        if fps <= 0:
            fps = 30.0
        if width <= 0 or height <= 0:
            raise ValueError("영상 해상도를 읽을 수 없습니다.")

        if output_video is not None:
            writer = cv2.VideoWriter(
                str(output_video), cv2.VideoWriter_fourcc(*"mp4v"), fps,
                (width, height),
            )
            if not writer.isOpened():
                raise ValueError(f"결과 영상을 만들 수 없습니다: {output_video}")

        frame_index = 0
        detected_frames = 0
        with output_csv.open("w", newline="", encoding="utf-8-sig") as file:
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
                            if writer is not None:
                                x = int(landmark.x * width)
                                y = int(landmark.y * height)
                                if 0 <= x < width and 0 <= y < height:
                                    cv2.circle(frame, (x, y), 4, (0, 255, 0), -1)
                    else:
                        csv_writer.writerow([
                            frame_index, timestamp_ms, -1, "", "", "", "", "",
                            width, height,
                        ])

                    if writer is not None:
                        writer.write(frame)
                    frame_index += 1
                    if verbose and frame_index % 30 == 0:
                        print(f"{frame_index} 프레임 처리 완료")
    finally:
        cap.release()
        if writer is not None:
            writer.release()

    return frame_index, detected_frames


def main():
    try:
        frame_index, detected_frames = extract_landmarks(
            VIDEO_PATH, OUTPUT_CSV, output_video=OUTPUT_VIDEO, verbose=True
        )
    except (OSError, ValueError) as error:
        print(error)
        return 1
    print("\n분석 완료!")
    print("전체 프레임:", frame_index)
    print("관절 인식 프레임:", detected_frames)
    print("CSV 저장 위치:", OUTPUT_CSV)
    print("결과 영상 위치:", OUTPUT_VIDEO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
