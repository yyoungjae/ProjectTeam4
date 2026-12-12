import { useEffect, useMemo, useRef, useState } from 'react'
import { createApi } from './api.js'
import { createDemoApi } from './demoApi.js'
import { fromField, listFrom, unwrap } from './core/response.js'
import AuthScreen from './auth/AuthScreen.jsx'
import BaselineSetupScreen from './auth/BaselineSetupScreen.jsx'
import formFitLogo from './auth/FormFit.svg'
import HomeScreen from './workouts/HomeScreen.jsx'
import SetInputScreen from './workouts/SetInputScreen.jsx'
import AnalysisScreen from './workouts/AnalysisScreen.jsx'
import SetResultScreen from './workouts/SetResultScreen.jsx'
import WorkoutSummaryScreen from './workouts/WorkoutSummaryScreen.jsx'
import WorkoutHistoryScreen from './workouts/WorkoutHistoryScreen.jsx'
import ProfileScreen from './users/ProfileScreen.jsx'
import { getSetUploadCapabilities, validateVideo } from './workouts/api.js'
import { DEFAULT_RPE, effortLevels } from './workouts/constants.js'
import { normalizeSetResult } from './workouts/result.js'
import { getSessionId, getSetId, getSets, isFailed, isReady, isSessionEnded, statusOf } from './workouts/session.js'
import './App.css'

const tokenKey = 'formfit-access-token'
const calibrationSessionKey = 'formfit-calibration-session'
const calibrationRecordKey = (id) => `formfit-baseline-only-session:${id}`
const isBaselineOnlySession = (session) => localStorage.getItem(calibrationRecordKey(getSessionId(session))) === '1'
const isCompletedWorkout = (session) => isSessionEnded(session) && !isBaselineOnlySession(session)
const noSquatRepsMessage = '완료된 스쿼트 동작을 찾지 못했어요. 선 자세부터 다시 일어설 때까지 전부 보이게 촬영해 주세요.'
const analysisErrorMessages = {
  VIDEO_UNREADABLE: '영상을 읽을 수 없어요. 재생되는 영상으로 다시 올려 주세요.',
  PERSON_NOT_DETECTED: '영상에서 사람을 찾지 못했어요. 전신이 보이는 측면 영상으로 다시 올려 주세요.',
  NO_REPS_DETECTED: noSquatRepsMessage,
  POSE_NOT_VISIBLE: '어깨부터 발목까지 안정적으로 보이는 측면 영상을 다시 올려 주세요.',
  NO_SQUAT_REPS: noSquatRepsMessage,
  ANALYZER_UNAVAILABLE: '서버의 자세 분석 모델을 불러오지 못했어요. 서버 설정을 확인해 주세요.',
  ANALYSIS_FAILED: '서버에서 영상 분석을 마치지 못했어요. 잠시 후 다시 시도해 주세요.',
}
const settingsIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round">
    <path d="M9.8 2.5h4.4l.7 3 1.6.9 2.9-1 2.2 3.8-2.2 2v1.6l2.2 2-2.2 3.8-2.9-1-1.6.9-.7 3H9.8l-.7-3-1.6-.9-2.9 1-2.2-3.8 2.2-2v-1.6l-2.2-2 2.2-3.8 2.9 1 1.6-.9z" />
    <circle cx="12" cy="12" r="3.1" />
  </svg>
)
const tabs = [
  ['home', '⌂', '홈'],
  ['history', '▥', '기록'],
  ['profile', settingsIcon, '설정'],
]

