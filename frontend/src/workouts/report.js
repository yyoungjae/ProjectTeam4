export const captureWarningMessage = '이번 영상의 움직임이 기준 영상과 많이 달라 자세를 비교하기 어려워요. 카메라 높이와 거리를 기준 영상과 비슷하게 맞추고, 몸 전체가 나오도록 옆에서 다시 찍어 주세요.'

export const baselineMetrics = [
  { key: 'range_of_motion', label: '동작 범위', unit: '°', digits: 1 },
  { key: 'duration_sec', label: '반복 시간', unit: '초', digits: 2 },
  { key: 'descent_duration_sec', label: '하강 시간', unit: '초', digits: 2 },
  { key: 'ascent_duration_sec', label: '상승 시간', unit: '초', digits: 2 },
  { key: 'mean_torso_angle', label: '평균 상체 기울기', unit: '°', digits: 1 },
  { key: 'bottom_torso_angle', label: '최저점 상체 기울기', unit: '°', digits: 1 },
  { key: 'min_knee_angle', label: '최저 무릎 각도', unit: '°', digits: 1 },
]

export function baselineMedians(features = {}) {
  return Object.fromEntries(
    Object.entries(features).map(([key, feature]) => [key, feature?.median])
      .filter(([, value]) => Number.isFinite(value)),
  )
}

export function compareWithBaseline(reps, values) {
  return baselineMetrics.map((metric) => ({
    ...metric,
    reference: values?.[metric.key],
    current: median(reps.map((rep) => rep[metric.key])),
  })).filter(({ reference, current }) => Number.isFinite(reference) && Number.isFinite(current))
}

export function median(values) {
  const sorted = values.filter(Number.isFinite).sort((left, right) => left - right)
  if (!sorted.length) return undefined
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

function readFeedback(feedback) {
  if (!Array.isArray(feedback)) return []
  return feedback.flatMap((item) => {
    if (typeof item === 'string' && item.trim()) return [{ title: item.trim(), message: '' }]
    if (item?.metric === 'recording_setup') return [{ title: captureWarningMessage, message: '', metric: item.metric }]
    const heading = item?.title ?? item?.observation ?? item?.status
    const body = item?.message ?? item?.suggestion
    const title = typeof heading === 'string' ? heading.trim() : ''
    const message = typeof body === 'string' ? body.trim() : ''
    return title || message ? [{ title: title || message, message: title ? message : '', metric: item?.metric }] : []
  })
}

export function firstFeedback(feedback) {
  return readFeedback(feedback)[0]
}

export function mostFrequentFeedback(sets) {
  const counts = new Map()

  for (const set of sets) {
    const items = readFeedback(set.feedback ?? set.result?.feedback ?? set.verdict?.feedback)
    const encountered = new Set()
    for (const item of items) {
      if (encountered.has(item.title)) continue
      encountered.add(item.title)

      const previous = counts.get(item.title)
      counts.set(item.title, {
        title: item.title,
        message: previous?.message || item.message,
        count: (previous?.count ?? 0) + 1,
      })
    }
  }

  return [...counts.values()].sort((left, right) => right.count - left.count)[0]
}
