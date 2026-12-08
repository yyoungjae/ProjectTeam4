export function automaticSideScores(repetitions) {
  const leans = repetitions.map((rep) => rep.side_view?.trunk_lean_deg).filter(Number.isFinite)
  const stability = repetitions.map((rep) => rep.side_view?.trunk_stability?.status)
    .filter((status) => status === 'review' || status === 'not_observed')
  const rate = (passed, measured) => measured ? 100 * passed / measured : null
  const components = [
    { label: '최저점 몸통 기울기', score: rate(leans.filter((value) => Math.abs(value) <= 45).length, leans.length),
      note: `수직 대비 45° 이내 · 측정 ${leans.length}/${repetitions.length}회` },
    { label: '상체 안정성 (시험 기준)', score: rate(stability.filter((status) => status === 'not_observed').length, stability.length),
      note: `교정 후보 ${stability.filter((status) => status === 'review').length}회 · 판독 ${stability.length}/${repetitions.length}회` },
  ]
  return [{ label: '상체 자세', color: '#e7b964', score: summarizeScores(components), components,
    partial: components.some(({ score }) => score === null),
    note: '측정 가능한 상체 세부 항목을 같은 비중으로 반영해요.' }]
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
