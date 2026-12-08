export const VIDEO_LIMIT_MB = 300
export const VIDEO_EXTENSIONS = ['.mp4', '.mov', '.webm', '.mkv']
export const VIDEO_FORMAT_LABEL = VIDEO_EXTENSIONS.map((extension) => extension.slice(1).toUpperCase()).join('·')
// The upload API still requires target_reps. Analysis counts the repetitions in the video.
export const DEFAULT_TARGET_REPS = 15
export const MAX_TARGET_REPS = 100
export const MAX_RPE = 10

// The input uses five levels. The analysis API still expects RPE on a 1–10 scale.
export const effortLevels = [
  { label: '아주 쉬움', rpe: 1 },
  { label: '쉬움', rpe: 3 },
  { label: '보통', rpe: 6 },
  { label: '힘듦', rpe: 8 },
  { label: '아주 힘듦', rpe: 10 },
]
export const DEFAULT_RPE = effortLevels[2].rpe
