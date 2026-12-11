import { ApiError, normalizeBaseUrl } from '../core/http.js'
import { DEFAULT_TARGET_REPS, MAX_RPE, MAX_TARGET_REPS, VIDEO_EXTENSIONS, VIDEO_FORMAT_LABEL, VIDEO_LIMIT_MB } from './constants.js'

function pathId(id) {
  if (id === null || id === undefined || String(id).trim() === '') {
    throw new ApiError('요청할 항목의 ID를 확인해 주세요.', { code: 'MISSING_ID' })
  }

  return encodeURIComponent(String(id))
}

export function validateVideo(video) {
  if (typeof File === 'undefined' || !(video instanceof File) || video.size === 0) {
    throw new ApiError('업로드할 영상 파일을 선택해 주세요.', { status: 400, code: 'VIDEO_REQUIRED' })
  }

  if (!VIDEO_EXTENSIONS.some((extension) => video.name.toLowerCase().endsWith(extension))) {
    throw new ApiError(`${VIDEO_FORMAT_LABEL} 영상을 선택해 주세요.`, { status: 400, code: 'INVALID_VIDEO' })
  }

  if (video.size > VIDEO_LIMIT_MB * 1024 * 1024) {
    throw new ApiError(`영상은 ${VIDEO_LIMIT_MB}MB 이하로 올려주세요.`, { status: 413, code: 'VIDEO_TOO_LARGE' })
  }
}

function createSetFormData({ video, rpe, target_reps = DEFAULT_TARGET_REPS, depth_goal_deg, parallel_goal, practice_focus } = {}) {
  validateVideo(video)
  const numericRpe = Number(rpe)
  if (!Number.isInteger(numericRpe) || numericRpe < 1 || numericRpe > MAX_RPE) {
    throw new ApiError('체감 피로도를 다시 선택해 주세요.', { status: 400, code: 'INVALID_RPE' })
  }
  const targetReps = Number(target_reps)
  if (!Number.isInteger(targetReps) || targetReps < 1 || targetReps > MAX_TARGET_REPS) {
    throw new ApiError(`목표 횟수는 1~${MAX_TARGET_REPS}회 중에서 선택해 주세요.`, { status: 400, code: 'INVALID_TARGET_REPS' })
  }

  const formData = new FormData()
  formData.append('video', video)
  formData.append('rpe', String(numericRpe))

  formData.append('target_reps', String(targetReps))
  if (depth_goal_deg != null) formData.append('depth_goal_deg', String(depth_goal_deg))
  if (parallel_goal) formData.append('parallel_goal', 'true')
  if (practice_focus) formData.append('practice_focus', practice_focus)
  return formData
}

export async function getSetUploadCapabilities(signal, baseUrl = import.meta.env?.VITE_API_BASE_URL) {
  const unsupported = { depthGoal: false, practiceFocus: false }
  const schemaUrl = normalizeBaseUrl(baseUrl).replace(/\/api$/, '') + '/openapi.json'
  try {
    const response = await fetch(schemaUrl, { signal })
    if (!response.ok) return unsupported
    const schema = await response.json()
    const body = schema.paths?.['/api/sessions/{session_id}/sets']?.post?.requestBody
      ?.content?.['multipart/form-data']?.schema
    const refName = body?.$ref?.split('/').at(-1)
    const properties = body?.properties ?? schema.components?.schemas?.[refName]?.properties
    return {
      depthGoal: Boolean(properties?.depth_goal_deg && properties?.parallel_goal),
      practiceFocus: Boolean(properties?.practice_focus),
    }
  } catch {
    return unsupported
  }
}

export function createWorkoutApi(request) {
  return {
    currentSession: (signal) => request('/sessions/current', { signal }),
    baseline: (signal) => request('/baseline', { signal }),
    usePresetBaseline: (signal) => request('/baseline', { method: 'POST', body: { source: 'preset' }, signal }),
    createBaseline: (body, signal) => request('/baseline', { method: 'POST', body, signal }),
    sessions: ({ signal } = {}) => request('/sessions', { signal }),
    createSession: (payload, signal) => request('/sessions', { method: 'POST', body: payload, signal }),
    session: (id, signal) => request('/sessions/' + pathId(id), { signal }),
    uploadSet: (id, payload, signal) => request('/sessions/' + pathId(id) + '/sets', {
      method: 'POST',
      body: createSetFormData(payload),
      signal,
    }),
    setStatus: (id, signal) => request('/sets/' + pathId(id) + '/status', { signal }),
    setResult: (id, signal) => request('/sets/' + pathId(id), { signal }),
    correctionFrame: (id, repId, signal) => request(
      '/sets/' + pathId(id) + '/correction-frame/' + pathId(repId), { signal, image: true },
    ),
    endSession: (id, signal) => request('/sessions/' + pathId(id) + '/end', { method: 'PATCH', signal }),
  }
}
