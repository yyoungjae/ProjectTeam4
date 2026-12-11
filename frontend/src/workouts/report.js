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

export function improvementPoints(reps, posture, goalStatus) {
  const points = []
  const middle = Math.ceil(posture.length / 2)
  const firstHalf = posture.slice(0, middle).map((rep) => rep.knee_flexion_deg).filter(Number.isFinite)
  const secondHalf = posture.slice(middle).map((rep) => rep.knee_flexion_deg).filter(Number.isFinite)
  const firstMedian = median(firstHalf)
  const depthDifference = firstMedian - median(secondHalf)

  if (firstHalf.length >= 2 && secondHalf.length >= 2 && depthDifference >= 3) {
    const shallowReps = posture.slice(middle).filter((rep) =>
      Number.isFinite(rep.knee_flexion_deg) && rep.knee_flexion_deg <= firstMedian - 3)
    points.push({
      icon: '↘', metric: 'depth', repIds: shallowReps.map((rep) => rep.rep_id),
      text: '세트 후반으로 갈수록 초반보다 얕게 앉았어요. 다음 세트에서는 마지막까지 비슷한 깊이를 유지해 보세요.',
    })
  } else {
    const missed = posture.filter((rep) => goalStatus(rep) === '미달')
    if (missed.length) {
      points.push({
        icon: '↘', metric: 'depth', repIds: missed.map((rep) => rep.rep_id),
        text: '몇몇 반복에서 목표 깊이까지 내려가지 못했어요. 내려갈 때 목표 깊이에 닿았는지 확인하고 올라와 보세요.',
      })
    }
  }

  const last = reps.at(-1)
  const earlier = reps.slice(0, -1).map((rep) => rep.ascent_duration_sec)
    .filter((seconds) => Number.isFinite(seconds) && seconds > 0)
  if (earlier.length >= 3 && last?.ascent_duration_sec - median(earlier) >= 0.3) {
    points.push({
      icon: '◷', metric: 'ascent', repIds: [last.rep_index].filter((id) => id != null),
      text: '마지막 반복에서 앞선 반복보다 천천히 일어났어요. 같은 속도가 목표였다면 마지막까지 일정한 리듬으로 올라와 보세요.',
    })
  }

  const wobble = posture.filter((rep) => rep.side_view?.trunk_stability?.status === 'review')
  if (wobble.length) {
    points.push({
      icon: '∿', metric: 'trunk', repIds: wobble.map((rep) => rep.rep_id),
      text: '몸통이 앞뒤로 흔들린 것으로 보이는 구간이 있어요. 가장 낮은 지점에서 일어나는 동작을 부드럽게 이어가 보세요.',
    })
  }
  return points
}
