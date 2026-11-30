export const VIDEO_LIMIT_MB = 300
export const VIDEO_EXTENSIONS = ['.mp4', '.mov', '.webm', '.mkv']
export const VIDEO_FORMAT_LABEL = VIDEO_EXTENSIONS.map((extension) => extension.slice(1).toUpperCase()).join('·')
export const MAX_TARGET_REPS = 100

export const effortLabels = ['매우 쉬움', '쉬움', '가벼움', '약간 힘듦', '보통', '조금 힘듦', '힘듦', '꽤 힘듦', '매우 힘듦', '한계']
export const stages = ['영상 업로드 완료', '관절 위치 확인', '반복별 자세 분석', '휴식 시간 계산']
