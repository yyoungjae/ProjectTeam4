import { listFrom } from '../core/response.js'

export function normalizeSetResult(detail, receivedAt = Date.now()) {
  const result = { ...detail.result, ...detail }
  const { analysis, recommendation, verdict, rest_remaining_sec: remainingRestSeconds } = result
  const personalization = result.personalization_report ?? recommendation?.personalization_report
  const measurements = listFrom(analysis?.reps ?? result.reps ?? result.rep_details, 'reps')
  const scoredReps = listFrom(personalization?.rep_scores, 'rep_scores')
  const scoresById = new Map(scoredReps.filter((rep) => rep?.rep_id != null)
    .map((rep) => [String(rep.rep_id), rep]))
  const reps = (measurements.length ? measurements : scoredReps)
    .filter((rep) => rep && typeof rep === 'object')
    .map((rep) => {
      const repIndex = rep.rep_id ?? rep.rep_index ?? rep.rep_no
      const score = scoresById.get(String(repIndex))
      return {
        ...rep,
        rep_index: repIndex,
        duration_sec: rep.duration_sec ?? durationFromTimestamps(rep),
        quality_status: score?.quality_status ?? rep.quality_status,
        performance_change_score: score ? score.performance_change_score : rep.performance_change_score,
      }
    })
  const postureFeedback = personalization?.feedback?.posture_feedback
  const feedback = postureFeedback?.length ? postureFeedback : result.feedback ?? verdict?.feedback

  return {
    ...result,
    reps,
    personalization_report: personalization,
    feedback: Array.isArray(feedback) ? feedback.filter(Boolean) : [],
    rep_count: result.rep_count ?? analysis?.rep_count,
    recommended_rest_seconds: result.recommended_rest_seconds ?? result.rest_sec ?? recommendation?.rest_sec
      ?? personalization?.rest_recommendation?.recommended_rest_sec
      ?? personalization?.feedback?.rest_feedback?.recommended_rest_sec ?? null,
    rest_deadline_ms: Number.isFinite(remainingRestSeconds) && remainingRestSeconds >= 0
      ? receivedAt + remainingRestSeconds * 1000
      : null,
    next_target_reps: result.next_target_reps ?? recommendation?.next_target_reps,
  }
}

function durationFromTimestamps({ start_t, end_t }) {
  if (!Number.isFinite(start_t) || !Number.isFinite(end_t) || end_t < start_t) return undefined
  return end_t - start_t
}
