export function automaticSideScores(repetitions) {
  const rules = [
    ['몸통 기울기', 'trunk_lean_deg', (value) => Math.abs(value) <= 45, '수직 대비 45° 이내', '#e7b964'],
  ]
  return rules.map(([label, key, passes, threshold, color]) => {
    const values = repetitions.map((rep) => rep.side_view?.[key]).filter(Number.isFinite)
    const passed = values.filter(passes).length
    return { label, color, score: values.length ? Math.round(100 * passed / values.length) : null,
      note: `${threshold} · 측정 ${values.length}/${repetitions.length}회` }
  })
}

export function summarizeScores(items) {
  const available = items.filter(({ score }) => Number.isFinite(score))
  return available.length
    ? Math.round(available.reduce((sum, { score }) => sum + score, 0) / available.length)
    : null
}
export function depthGoalStatus(value, threshold, parallel) {
  if (!Number.isFinite(value)) return '측정 불가'
  if (parallel && Math.abs(value - threshold) <= 3) return '수평 경계'
  return value >= threshold ? '도달' : '미달'
}

export function describeSideAngles(repetitions, key) {
  const values = repetitions.map((rep) => rep.side_view?.[key]).filter(Number.isFinite).sort((a, b) => a - b)
  if (!values.length) return '측정 불가'
  const middle = Math.floor(values.length / 2)
  const center = values.length % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2
  return `중앙값 ${center.toFixed(1)}° (범위 ${values[0].toFixed(1)}°~${values.at(-1).toFixed(1)}°)`
}
