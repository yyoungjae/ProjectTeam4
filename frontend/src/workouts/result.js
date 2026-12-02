import { listFrom } from '../core/response.js'

export function normalizeSetResult(detail) {
  const result = { ...detail.result, ...detail }
  const { analysis, recommendation, verdict } = result
  const personalization = result.personalization_report ?? recommendation?.personalization_report
  const rawReps = analysis?.reps ?? result.reps ?? result.rep_details
  const reps = listFrom(rawReps, 'reps')
    .filter((rep) => rep && typeof rep === 'object')
    .map((rep) => ({
      ...rep,
      rep_index: rep.rep_id ?? rep.rep_index ?? rep.rep_no,
      duration_sec: rep.duration_sec ?? durationFromTimestamps(rep),
    }))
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
    next_target_reps: result.next_target_reps ?? recommendation?.next_target_reps,
  }
}

function durationFromTimestamps({ start_t, end_t }) {
  if (!Number.isFinite(start_t) || !Number.isFinite(end_t) || end_t < start_t) return undefined
  return end_t - start_t
}
