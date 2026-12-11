import { ApiError } from './core/http.js'
import { baselineMedians, baselineMetrics, median } from './workouts/report.js'
import sampleDepthComparison from './workouts/sampleDepthComparison.json'
import sampleSetResult from './workouts/sampleSetResult.json'

const analysisDuration = 1500
const sampleChangeScores = [12, 18, 24]

function setStatus({ uploadedAt }, now) {
  const elapsed = now - uploadedAt
  if (elapsed >= analysisDuration) return 'completed'
  return elapsed < 500 ? 'queued' : 'processing'
}

function describeSession(session) {
  const now = Date.now()
  const sets = session.sets.map((entry) => {
    const { set_id, set_no, rep_count, change_score, personalization_report } = entry.result
    return { set_id, set_no, rep_count, change_score, baseline_profile: personalization_report.baseline_profile, status: setStatus(entry, now) }
  })
  const completed = sets.filter((set) => set.status === 'completed')
  const scored = completed.filter((set) => Number.isFinite(set.change_score))
  return {
    session_id: session.id,
    started_at: new Date(session.startedAt).toISOString(),
    ended_at: session.endedAt == null ? null : new Date(session.endedAt).toISOString(),
    duration_seconds: Math.floor(((session.endedAt ?? now) - session.startedAt) / 1000),
    set_count: completed.length,
    total_reps: completed.reduce((sum, set) => sum + set.rep_count, 0),
    avg_change_score: scored.length
      ? scored.reduce((sum, set) => sum + set.change_score, 0) / scored.length
      : null,
    sets,
  }
}

export function createDemoApi() {
  const sessions = new Map()
  const sets = new Map()
  let nextId = 1
  let activeSession = null
  let profile = { nickname: '폼핏 사용자', delete_video_after_analysis: true }
  let baseline = {
    source: 'preset',
    values: baselineMedians(sampleSetResult.personalization_report.baseline.features),
    created_at: new Date().toISOString(),
  }

  function makeSession(startedAt) {
    const session = { id: `demo-${nextId++}`, startedAt, endedAt: null, sets: [] }
    sessions.set(session.id, session)
    return session
  }

  function addSet(session, { rpe, depth_goal_deg, parallel_goal = true }, uploadedAt) {
    const index = session.sets.length
    const reps = sampleSetResult.reps.map((rep, repIndex) => {
      if (session !== activeSession || index % 2 !== 0 || repIndex < 6) return rep
      const torso = 48 + (repIndex - 6) * 3
      return { ...rep, bottom_torso_angle: torso, max_torso_angle: torso + 2 }
    })
    const samplePosture = reps.map((rep, repIndex) => ({
      rep_id: rep.rep_id,
      knee_flexion_deg: 180 - rep.min_knee_angle,
      side_view: {
        trunk_lean_deg: rep.bottom_torso_angle,
        ...(session === activeSession && {
          thigh_below_horizontal_deg: index % 2 === 1 && repIndex >= 6 ? (repIndex === 8 ? -12 : -7) : 6,
        }),
      },
    }))
    let comparison
    if (session === activeSession) {
      if (index % 2 === 0) comparison = sampleDepthComparison.upper
      else if (parallel_goal || depth_goal_deg == null) comparison = sampleDepthComparison.depth
      else comparison = { status: 'unavailable' }
    }
    const setId = `${session.id}-set-${index + 1}`
    const report = sampleSetResult.personalization_report
    const reference = baseline.source === 'preset' ? report.baseline : {
      baseline_reps: sampleSetResult.reps.length,
      features: Object.fromEntries(Object.entries(baseline.values).map(([key, value]) => [key, { median: value }])),
    }
    const entry = {
      uploadedAt,
      result: {
        ...sampleSetResult,
        reps,
        set_id: setId,
        set_no: index + 1,
        set_number: index + 1,
        rpe,
        created_at: new Date(uploadedAt).toISOString(),
        change_score: baseline.source === 'preset' ? null : sampleChangeScores[index % sampleChangeScores.length],
        analysis: { basic_posture: samplePosture, depth_goal_deg, parallel_goal, depth_correction: comparison },
        personalization_report: { ...report, baseline: reference, baseline_profile: baseline.source === 'preset' ? 'default_profile' : 'user_profile' },
      },
    }
    session.sets.push(entry)
    sets.set(setId, entry)
    return entry
  }

  function completedSet(id) {
    const entry = sets.get(id)
    if (!entry || setStatus(entry, Date.now()) !== 'completed') {
      throw new ApiError('분석이 끝난 세트를 찾을 수 없어요.', { status: 404, code: 'SET_NOT_FOUND' })
    }
    return entry.result
  }

  const day = 24 * 60 * 60 * 1000
  for (const daysAgo of [4, 2]) {
    const startedAt = Date.now() - daysAgo * day
    const session = makeSession(startedAt)
    for (let index = 1; index <= (daysAgo === 4 ? 3 : 2); index++) {
      addSet(session, {}, startedAt + index * 120_000)
    }
    session.endedAt = startedAt + 8 * 60_000
  }

  return {
    async currentSession() {
      return activeSession ? describeSession(activeSession) : null
    },

    async sessions() {
      return Array.from(sessions.values()).filter((session) => session.endedAt != null)
        .reverse().map(describeSession)
    },

    async createSession() {
      activeSession ??= makeSession(Date.now())
      return describeSession(activeSession)
    },

    async session(id) {
      const session = sessions.get(id)
      if (!session) throw new ApiError('운동 기록을 찾을 수 없어요.', { status: 404, code: 'SESSION_NOT_FOUND' })
      return describeSession(session)
    },

    async uploadSet(id, payload) {
      if (!activeSession || activeSession.id !== id ||
          activeSession.sets.some((entry) => setStatus(entry, Date.now()) !== 'completed')) {
        throw new ApiError('진행 중인 운동 상태를 확인해 주세요.', { status: 409, code: 'SESSION_UNAVAILABLE' })
      }
      const { result } = addSet(activeSession, payload, Date.now())
      return { set_id: result.set_id, set_no: result.set_no }
    },

    async setStatus(id) {
      const entry = sets.get(id)
      if (!entry) throw new ApiError('세트를 찾을 수 없어요.', { status: 404, code: 'SET_NOT_FOUND' })
      return { status: setStatus(entry, Date.now()) }
    },

    async setResult(id) {
      return completedSet(id)
    },

    async endSession(id) {
      if (activeSession?.id !== id) {
        throw new ApiError('이미 종료된 운동이에요.', { status: 409, code: 'SESSION_ALREADY_ENDED' })
      }
      const summary = describeSession(activeSession)
      if (summary.set_count !== summary.sets.length) {
        throw new ApiError('세트 분석이 끝난 뒤 운동을 종료해 주세요.', { status: 409, code: 'SET_PROCESSING' })
      }
      activeSession.endedAt = Date.now()
      const completed = describeSession(activeSession)
      activeSession = null
      return completed
    },

    async me() {
      return profile
    },

    async updateMe(values) {
      profile = { ...profile, ...values }
      return profile
    },

    async baseline() {
      return baseline
    },

    async createBaseline({ set_id }) {
      const result = completedSet(set_id)
      const values = Object.fromEntries(baselineMetrics.map(({ key }) => [
        key, median(result.reps.map((rep) => rep[key])),
      ]))
      baseline = { set_id, values, source: 'video', created_at: new Date().toISOString() }
      return baseline
    },
  }
}
