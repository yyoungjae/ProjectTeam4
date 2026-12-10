import { useEffect, useState } from 'react'
import { numberLabel, utcTimestamp } from '../core/format.js'
import { summarizeConsistency } from './consistency.js'
import PostureReview from './PostureReview.jsx'
import DepthComparison from './DepthComparison.jsx'
import { depthGoalStatus, describeSideAngles } from './postureScore.js'
import { baselineMedians, captureWarningMessage, compareWithBaseline, firstFeedback, improvementPoints } from './report.js'

// Matches MIN_REPS_FOR_TREND in the personalization algorithm.
const minRepsForTrend = 4
const trendDescriptions = {
  '기준 범위와 유사': '초반과 후반의 동작 차이가 작았어요.',
  '일부 변화 관찰': '초반과 후반의 동작에 일부 변화가 있었어요.',
  '변화 확인 필요': '초반과 후반의 동작 차이를 확인해 보세요.',
  '큰 변화 관찰': '초반과 후반의 동작 차이가 컸어요.',
}
const phaseTimeMetrics = [
  { key: 'descent_duration_sec', label: '하강 시간', unit: '초', digits: 2 },
  { key: 'ascent_duration_sec', label: '상승 시간', unit: '초', digits: 2 },
]
const repetitionMetrics = [
  { key: 'min_knee_angle', label: '최저 무릎 각도', unit: '°', digits: 1 },
  { key: 'max_torso_angle', label: '최대 상체 기울기', unit: '°', digits: 1 },
  { key: 'range_of_motion', label: '동작 범위', unit: '°', digits: 1 },
  { key: 'duration_sec', label: '소요 시간', unit: '초', digits: 2 },
  ...phaseTimeMetrics,
]
const consistencyMetrics = [
  { key: 'knee_flexion_deg', label: '최저점 무릎 굴곡', unit: '°', digits: 1 },
  ...phaseTimeMetrics,
]
const qualityLabels = { evaluated: '평가 완료', caution: '주의', abstain: '평가 보류' }
const resultIconPaths = {
  feedback: 'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-4 3v-3a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm2 5h10M7 13h6',
  overview: 'M4 19h16M7 16v-4m5 4V8m5 8V5',
  comparison: 'M4 8h15m-3-3 3 3-3 3M20 16H5m3-3-3 3 3 3',
  target: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-5 0a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm-4 0h.01',
  repetitions: 'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01',
}

function ResultIcon({ name }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={resultIconPaths[name]} />
    </svg>
  )
}

function ResultHeading({ icon, children }) {
  return <h2 className="result-card-heading"><ResultIcon name={icon} /><span>{children}</span></h2>
}

function ResultDetails({ icon, title, children }) {
  return (
    <details className="surface result-details">
      <summary className="result-details-summary">
        <span className="result-card-heading"><ResultIcon name={icon} /><span>{title}</span></span>
        <svg className="result-details-chevron" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
          <path d="m6 9 6 6 6-6" />
        </svg>
      </summary>
      <div className="result-details-body">{children}</div>
    </details>
  )
}

function differenceLabel({ current, reference, unit, digits }) {
  const rounded = Number((current - reference).toFixed(digits))
  if (rounded === 0) return numberLabel(0, unit, digits)
  return (rounded > 0 ? '+' : '−') + numberLabel(Math.abs(rounded), unit, digits)
}

