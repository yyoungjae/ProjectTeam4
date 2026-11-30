export const getSessionId = (value) => value?.session_id ?? value?.id
export const getSetId = (value) => value?.set_id ?? value?.id
export const getSets = (value) => Array.isArray(value?.sets) ? value.sets : []
export const statusOf = (value) => String(value?.status ?? value?.analysis_status ?? '').toLowerCase()
export const isReady = (status) => ['completed', 'done', 'success', 'succeeded', 'finished', 'ready'].includes(status)
export const isFailed = (status) => ['failed', 'error', 'cancelled', 'canceled'].includes(status)
export const isSessionEnded = (session) => Boolean(session?.end_time ?? session?.ended_at) || statusOf(session) === 'completed'

export function sessionStart(session) {
  const time = session?.start_time
  // SQLite drops the timezone from the backend's UTC timestamps.
  if (time && !/(?:Z|[+-]\d{2}:\d{2})$/i.test(time)) return time + 'Z'
  return time ?? session?.started_at ?? session?.created_at
}

export function sessionStats(session) {
  const sets = getSets(session)
  const knownReps = sets.filter((set) => typeof set.rep_count === 'number')
  return {
    sets: session?.set_count ?? (sets.length || null),
    reps: session?.total_reps ?? (knownReps.length ? knownReps.reduce((sum, set) => sum + set.rep_count, 0) : null),
    duration: session?.duration_sec ?? session?.duration_seconds ?? null,
  }
}
