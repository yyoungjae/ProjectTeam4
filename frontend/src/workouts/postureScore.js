export const TRUNK_LEAN_LIMIT_DEG = 45

export function automaticSideScores(repetitions) {
  const leans = repetitions.map((rep) => rep.side_view?.trunk_lean_deg).filter(Number.isFinite)
  const trunkPassed = leans.filter((value) => Math.abs(value) <= TRUNK_LEAN_LIMIT_DEG).length
  const stability = repetitions.map((rep) => rep.side_view?.trunk_stability?.status)
    .filter((status) => status === 'review' || status === 'not_observed')
  const rate = (passed, measured) => measured ? 100 * passed / measured : null
  const components = [
    { score: rate(trunkPassed, leans.length), passed: trunkPassed, measured: leans.length },
    { score: rate(stability.filter((status) => status === 'not_observed').length, stability.length) },
  ]
  return [{ label: '상체 자세', score: summarizeScores(components), components,
    partial: components.some(({ score }) => score === null) }]
}

export function selectPostureCorrection(repetitions, depthScore) {
  const [{ components: [torso] }] = automaticSideScores(repetitions)
  const torsoScore = torso.score === null ? null : Math.round(torso.score)
  const needsTorso = torsoScore !== null && torsoScore < 100
  const needsDepth = depthScore !== null && depthScore < 100
  if (needsTorso && (!needsDepth || torsoScore <= depthScore)) return 'torso'
  return needsDepth ? 'depth' : null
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