function App() {
  const [token, setToken] = useState(() => sessionStorage.getItem(tokenKey))
  const [screen, setScreen] = useState(token ? 'home' : 'login')
  const [demoApi, setDemoApi] = useState(null)
  const [pending, setPending] = useState(false)
  const [loading, setLoading] = useState(false)
  const [actionError, setActionError] = useState('')
  const [pageError, setPageError] = useState('')
  const [reload, setReload] = useState(0)
  const [credentials, setCredentials] = useState({ nickname: '', email: '', password: '' })
  const [active, setActive] = useState(null)
  const [history, setHistory] = useState([])
  const [profile, setProfile] = useState(null)
  const [baseline, setBaseline] = useState(null)
  const [calibrating, setCalibrating] = useState(false)
  const [editingProfile, setEditingProfile] = useState(false)
  const [nickname, setNickname] = useState('')
  const [showGuide, setShowGuide] = useState(false)
  const [video, setVideo] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [videoState, setVideoState] = useState('empty')
  const [videoError, setVideoError] = useState('')
  const [practiceFocus, setPracticeFocus] = useState('depth')
  const [practiceFocusAvailable, setPracticeFocusAvailable] = useState(false)
  const [depthGoal, setDepthGoal] = useState('parallel')
  const [depthGoalAvailable, setDepthGoalAvailable] = useState(false)
  const [effort, setEffort] = useState(null)
  const [setNumber, setSetNumber] = useState(1)
  const [setId, setSetId] = useState(null)
  const [analysisStep, setAnalysisStep] = useState(0)
  const [analysisError, setAnalysisError] = useState('')
  const [pollRetry, setPollRetry] = useState(0)
  const [result, setResult] = useState(null)
  const [summary, setSummary] = useState(null)
  const [summaryOrigin, setSummaryOrigin] = useState('home')
  const main = useRef(null)
  const fileInput = useRef(null)
  const api = useMemo(() => demoApi ?? createApi({ token }), [demoApi, token])
  const demo = demoApi !== null
  const showPracticeFocus = practiceFocusAvailable && !demo && !calibrating && setNumber > 1

  function go(next) {
    setActionError('')
    setPageError('')
    setAnalysisError('')
    setEditingProfile(false)
    setShowGuide(false)
    setScreen(next)
  }

  function logout() {
    sessionStorage.removeItem(tokenKey)
    sessionStorage.removeItem(calibrationSessionKey)
    setToken(null)
    setDemoApi(null)
    setCredentials({ nickname: '', email: '', password: '' })
    setActive(null)
    setHistory([])
    setProfile(null)
    setBaseline(null)
    setCalibrating(false)
    setDepthGoalAvailable(false)
    setPracticeFocusAvailable(false)
    setSummary(null)
    setResult(null)
    setSetId(null)
    setLoading(false)
    clearSetInputs()
    go('login')
  }

  function enterDemo() {
    setDemoApi(createDemoApi())
    setDepthGoal('parallel')
    setDepthGoalAvailable(true)
    go('home')
  }

  useEffect(() => {
    if (screen !== 'login' && screen !== 'signup') main.current?.focus()
    window.scrollTo(0, 0)
  }, [screen])

  useEffect(() => {
    if (!token) return
    const controller = new AbortController()
    getSetUploadCapabilities(controller.signal).then(({ depthGoal, practiceFocus }) => {
      if (controller.signal.aborted) return
      setDepthGoalAvailable(depthGoal)
      setPracticeFocusAvailable(practiceFocus)
    })
    return () => controller.abort()
  }, [token])

  async function perform(callback, fallback) {
    if (pending) return
    setPending(true)
    setActionError('')
    try {
      await callback()
    } catch (error) {
      if (token && error.status === 401) {
        logout()
        setActionError('로그인 세션이 만료됐어요. 다시 로그인해 주세요.')
      } else {
        setActionError(error.message || fallback)
      }
    } finally {
      setPending(false)
    }
  }

  useEffect(() => {
    if ((!token && !demo) || !['home', 'history', 'profile'].includes(screen)) return

    const controller = new AbortController()
    const { signal } = controller
    const optional = (request) => request.catch((error) => {
      if ([404, 405, 501].includes(error.status)) return null
      throw error
    })

    async function loadPage() {
      setLoading(true)
      setPageError('')
      const requests = {
        home: () => [
          optional(api.currentSession(signal)),
          api.baseline(signal),
          api.sessions({ signal }),
        ],
        history: () => [api.sessions({ signal })],
        profile: () => [api.me(signal)],
      }
      const replies = await Promise.allSettled(requests[screen]())
      if (signal.aborted) return
      if (replies.some((item) => item.status === 'rejected' && item.reason.status === 401)) {
        logout()
        setActionError('로그인 세션이 만료됐어요. 다시 로그인해 주세요.')
        return
      }

      const value = (index) => unwrap(replies[index]?.value)
      if (screen === 'home') {
        setActive(fromField(value(0), 'session') ?? null)
        setBaseline(fromField(value(1), 'baseline') ?? null)
        setHistory(listFrom(value(2), 'sessions').filter(isCompletedWorkout))
      } else if (screen === 'history') {
        setHistory(listFrom(value(0), 'sessions').filter(isCompletedWorkout))
      } else {
        setProfile(fromField(value(0), 'user') ?? null)
      }
      const failed = replies.find((item) => item.status === 'rejected')
      if (failed) setPageError(failed.reason.message || '데이터를 불러오지 못했어요.')
      setLoading(false)
    }

    loadPage()
    return () => controller.abort()
  }, [api, demo, token, screen, reload])

  useEffect(() => {
    if (previewUrl) return () => URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  useEffect(() => {
    if (screen !== 'analyzing' || setId == null) return

    const controller = new AbortController()
    const timeout = window.setTimeout(() => {
      controller.abort()
      setAnalysisError('분석이 오래 걸리고 있어요...')
    }, 120_000)
    let timer

    async function poll() {
      try {
        const data = unwrap(await api.setStatus(setId, controller.signal))
        if (controller.signal.aborted) return
        const status = statusOf(data)
        if (isFailed(status)) {
          window.clearTimeout(timeout)
          setAnalysisError(data?.message ?? data?.error?.message ?? analysisErrorMessages[data?.error_code] ?? '영상을 분석하지 못했어요. 전신이 보이는 측면 영상으로 다시 시도해 주세요.')
          return
        }

        if (isReady(status)) {
          const response = unwrap(await api.setResult(setId, controller.signal))
          const resultReceivedAt = Date.now()
          if (controller.signal.aborted) return
          const analysis = fromField(response, 'result')
          if (!analysis || typeof analysis !== 'object' || Array.isArray(analysis)) throw new Error('서버에서 분석 결과를 받지 못했어요.')
          let savedBaseline = fromField(unwrap(await api.baseline(controller.signal)), 'baseline') ?? null
          let baselineNotice = ''
          if (calibrating && String(savedBaseline?.set_id) !== String(setId)) {
            try {
              savedBaseline = unwrap(await api.createBaseline({ set_id: setId }, controller.signal))
            } catch (error) {
              if (error.code !== 'BASELINE_SET_REQUIRED') throw error
              baselineNotice = '기준으로 쓸 동작을 영상에서 충분히 찾지 못했어요. 몸 전체가 보이도록 옆에서 다시 찍어 주세요.'
            }
          }
          if (controller.signal.aborted) return
          setBaseline(savedBaseline)
          if (calibrating && String(savedBaseline?.set_id) === String(setId)) {
            sessionStorage.removeItem(calibrationSessionKey)
          }
          setResult(normalizeSetResult({
            ...response,
            result: analysis,
            baseline_registration: calibrating,
            baseline_notice: baselineNotice,
            set_id: getSetId(analysis) ?? getSetId(response) ?? setId,
            set_number: response?.set_no ?? response?.set_number ?? analysis.set_no ?? analysis.set_number ?? setNumber,
          }, resultReceivedAt))
          if (calibrating) setCalibrating(false)
          setScreen('result')
          return
        }

        setAnalysisStep(status === 'queued' || status === 'pending' ? 0 : 1)
        timer = window.setTimeout(poll, demo ? 600 : 2000)
      } catch (error) {
        if (controller.signal.aborted) return
        window.clearTimeout(timeout)
        if (error.status === 401) {
          logout()
          setActionError('로그인 세션이 만료됐어요. 다시 로그인해 주세요.')
          return
        }
        setAnalysisError(error.message || '분석 상태를 불러오지 못했어요.')
      }
    }

    poll()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
      window.clearTimeout(timeout)
    }
  }, [api, calibrating, demo, pollRetry, screen, setId, setNumber])

  function clearSetInputs() {
    setVideo(null)
    setPreviewUrl('')
    setVideoState('empty')
    setVideoError('')
    setEffort(null)
    if (fileInput.current) fileInput.current.value = ''
  }

  function enterSet(number) {
    clearSetInputs()
    if (number === 1) setPracticeFocus('depth')
    setSetNumber(number)
    go('input')
  }

  function handleVideoChange(event) {
    const file = event.target.files[0]
    setVideo(null)
    setPreviewUrl('')
    setVideoState('empty')
    setVideoError('')
    if (!file) return
    try {
      validateVideo(file)
    } catch (error) {
      setVideoError(error.message)
      event.target.value = ''
      return
    }
    setVideo(file)
    setPreviewUrl(URL.createObjectURL(file))
    setVideoState('ready')
  }

  function handleAuth(event) {
    event.preventDefault()
    perform(async () => {
      const login = { email: credentials.email.trim(), password: credentials.password }
      let data
      if (screen === 'signup') {
        data = unwrap(await api.signup({ ...login, nickname: credentials.nickname.trim() }))
      }
      if (!data?.access_token) data = unwrap(await api.login(login))
      if (!data?.access_token) throw new Error('로그인 응답에 access_token이 없어요.')
      sessionStorage.setItem(tokenKey, data.access_token)
      setToken(data.access_token)
      setCredentials({ nickname: '', email: '', password: '' })
      go(screen === 'signup' ? 'baseline-setup' : 'home')
    }, screen === 'signup' ? '회원가입에 실패했어요.' : '로그인에 실패했어요.')
  }

  function choosePresetBaseline() {
    perform(async () => {
      await api.usePresetBaseline()
      sessionStorage.removeItem(calibrationSessionKey)
      setCalibrating(false)
      go('home')
    }, '기본 기준을 저장하지 못했어요.')
  }

  function chooseVideoBaseline() {
    setCalibrating(true)
    enterSet(1)
  }

  async function createWorkoutSession() {
    const response = unwrap(await api.createSession())
    const session = response?.session ?? response
    if (getSessionId(session) == null) throw new Error('운동 시작 응답에 세션 ID가 없어요.')
    setActive(session)
    return session
  }

  async function returnFromBaseline() {
    if (isBaselineOnlySession(active) && !isSessionEnded(active)) {
      try {
        await api.endSession(getSessionId(active))
      } catch (error) {
        if (error.code !== 'SESSION_ALREADY_ENDED') throw error
      }
    }
    sessionStorage.removeItem(calibrationSessionKey)
    setCalibrating(false)
    setActive(null)
    setResult(null)
    setSetId(null)
    clearSetInputs()
    go('home')
    if (screen === 'home') setReload((value) => value + 1)
  }

  function startWorkout() {
    perform(async () => {
      const id = getSessionId(active)
      if (id == null || isSessionEnded(active)) {
        await createWorkoutSession()
        setCalibrating(false)
        setResult(null)
        setDepthGoal('parallel')
        enterSet(1)
        return
      }
      const response = unwrap(await api.session(id))
      const details = response?.session ?? response ?? active
      const sets = getSets(details)
      const latest = sets.at(-1)
      setActive({ ...active, ...details, session_id: id })
      setResult(null)
      const baselineOnly = isBaselineOnlySession(details)
      const calibrationSession = baselineOnly || sessionStorage.getItem(calibrationSessionKey) === String(id)
      const latestIsBaseline = baseline?.set_id != null && String(getSetId(latest)) === String(baseline.set_id)
      if (latestIsBaseline && baselineOnly) {
        await returnFromBaseline()
        return
      }
      if (latestIsBaseline) {
        sessionStorage.removeItem(calibrationSessionKey)
        setCalibrating(false)
        enterSet((latest.set_no ?? latest.set_number ?? sets.length) + 1)
        return
      }
      setCalibrating(calibrationSession)
      if (latest && getSetId(latest) != null && !isFailed(statusOf(latest))) {
        setSetNumber(latest.set_no ?? latest.set_number ?? sets.length)
        setSetId(getSetId(latest))
        setAnalysisStep(0)
        go('analyzing')
      } else {
        enterSet((latest?.set_no ?? latest?.set_number ?? sets.length) + 1)
      }
    }, '운동을 시작하지 못했어요.')
  }

  function handleAnalyze(event) {
    event.preventDefault()
    const rpe = calibrating ? DEFAULT_RPE : effortLevels[effort - 1]?.rpe
    if (rpe == null || !canAnalyzeVideo) return
    const goal = depthGoalAvailable && !calibrating ? depthGoal : ''
    analyzeSet({ video, rpe, parallel_goal: goal === 'parallel',
      practice_focus: showPracticeFocus ? practiceFocus : undefined,
      depth_goal_deg: goal && goal !== 'parallel' ? Number(goal) : undefined })
  }

  function analyzeSet(payload) {
    perform(async () => {
      const needsCalibrationSession = calibrating && getSessionId(active) == null
      const session = needsCalibrationSession ? await createWorkoutSession() : active
      if (needsCalibrationSession) localStorage.setItem(calibrationRecordKey(getSessionId(session)), '1')
      if (calibrating) sessionStorage.setItem(calibrationSessionKey, String(getSessionId(session)))
      const response = unwrap(await api.uploadSet(getSessionId(session), payload))
      const data = response?.set ?? response
      if (getSetId(data) == null) throw new Error('업로드 응답에 세트 ID가 없어요.')
      setSetNumber(data.set_no ?? data.set_number ?? setNumber)
      setSetId(getSetId(data))
      setAnalysisStep(0)
      go('analyzing')
    }, '영상을 올리지 못했어요.')
  }

  function endWorkout() {
    perform(async () => {
      const id = getSessionId(active)
      if (!isSessionEnded(active)) {
        try {
          const ended = unwrap(await api.endSession(id))
          setActive({ ...active, ...(ended?.session ?? ended) })
        } catch (error) {
          if (error.code !== 'SESSION_ALREADY_ENDED') throw error
        }
      }
      const response = unwrap(await api.session(id))
      setSummary(response?.session ?? response)
      setActive(null)
      setSummaryOrigin('complete')
      go('summary')
    }, '운동 요약을 불러오지 못했어요.')
  }

  function openWorkout(id) {
    perform(async () => {
      const response = unwrap(await api.session(id))
      setSummary(response?.session ?? response)
      setSummaryOrigin(screen)
      go('summary')
    }, '운동 기록을 불러오지 못했어요.')
  }

  function saveProfile(event) {
    event.preventDefault()
    if (!nickname.trim()) return
    perform(async () => {
      const response = unwrap(await api.updateMe({ nickname: nickname.trim() }))
      setProfile({ ...profile, nickname: nickname.trim(), ...(response?.user ?? response) })
      setEditingProfile(false)
    }, '프로필을 수정하지 못했어요.')
  }

  function saveVideoPreference(deleteAfterAnalysis) {
    perform(async () => {
      const response = unwrap(await api.updateMe({ delete_video_after_analysis: deleteAfterAnalysis }))
      setProfile(response?.user ?? response)
    }, '영상 삭제 설정을 저장하지 못했어요.')
  }

  function deleteAccount() {
    perform(async () => {
      await api.deleteMe()
      logout()
    }, '회원 탈퇴를 완료하지 못했어요.')
  }

  function rebuildBaseline() {
    perform(async () => {
      const completed = listFrom(await api.sessions(), 'sessions')
        .find((item) => isCompletedWorkout(item) && item.set_count > 0)
      if (!completed || getSessionId(completed) == null) throw new Error('개인 기준으로 사용할 운동을 먼저 완료해 주세요.')
      const response = unwrap(await api.session(getSessionId(completed)))
      const set = getSets(response?.session ?? response)
        .findLast((item) => isReady(statusOf(item)) && item.rep_count > 0)
      if (getSetId(set) == null) throw new Error('개인 기준으로 사용할 분석 완료 세트가 없어요.')
      const data = unwrap(await api.createBaseline({ set_id: getSetId(set) }))
      setBaseline(fromField(data, 'baseline') ?? null)
    }, '개인 기준을 다시 만들지 못했어요.')
  }

  const authScreen = screen === 'login' || screen === 'signup'
  const homeScreen = screen === 'home'
  const tabScreen = tabs.some(([key]) => key === screen)
  const readyVideo = ['ready', 'server-check'].includes(videoState)
  const canAnalyzeVideo = demo || (Boolean(video) && readyVideo)
  const analyzeLabel = calibrating ? '기준 영상 분석하기' : '분석하기'
  const analyzingLabel = demo ? '준비 중…' : '업로드 중…'
  const savedBaseline = baseline?.set_id != null && String(baseline.set_id) === String(result?.set_id)
  const baselineResult = savedBaseline || result?.baseline_registration
  const Wordmark = homeScreen ? 'h1' : 'p'
  const contentScreen = authScreen ? 'auth' : homeScreen ? 'home' : screen

  return (
    <div className="coach-app">
      <main key={screen} data-screen={screen} className={`coach-content coach-content--${contentScreen}`} ref={main} tabIndex={-1}>
        {authScreen && (
          <AuthScreen
            screen={screen}
            credentials={credentials}
            setCredentials={setCredentials}
            handleAuth={handleAuth}
            actionError={actionError}
            pending={pending}
            go={go}
            showDemo={enterDemo}
          />
        )}

        {!authScreen && (
          <>
            <Wordmark className="app-topline">
              <img className="app-wordmark" src={formFitLogo} alt="FormFit" />
            </Wordmark>
            {actionError && <p className="notice notice--error" role="alert">{actionError}</p>}
            {pageError && (
              <div className="notice notice--error" role="alert">
                <p>{pageError}</p>
                <button className="text-button" type="button" onClick={() => setReload(reload + 1)}>다시 불러오기</button>
              </div>
            )}
            {loading && tabScreen && <p className="muted" role="status">불러오는 중…</p>}
          </>
        )}

        {screen === 'baseline-setup' && token && (
          <BaselineSetupScreen
            pending={pending}
            choosePreset={choosePresetBaseline}
            chooseVideo={chooseVideoBaseline}
          />
        )}

        {homeScreen && (
          <HomeScreen
            pending={pending}
            loading={loading}
            startWorkout={startWorkout}
            active={active}
            baseline={baseline}
            rebuildBaseline={rebuildBaseline}
            go={go}
            history={history}
            openWorkout={openWorkout}
          />
        )}
        {homeScreen && demo && (
          <button className="text-button auth-demo-button" type="button" disabled={pending} onClick={logout}>
            나가기
          </button>
        )}

        {screen === 'input' && (
          <SetInputScreen
            pending={pending}
            captureGuide={!calibrating ? baseline?.capture_guide : null}
            onBack={() => go(calibrating ? 'baseline-setup' : result ? 'result' : 'home')}
            calibrating={calibrating}
            setNumber={setNumber}
            handleAnalyze={handleAnalyze}
            video={video}
            fileInput={fileInput}
            handleVideoChange={handleVideoChange}
            previewUrl={previewUrl}
            videoState={videoState}
            setVideoState={setVideoState}
            videoError={videoError}
            practiceFocus={practiceFocus}
            setPracticeFocus={setPracticeFocus}
            showPracticeFocus={showPracticeFocus}
            depthGoal={depthGoal}
            setDepthGoal={setDepthGoal}
            depthGoalAvailable={depthGoalAvailable}
            effort={effort}
            setEffort={setEffort}
          />
        )}

        {screen === 'analyzing' && (
          <AnalysisScreen
            analysisError={analysisError}
            setNumber={setNumber}
            analysisStep={analysisStep}
            calibrating={calibrating}
          />
        )}

        {screen === 'result' && result && (
          <SetResultScreen
            loadCorrectionFrame={api.correctionFrame}
            result={result}
            baseline={baseline}
            setNumber={setNumber}
          />
        )}

        {screen === 'summary' && (
          <WorkoutSummaryScreen
            summary={summary}
            isWorkoutComplete={summaryOrigin === 'complete'}
            loadSetResult={api.setResult}
          />
        )}

        {screen === 'history' && (
          <WorkoutHistoryScreen
            history={history}
            openWorkout={openWorkout}
          />
        )}

        {screen === 'profile' && (
          <ProfileScreen
            profile={profile}
            pending={pending}
            setNickname={setNickname}
            setEditingProfile={setEditingProfile}
            editingProfile={editingProfile}
            saveProfile={saveProfile}
            saveVideoPreference={saveVideoPreference}
            nickname={nickname}
            showGuide={showGuide}
            setShowGuide={setShowGuide}
            logout={demo ? undefined : logout}
            openDeleteAccount={demo ? undefined : () => go('delete-account')}
          />
        )}

        {screen === 'delete-account' && (
          <header className="screen-header">
            <h1>정말로 회원을 탈퇴하시겠습니까?</h1>
            <p className="muted">계정과 운동 기록, 저장된 영상이 삭제돼요.</p>
          </header>
        )}
      </main>

      {tabScreen && (
        <nav className="tab-bar" aria-label="하단 메뉴">
          {tabs.map(([key, icon, label]) => (
            <button key={key} type="button" disabled={pending} aria-current={screen === key ? 'page' : undefined} onClick={() => { if (screen !== key) go(key) }}>
              <span className="tab-icon" aria-hidden="true">{icon}</span>{label}
            </button>
          ))}
        </nav>
      )}
      {screen === 'input' && (
        <footer className="action-bar">
          <button className="coach-button" type="submit" form="set-form" disabled={pending || !canAnalyzeVideo || (!calibrating && effort === null)}>
            {pending ? analyzingLabel : analyzeLabel}
          </button>
        </footer>
      )}
      {screen === 'analyzing' && analysisError && (
        <footer className="action-bar action-bar--split">
          <button className="coach-button coach-button--secondary" type="button" onClick={() => enterSet(setNumber)}>영상 다시 선택</button>
          <button className="coach-button" type="button" onClick={() => {
            setAnalysisError('')
            setPollRetry(pollRetry + 1)
          }}>상태 다시 확인</button>
        </footer>
      )}
      {screen === 'result' && baselineResult && (
        <footer className="action-bar">
          {savedBaseline ? (
            <button className="coach-button" type="button" disabled={pending}
              onClick={() => perform(returnFromBaseline, '홈으로 돌아가지 못했어요. 다시 시도해 주세요.')}>운동 시작!</button>
          ) : (
            <button className="coach-button" type="button" disabled={pending || isSessionEnded(active)} onClick={() => {
              setCalibrating(true)
              enterSet((result?.set_number ?? setNumber) + 1)
            }}>다시 촬영하기</button>
          )}
        </footer>
      )}
      {screen === 'result' && !baselineResult && (
        <footer className="action-bar action-bar--split">
          <button className="coach-button coach-button--secondary" type="button" disabled={pending} onClick={endWorkout}>{pending ? '처리 중…' : '운동 종료'}</button>
          <button className="coach-button" type="button" disabled={pending || isSessionEnded(active)} onClick={() => {
            setPracticeFocus(result.analysis?.practice_focus ?? 'depth')
            const goal = result.analysis?.depth_goal_deg
            setDepthGoal(result.analysis?.parallel_goal || !Number.isFinite(goal) ? 'parallel' : String(goal))
            enterSet((result?.set_number ?? setNumber) + 1)
          }}>다음 세트</button>
        </footer>
      )}
      {screen === 'summary' && (
        <footer className="action-bar">
          <button className="coach-button" type="button" onClick={() => go(summaryOrigin === 'history' ? 'history' : 'home')}>
            {summaryOrigin === 'history' ? '기록으로' : '홈으로'}
          </button>
        </footer>
      )}
      {screen === 'delete-account' && (
        <footer className="action-bar action-bar--split">
          <button className="coach-button coach-button--secondary" type="button" disabled={pending} onClick={deleteAccount}>
            {pending ? '처리 중…' : '예'}
          </button>
          <button className="coach-button" type="button" disabled={pending} onClick={() => go('profile')}>아니오</button>
        </footer>
      )}
    </div>
  )
}

export default App
