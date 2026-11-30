export function compareWithBaseline(reps, baseline) {
  if (baseline?.values) {
    return [
      ['min_knee_angle', '최저 무릎 각도', '°', 1],
      ['bottom_torso_angle', '최저점 상체 각도', '°', 1],
      ['range_of_motion', '동작 범위', '°', 1],
      ['duration_sec', '반복 시간', '초', 2],
    ].map(([key, label, unit, digits]) => ({
      label, unit, digits,
      current: median(reps.map((rep) => rep[key]).filter(Number.isFinite)),
      reference: baseline.values[key],
    })).filter(({ current, reference }) => Number.isFinite(current) && Number.isFinite(reference))
  }
  const values = baseline?.values ?? baseline
  const kneeAngles = reps.map((rep) => rep.min_knee_angle).filter(Number.isFinite)
  const thighAngles = reps.map((rep) => rep.min_thigh_angle).filter(Number.isFinite)
  const times = reps.map((rep) => rep.duration_sec).filter(Number.isFinite)
  const meanTime = times.length ? times.reduce((sum, value) => sum + value, 0) / times.length : undefined

  return [
    {
      label: '최저 무릎 각도', unit: '°', digits: 1,
      current: kneeAngles.length ? Math.min(...kneeAngles) : undefined,
      reference: values?.min_knee_angle,
    },
    {
      label: '최저 허벅지 각도', unit: '°', digits: 1,
      current: thighAngles.length ? Math.min(...thighAngles) : undefined,
      reference: values?.min_thigh_angle,
    },
    {
      label: '평균 반복 시간', unit: '초', digits: 2,
      current: meanTime, reference: values?.duration_sec,
    },
  ].filter(({ current, reference }) => Number.isFinite(current) && Number.isFinite(reference))
}

export function compareWithPersonalization(reps, report) {
  const metrics = [
    { key: 'range_of_motion', label: '동작 범위', unit: '°', digits: 1 },
    { key: 'duration_sec', label: '반복 시간', unit: '초', digits: 2 },
    { key: 'ascent_duration_sec', label: '상승 시간', unit: '초', digits: 2 },
    { key: 'bottom_torso_angle', label: '최저점 상체 각도', unit: '°', digits: 1 },
  ]

  return metrics.map((metric) => ({
    ...metric,
    reference: report.baseline.features[metric.key]?.median,
    current: median(reps.map((rep) => rep[metric.key]).filter(Number.isFinite)),
  })).filter(({ reference, current }) => Number.isFinite(reference) && Number.isFinite(current))
}

function median(values) {
  if (!values.length) return undefined
  const sorted = [...values].sort((left, right) => left - right)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

function readFeedback(feedback) {
  if (!Array.isArray(feedback)) return []
  return feedback.flatMap((item) => {
    if (typeof item === 'string' && item.trim()) return [{ title: item.trim(), message: '' }]
    const title = typeof item?.title === 'string' ? item.title.trim() : ''
    const message = typeof item?.message === 'string' ? item.message.trim() : ''
    return title || message ? [{ title: title || message, message: title ? message : '' }] : []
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