function ConsistencyTable({ reps, basicPosture }) {
  const flexionByRep = new Map(basicPosture.map(({ rep_id, knee_flexion_deg }) => [String(rep_id), knee_flexion_deg]))
  const rows = (reps.length ? reps : basicPosture).map((rep, index) => ({
    rep, id: rep.rep_index ?? rep.rep_id ?? index + 1,
  }))
  const columns = consistencyMetrics.map((metric) => {
    const values = rows.map(({ id, rep }) => {
      const value = metric.key === 'knee_flexion_deg' ? flexionByRep.get(String(id)) : rep[metric.key]
      const measured = Number.isFinite(value) && (metric.unit === '°' ? value >= 0 : value > 0)
      return { id, value: measured ? value : null }
    })
    const { center, mad } = summarizeConsistency(values)
    return { ...metric, center, mad, values }
  })

  return (
    <div className="report-table-scroll" tabIndex={0} role="region" aria-label="반복 일관성 표">
      <table className="rep-table report-table consistency-table">
        <thead>
          <tr>
            <th scope="col">횟수</th>
            {columns.map(({ key, label, center, mad, unit, digits }) => (
              <th key={key} scope="col">
                {label}
                <small className="muted">
                  {center === null ? '측정되지 않음' : (
                    <>
                      중앙값 {numberLabel(center, unit, digits)}<br />
                      대표 편차 {mad === null ? '계산 보류' : numberLabel(mad, unit, digits)}
                    </>
                  )}
                </small>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(({ id }, index) => (
            <tr key={id}>
              <th scope="row">{id}회</th>
              {columns.map(({ key, unit, digits, values }) => (
                <td key={key}>
                  {values[index].value === null ? <small className="muted">측정되지 않음</small>
                    : numberLabel(values[index].value, unit, digits)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const sideAngles = [
  ['thigh_below_horizontal_deg', '최저점 허벅지 기울기'],
  ['trunk_lean_deg', '최저점 몸통 기울기'],
  ['shank_lean_deg', '최저점 정강이 기울기'],
  ['trunk_shank_deg', '최저점 몸통−정강이 차이'],
  ['ascent_trunk_delta_deg', '상승 초반 몸통 변화 (+ 앞으로 숙임)'],
  ['knee_return_delta_deg', '시작 대비 종료 무릎 내각 차이'],
  ['hip_return_delta_deg', '시작 대비 종료 몸통–허벅지 내각 차이'],
]

function PostureAngles({ reps, goalStatus }) {
  const [index, setIndex] = useState(0)
  const selected = reps[index] ? index : 0
  const rep = reps[selected]
  const readings = [
    ['최저점 무릎 굴곡', rep.knee_flexion_deg],
    ...sideAngles.map(([key, label]) => [label, rep.side_view?.[key]]),
  ]
  const missing = readings.filter(([, value]) => !Number.isFinite(value))
  return (
    <div className="posture-angles">
      <label>반복별 각도
        <select value={selected} onChange={(e) => setIndex(Number(e.target.value))}>
          {reps.map((item, i) => <option key={item.rep_id ?? i} value={i}>{item.rep_id ?? i + 1}회</option>)}
        </select>
      </label>
      <dl>
        <div><dt>깊이 목표 판정</dt><dd>{goalStatus(rep)}</dd></div>
        {readings.filter(([, value]) => Number.isFinite(value)).map(([label, value]) =>
          <div key={label}><dt>{label}</dt><dd>{numberLabel(value, '°', 1)}</dd></div>)}
      </dl>
      {Object.entries(rep.side_view?.trunk_stability?.events ?? {}).map(([phase, event]) => (
        <p key={phase} className="muted">
          {phase === 'bottom' ? '최저점 전후' : '상승 중'} 상체 흔들림 · 영상 {event.start_sec.toFixed(2)}–{event.end_sec.toFixed(2)}초
        </p>
      ))}
      {rep.side_view?.trunk_stability?.status === 'unavailable' && <p className="muted">상체 안정성 · 판독 보류</p>}
      {rep.side_view?.ascent_control?.status === 'review' && (
        <p className="muted">
          상승 시 상체 숙임 · 교정 후보 (시험 기준)
          {Number.isFinite(rep.side_view.ascent_control.start_sec) &&
            Number.isFinite(rep.side_view.ascent_control.end_sec) &&
            ` · 영상 ${rep.side_view.ascent_control.start_sec.toFixed(2)}–${rep.side_view.ascent_control.end_sec.toFixed(2)}초`}
        </p>
      )}
      {rep.side_view?.ascent_control?.status === 'unavailable' && <p className="muted">상승 제어 · 판독 보류</p>}
      {missing.length > 0 && <details className="angle-note">
        <summary>측정되지 않은 항목 {missing.length}개</summary>
        <p>{missing.map(([label]) => label).join(' · ')}</p>
      </details>}
    </div>
  )
}

const repetitionGroups = [
  ['자세', repetitionMetrics.filter(({ unit }) => unit === '°')],
  ['시간', repetitionMetrics.filter(({ unit }) => unit === '초')],
  ['평가', [
    { key: 'quality_status', label: '평가 상태' },
    { key: 'performance_change_score', label: '변화 점수 / 100', unit: '', digits: 1 },
  ]],
]

function RepetitionTable({ reps, captureWarning }) {
  const [selected, setSelected] = useState('자세')
  function hasMetric({ key }) {
    if (key === 'quality_status') return reps.some((rep) => qualityLabels[rep[key]])
    if (key === 'performance_change_score' && captureWarning) return false
    return reps.some((rep) => Number.isFinite(rep[key]))
  }
  const groups = repetitionGroups.map(([name, metrics]) => [name, metrics.filter(hasMetric)])
    .filter(([, metrics]) => metrics.length)
  if (!groups.length) return <p className="muted">표시할 반복별 결과가 없어요.</p>
  const [name, metrics] = groups.find(([label]) => label === selected) ?? groups[0]
  return (
    <>
      <div className="rep-switch" role="group" aria-label="분석 항목">
        {groups.map(([label]) => <button key={label} type="button" aria-pressed={label === name}
          onClick={() => setSelected(label)}>{label}</button>)}
      </div>
      <div className="report-table-scroll">
        <table className="rep-table detail-table" aria-label={`반복별 ${name} 분석`}>
          <thead><tr><th scope="col">회차</th>{metrics.map(({ key, label }) => <th key={key} scope="col">{label}</th>)}</tr></thead>
          <tbody>{reps.map((rep, index) => (
            <tr key={rep.rep_index ?? index}>
              <th scope="row">{rep.rep_index ?? index + 1}회</th>
              {metrics.map(({ key, unit, digits }) => {
                const value = key === 'quality_status' ? qualityLabels[rep[key]]
                  : Number.isFinite(rep[key]) && numberLabel(rep[key], unit, digits)
                return <td key={key}>{value || <span className="muted" aria-label="측정값 없음">—</span>}</td>
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </>
  )
}

function RestCountdown({ seconds, uploadedAt, deadlineMs }) {
  const [openedAt] = useState(Date.now)
  const [now, setNow] = useState(openedAt)
  const uploadTime = Date.parse(utcTimestamp(uploadedAt))
  const start = Number.isFinite(uploadTime) ? Math.min(uploadTime, openedAt) : openedAt
  const deadline = deadlineMs ?? (start + seconds * 1000)
  const remaining = Math.max(0, Math.ceil((deadline - now) / 1000))
  const running = remaining > 0
  const minutes = Math.floor(remaining / 60)
  const secondsLeft = remaining % 60

  useEffect(() => {
    if (!running) return
    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [running])

  return (
    <strong className="result-feedback-value" role="timer">
      {running ? (
        <>
          {minutes > 0 && <>{minutes}<span className="result-feedback-unit">분</span>{' '}</>}
          {secondsLeft}<span className="result-feedback-unit">초</span>
        </>
      ) : <span className="result-feedback-complete">휴식 완료</span>}
    </strong>
  )
}

export default function SetResultScreen({ result, setNumber, baseline, loadCorrectionFrame }) {
  const { reps, feedback, personalization_report: personalization } = result
  const isBaselineSet = baseline?.set_id != null && String(baseline.set_id) === String(result.set_id)

  if (result.baseline_registration || isBaselineSet) {
    return (
      <>
        <header className="screen-header">
          <h1>{isBaselineSet ? '내 기준 자세를 저장했어요' : '기준 자세를 저장하지 못했어요'}</h1>
        </header>
        {isBaselineSet ? (
          <section className="surface analysis-card">
            <h2>기준 영상에서 {numberLabel(result.rep_count ?? reps.length, '회')}를 확인했어요.</h2>
            <p className="muted">이 영상도 운동 기록에 포함돼요. 다음 세트부터 이 자세와 비교해요.</p>
          </section>
        ) : (
          <p className="notice notice--error" role="alert">
            {result.baseline_notice || '전신이 보이는 측면에서 스쿼트 동작을 다시 찍어 주세요.'}
          </p>
        )}
      </>
    )
  }

  const trend = personalization?.performance?.within_set_trend ?? result.verdict?.within_set_trend
  const repsNeededForTrend = minRepsForTrend - (trend?.repetitions ?? result.rep_count ?? reps.length)
  let trendMessage = trend?.status
  if (trend?.available) {
    trendMessage = trendDescriptions[trend.status] ?? trend.status ?? '초반과 후반의 동작을 비교했어요.'
  } else if (trend?.available === false && repsNeededForTrend > 0) {
    trendMessage = `앞으로 ${repsNeededForTrend}회 더해서 내 자세의 추세를 보세요!`
  }
  const tip = firstFeedback(feedback)
  const reportFeatures = personalization?.baseline?.features
  const comparisonValues = reportFeatures
    ? baselineMedians(reportFeatures)
    : result.verdict?.reference ?? baseline?.values
  const isPreset = personalization?.baseline_profile === 'default_profile'
    || personalization?.baseline?.profile_type === 'default_seed_reference'
    || (!reportFeatures && baseline?.source === 'preset')
  const comparisonTitle = isPreset ? '기본 기준과 비교' : '개인 기준과 비교'
  const captureWarning = result.verdict?.capture_warning || Boolean(personalization?.capture_warnings?.length)
  const comparisons = compareWithBaseline(reps, comparisonValues)
  const showComparison = !captureWarning && comparisons.length > 0
  const basicPosture = Array.isArray(result.analysis?.basic_posture) ? result.analysis.basic_posture : []
  const measuredDepths = basicPosture.map((rep) => rep.knee_flexion_deg).filter(Number.isFinite)
  const depthGoal = result.analysis?.depth_goal_deg
  const parallelGoal = result.analysis?.parallel_goal === true || !Number.isFinite(depthGoal)
  const hasDepthGoal = parallelGoal || Number.isFinite(depthGoal)
  const goalLabel = parallelGoal ? '허벅지 수평 또는 그 아래' : `최소 무릎 굴곡 ${depthGoal}°`
  const goalValue = (rep) => parallelGoal ? rep.side_view?.thigh_below_horizontal_deg : rep.knee_flexion_deg
  const goalThreshold = parallelGoal ? 0 : depthGoal
  const goalStatus = (rep) => depthGoalStatus(goalValue(rep), goalThreshold, parallelGoal)
  const improvement = improvementPoints(reps, basicPosture, goalStatus)
  const needsCaptureMessage = captureWarning && (improvement.length > 0 || tip?.metric !== 'recording_setup')
  const goalStatuses = hasDepthGoal ? basicPosture.map(goalStatus) : []
  const reachedDepthGoal = goalStatuses.filter((status) => status === '도달').length
  const evaluatedDepth = reachedDepthGoal + goalStatuses.filter((status) => status === '미달').length
  const borderlineDepth = goalStatuses.filter((status) => status === '수평 경계').length
  const missingDepth = goalStatuses.filter((status) => status === '측정 불가').length
  const depthScore = evaluatedDepth ? Math.round(100 * reachedDepthGoal / evaluatedDepth) : null
  const previousDepth = result.analysis?.previous_depth
  const stabilityFocus = result.analysis?.practice_focus === 'trunk_stability'
  const stabilityCounts = (items) => {
    const statuses = items.map((rep) => rep.side_view?.trunk_stability?.status)
    const flagged = statuses.filter((status) => status === 'review').length
    const evaluated = flagged + statuses.filter((status) => status === 'not_observed').length
    return { flagged, evaluated, withheld: items.length - evaluated,
      rate: evaluated ? Math.round(100 * flagged / evaluated) : null }
  }
  const beforeStability = stabilityCounts(previousDepth?.reps ?? [])
  const currentStability = stabilityCounts(basicPosture)
  const previousParallel = previousDepth?.parallel_goal === true || !Number.isFinite(previousDepth?.depth_goal_deg)
  const sameGoal = previousDepth && parallelGoal === previousParallel &&
    (parallelGoal || depthGoal === previousDepth.depth_goal_deg)
  const previousStatuses = sameGoal ? (previousDepth.reps ?? []).map(goalStatus) : []
  const previousReached = previousStatuses.filter((status) => status === '도달').length
  const previousEvaluated = previousReached + previousStatuses.filter((status) => status === '미달').length
  const previousScore = previousEvaluated ? Math.round(100 * previousReached / previousEvaluated) : null
  const depthChange = depthScore !== null && previousScore !== null ? depthScore - previousScore : null
  const strategySummary = Object.entries({ neutral: '중간', hip_bias: '고관절 쪽', knee_bias: '무릎 쪽' })
    .map(([key, label]) => [label, basicPosture.filter((rep) => rep.side_view?.strategy === key).length])
    .filter(([, count]) => count > 0).map(([label, count]) => `${label} ${count}회`).join(' · ')
  const depthRange = measuredDepths.length
    ? `${Math.min(...measuredDepths).toFixed(1)}–${Math.max(...measuredDepths).toFixed(1)}°`
    : '측정 보류'
  const quality = personalization?.quality_summary
  const { evaluated = 0, caution = 0, abstained = 0 } = quality ?? {}
  const qualityMessage = quality && (caution > 0 || abstained > 0
    ? `평가 ${evaluated}회 · 주의 ${caution}회 · 보류 ${abstained}회`
    : `${evaluated}회 분석 완료`)
  const rest = result.recommended_rest_seconds
  const restDeadline = result.rest_deadline_ms
  const restWithheld = result.rest_remaining_sec === null
  const hasRestTime = !restWithheld && (Number.isFinite(restDeadline) || (Number.isFinite(rest) && rest >= 0))
  const hasRestDecision = restWithheld || hasRestTime || Boolean(personalization?.rest_recommendation
    ?? personalization?.feedback?.rest_feedback ?? result.recommendation?.reason)

  return (
    <>
      {basicPosture.length > 0 ? (
        <PostureReview key={result.set_id} repetitions={basicPosture}
          setNumber={result.set_number ?? setNumber}
          depth={{
            score: depthScore,
            note: !hasDepthGoal ? '깊이 목표 미설정' : `${goalLabel} · 도달 ${reachedDepthGoal}/${evaluatedDepth}회${parallelGoal ? ` · 수평 경계 ${borderlineDepth}회` : ''} · 측정 불가 ${missingDepth}회`,
            unavailableLabel: borderlineDepth && !evaluatedDepth ? '판정 보류' : undefined,
          }} />
      ) : (
        <h1 className="result-rep-count">{numberLabel(result.rep_count ?? (reps.length || null), '회')}</h1>
      )}

      {previousDepth && (
        <section className="surface analysis-card">
          <h2>직전 세트와 비교 · {stabilityFocus ? '상체 흔들림 줄이기' : '목표 깊이 유지'}</h2>
          {stabilityFocus ? (
            <>
              {[beforeStability, currentStability].map(({ flagged, evaluated, withheld, rate }, index) => (
                <p key={index}>{index === 0 ? `${previousDepth.set_no}세트` : '이번 세트'} ·
                  {rate === null ? ' 판독 가능한 반복 없음' : ` 흔들림 후보 ${flagged}/${evaluated}회 (${rate}%)`}
                  {withheld > 0 && ` · 판독 보류 ${withheld}회`}
                </p>
              ))}
              <strong>{beforeStability.rate === null || currentStability.rate === null
                ? '비교 보류'
                : currentStability.rate === beforeStability.rate ? '비율 변화 없음'
                  : `흔들림 후보 비율 ${Math.abs(currentStability.rate - beforeStability.rate)}%p ${currentStability.rate < beforeStability.rate ? '감소' : '증가'}`}</strong>
            </>
          ) : !sameGoal ? <p>깊이 목표가 달라 달성률 차이를 비교하지 않아요.</p>
            : depthChange === null ? <p>두 세트에서 비교할 수 있는 깊이 측정값이 부족해요.</p>
              : <p>{previousDepth.set_no}세트 {previousReached}/{previousEvaluated}회 ({previousScore}%) → 이번 세트 {reachedDepthGoal}/{evaluatedDepth}회 ({depthScore}%)
                {' · '}<strong>{depthChange === 0 ? '변화 없음' : `${Math.abs(depthChange)}%p ${depthChange > 0 ? '증가' : '감소'}`}</strong></p>}
        </section>
      )}

      <DepthComparison key={result.set_id} setId={result.set_id} loadFrame={loadCorrectionFrame}
        comparison={result.analysis?.depth_correction} />

      <section className="surface analysis-card result-feedback">
        <ResultHeading icon="feedback">이번 세트의 피드백</ResultHeading>
        {improvement.length > 0 ? (
          <div>
            <p className="muted">개선 포인트 {improvement.length}개</p>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
              {improvement.map(({ icon, text }) => (
                <li key={text}><span aria-hidden="true" style={{ color: '#946016', marginInlineEnd: '.55em' }}>{icon}</span>{text}
                </li>
              ))}
            </ul>
          </div>
        ) : tip ? (
          <div>
            <strong>{tip.title}</strong>
            {tip.message && <p className="muted report-help">{tip.message}</p>}
          </div>
        ) : !needsCaptureMessage && <p className="muted">이번 세트에 표시할 피드백이 없어요.</p>}
        {needsCaptureMessage && (
          <p className="notice notice--error">{captureWarningMessage}</p>
        )}
        {hasRestDecision && (
          <section className="result-feedback-part">
            {hasRestTime ? (
              <>
                <h3>추천 휴식 시간</h3>
                <RestCountdown seconds={rest} uploadedAt={result.created_at} deadlineMs={restDeadline} />
              </>
            ) : (
              <>
                <h3>휴식 추천 보류</h3>
                <span className="muted">분석이 충분하지 않습니다</span>
              </>
            )}
          </section>
        )}
      </section>

      <div className="screen-stack set-result-content">
        {(trendMessage || qualityMessage) && (
          <section className="surface analysis-card">
            <ResultHeading icon="overview">세트 분석 요약</ResultHeading>
            <div className="result-metrics">
              {trendMessage && <div><span>세트 내 변화</span><strong>{trendMessage}</strong></div>}
              {qualityMessage && <div><span>반복 분석 품질</span><strong>{qualityMessage}</strong></div>}
            </div>
            {(caution > 0 || abstained > 0) && (
              <p className="muted report-help">주의와 보류는 영상에서 관절 움직임을 얼마나 잘 측정할 수 있었는지 알려줘요.</p>
            )}
          </section>
        )}
        {!captureWarning && !showComparison && (
          <p className="muted">
            {comparisonValues ? '이번 세트와 기준에서 함께 비교할 수 있는 지표가 없어요.' : '개인 기준이 생기면 이번 세트와 비교할 수 있어요.'}
          </p>
        )}
        {(reps.length > 0 || basicPosture.length > 0) && (
          <ResultDetails icon="overview" title="반복 일관성">
            <ConsistencyTable reps={reps} basicPosture={basicPosture} />
          </ResultDetails>
        )}
        {basicPosture.length > 0 && (
          <ResultDetails icon="target" title="기본 자세 평가 · 측면 영상">
            <div className="depth-overview">
              <span>깊이 목표 · {goalLabel}</span>
              <strong>{depthScore === null ? '달성률 판단 보류' : `목표 달성률 ${depthScore}%`}</strong>
              <p>{evaluatedDepth ? `판정 가능한 ${evaluatedDepth}회 중 ${reachedDepthGoal}회 도달`
                : missingDepth === basicPosture.length ? `이번 세트에서는 ${parallelGoal ? '허벅지 기울기' : '무릎 굴곡'}를 측정하지 못했어요.`
                : '목표 도달 여부를 판정할 수 있는 반복이 없어요.'}</p>
              {borderlineDepth > 0 && <small>수평 경계 {borderlineDepth}회</small>}
              {missingDepth > 0 && missingDepth < basicPosture.length && <small>측정되지 않음 {missingDepth}회</small>}
            </div>
            <PostureAngles key={result.set_id} reps={basicPosture} goalStatus={goalStatus} />
            <details className="angle-note">
              <summary>세트 전체 각도와 판정 기준</summary>
              <p>총 {basicPosture.length}회 · {parallelGoal
                ? `최저점 허벅지 기울기 ${describeSideAngles(basicPosture, 'thigh_below_horizontal_deg')}`
                : `최저점 무릎 굴곡 ${depthRange}`}</p>
              <p>최저점 몸통 기울기 · {describeSideAngles(basicPosture, 'trunk_lean_deg')}</p>
              <p>최저점 정강이 기울기 · {describeSideAngles(basicPosture, 'shank_lean_deg')}</p>
              {parallelGoal && <p>허벅지가 수평보다 아래면 양수예요. 수평에서 ±3° 이내인 반복은 달성률 계산에서 제외해요.</p>}
              {strategySummary && <p>동작 전략 · {strategySummary} (−10°~+10°는 중간 전략)</p>}
            </details>
          </ResultDetails>
        )}
        {showComparison && (
          <ResultDetails icon="comparison" title={comparisonTitle}>
            {Number.isFinite(personalization?.baseline?.baseline_reps) && (
              <p className="muted">기준 {personalization.baseline.baseline_reps}회와 이번 세트 {reps.length}회의 중앙값을 비교해요.</p>
            )}
            <div className="report-table-scroll" tabIndex={0} role="region" aria-label={comparisonTitle}>
              <table className="rep-table detail-table comparison-table">
                <thead>
                  <tr><th scope="col">지표</th><th scope="col">{isPreset ? '기본 기준' : '내 기준'}</th><th scope="col">이번 세트</th><th scope="col">차이</th></tr>
                </thead>
                <tbody>
                  {comparisons.map((metric) => (
                    <tr key={metric.label}>
                      <th scope="row">{metric.label}</th>
                      <td>{numberLabel(metric.reference, metric.unit, metric.digits)}</td>
                      <td>{numberLabel(metric.current, metric.unit, metric.digits)}</td>
                      <td>{differenceLabel(metric)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </ResultDetails>
        )}

        <ResultDetails icon="repetitions" title="반복별 분석">
          <RepetitionTable reps={reps} captureWarning={captureWarning} />
        </ResultDetails>
      </div>
    </>
  )
}
