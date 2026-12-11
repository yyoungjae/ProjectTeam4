import { useEffect, useState } from 'react'
import { numberLabel, utcTimestamp } from '../core/format.js'
import { summarizeConsistency } from './consistency.js'
import PostureReview from './PostureReview.jsx'
import PostureCorrection from './PostureCorrection.jsx'
import DepthComparison from './DepthComparison.jsx'
import { ResultHeading, ResultIcon } from './ResultHeading.jsx'
import { depthGoalStatus, describeSideAngles, selectPostureCorrection } from './postureScore.js'
import { baselineMedians, captureWarningMessage, compareWithBaseline, firstFeedback, improvementPoints } from './report.js'

const lowerBodyMetrics = [
  { key: 'min_knee_angle', label: '최저 무릎 내각', read: ({ repetition }) => repetition?.min_knee_angle },
  { key: 'range_of_motion', label: '무릎 동작 범위', read: ({ repetition }) => repetition?.range_of_motion },
  { key: 'thigh_below_horizontal_deg', label: '최저점 허벅지 기울기', read: ({ posture }) => posture?.side_view?.thigh_below_horizontal_deg },
  { key: 'shank_lean_deg', label: '최저점 정강이 기울기', read: ({ posture }) => posture?.side_view?.shank_lean_deg },
  { key: 'knee_return_delta_deg', label: '시작·종료 무릎 내각 차이', read: ({ posture }) => posture?.side_view?.knee_return_delta_deg },
]
const upperBodyMetrics = [
  { key: 'trunk_lean_deg', label: '최저점 몸통 기울기', read: ({ posture }) => posture?.side_view?.trunk_lean_deg },
  { key: 'max_torso_angle', label: '최대 상체 기울기', read: ({ repetition }) => repetition?.max_torso_angle },
  { key: 'trunk_shank_deg', label: '최저점 몸통−정강이 차이', read: ({ posture }) => posture?.side_view?.trunk_shank_deg },
  { key: 'ascent_trunk_delta_deg', label: '상승 초반 몸통 변화 (+ 앞으로 숙임)', read: ({ posture }) => posture?.side_view?.ascent_trunk_delta_deg },
  { key: 'hip_return_delta_deg', label: '시작·종료 몸통–허벅지 내각 차이', read: ({ posture }) => posture?.side_view?.hip_return_delta_deg },
]
const consistencyMetrics = [
  { key: 'knee_flexion_deg', label: '최저점 무릎 굴곡', unit: '°', digits: 1 },
  { key: 'descent_duration_sec', label: '하강 시간', unit: '초', digits: 2 },
  { key: 'ascent_duration_sec', label: '상승 시간', unit: '초', digits: 2 },
]
const qualityLabels = { evaluated: '평가 완료', caution: '주의', abstain: '평가 보류' }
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

function repetitionId(rep, index) {
  return String(rep.rep_index ?? rep.rep_id ?? rep.rep_no ?? index + 1)
}

function SideAnalysis({ reps, basicPosture, goalStatus, depthOverview, captureWarning, children }) {
  const [selected, setSelected] = useState('하체')
  const repetitions = new Map(reps.map((rep, index) => [repetitionId(rep, index), rep]))
  const postures = new Map(basicPosture.map((rep, index) => [repetitionId(rep, index), rep]))
  const ids = [...new Set([...repetitions.keys(), ...postures.keys()])]
    .sort((left, right) => left.localeCompare(right, undefined, { numeric: true }))
  const rows = ids.map(id => ({ id, repetition: repetitions.get(id), posture: postures.get(id) }))

  const lowerColumns = [
    { key: 'depth_status', label: '깊이 판정', read: ({ posture }) => posture ? goalStatus(posture) : null },
    ...lowerBodyMetrics,
  ]
  const columns = selected === '하체' ? lowerColumns : upperBodyMetrics
  const showPosture = selected === '하체' || selected === '상체'

  return (
    <ResultDetails icon="target" title="횟수별 분석 및 평가">
      <div className="rep-switch" role="group" aria-label="횟수별 분석 및 평가 항목">
        {['하체', '상체', '일관성', '평가'].map(label => (
          <button key={label} type="button" aria-pressed={selected === label} onClick={() => setSelected(label)}>
            {label}
          </button>
        ))}
      </div>
      {selected === '하체' && depthOverview}
      {selected === '일관성' && <ConsistencyTable rows={rows} />}
      {selected === '평가' && <RepetitionEvaluation rows={rows} captureWarning={captureWarning} />}
      {showPosture && (
        <>
          <RepetitionValues key={selected} rows={rows} columns={columns} label={`반복별 ${selected} 자세`} />
          {selected === '상체' && <UpperBodyNotes rows={rows} />}
          {children}
        </>
      )}
    </ResultDetails>
  )
}

function ConsistencyTable({ rows }) {
  const columns = consistencyMetrics.map((metric) => {
    const values = rows.map(({ id, repetition, posture }) => {
      const value = metric.key === 'knee_flexion_deg' ? posture?.knee_flexion_deg : repetition?.[metric.key]
      const measured = Number.isFinite(value) && (metric.unit === '°' ? value >= 0 : value > 0)
      return { id, value: measured ? value : null }
    })
    const { center, mad } = summarizeConsistency(values)
    return { ...metric, center, mad, values }
  })

  return (
    <div className="report-table-scroll" tabIndex={0} role="region" aria-label="반복 일관성 표">
      <table className="rep-table detail-table repetition-values consistency-table">
        <thead>
          <tr>
            <th scope="col">횟수</th>
            {columns.map(({ key, label, center, mad, unit, digits }) => (
              <th key={key} scope="col">
                {label}
                <small className="muted consistency-summary">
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

function videoInterval(event) {
  if (!Number.isFinite(event.start_sec) || !Number.isFinite(event.end_sec)) return ''
  return ` · 영상 ${event.start_sec.toFixed(2)}–${event.end_sec.toFixed(2)}초`
}

function UpperBodyNotes({ rows }) {
  const notes = rows.flatMap(({ id, posture }) => {
    const stability = posture?.side_view?.trunk_stability
    const control = posture?.side_view?.ascent_control
    const messages = Object.entries(stability?.events ?? {}).map(([phase, event]) =>
      `${phase === 'bottom' ? '최저점 전후' : '상승 중'} 상체 흔들림${videoInterval(event)}`)
    if (stability?.status === 'unavailable') messages.push('상체 안정성 · 판독 보류')
    if (control?.status === 'review') messages.push(`상승 시 상체 숙임 · 교정 후보 (시험 기준)${videoInterval(control)}`)
    if (control?.status === 'unavailable') messages.push('상승 제어 · 판독 보류')
    if (!control && posture?.side_view?.ascent_trunk_delta_deg >= 10) {
      messages.push('상승 초반에 상체가 앞으로 숙여졌어요 (시험 기준).')
    }
    return messages.length ? [{ id, messages }] : []
  })
  if (!notes.length) return null

  return (
    <details className="angle-note">
      <summary>상체 안정성 및 상승 제어</summary>
      {notes.map(({ id, messages }) => <p key={id}><strong>{id}회</strong> · {messages.join(' / ')}</p>)}
    </details>
  )
}

function RepetitionValues({ rows, columns, label }) {
  const available = columns.filter(({ read }) => rows.some(row => {
    const value = read(row)
    return typeof value === 'string' || Number.isFinite(value)
  }))
  if (!available.length) return <p className="muted">표시할 반복별 결과가 없어요.</p>

  return (
    <div className="report-table-scroll" tabIndex={0} role="region" aria-label={label + ' 표'}>
      <table className="rep-table detail-table repetition-values" aria-label={label}>
        <thead>
          <tr><th scope="col">횟수</th>{available.map(({ key, label }) => <th key={key} scope="col">{label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map(row => (
            <tr key={row.id}>
              <th scope="row">{row.id}회</th>
              {available.map(({ key, read, unit = '°' }) => {
                const value = read(row)
                return (
                  <td key={key}>
                    {typeof value === 'string' ? value : numberLabel(value, unit, 1)}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function RepetitionEvaluation({ rows, captureWarning }) {
  const columns = [{ key: 'quality_status', label: '평가 상태', read: ({ repetition }) => qualityLabels[repetition?.quality_status] }]
  if (!captureWarning) {
    columns.push({ key: 'performance_change_score', label: '변화 점수 / 100', unit: '',
      read: ({ repetition }) => repetition?.performance_change_score })
  }
  return <RepetitionValues rows={rows} columns={columns} label="반복별 평가" />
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

function stabilityCounts(reps) {
  const statuses = reps.map((rep) => rep.side_view?.trunk_stability?.status)
  const flagged = statuses.filter((status) => status === 'review').length
  const evaluated = flagged + statuses.filter((status) => status === 'not_observed').length
  return {
    flagged,
    evaluated,
    withheld: reps.length - evaluated,
    rate: evaluated ? Math.round(100 * flagged / evaluated) : null,
  }
}

function StabilityComparison({ previous, current }) {
  const before = stabilityCounts(previous.reps ?? [])
  const after = stabilityCounts(current)
  const change = before.rate === null || after.rate === null ? null : after.rate - before.rate

  return (
    <>
      {[[`${previous.set_no}세트`, before], ['이번 세트', after]].map(([label, counts]) => (
        <p key={label}>{label} · {counts.rate === null
          ? '판독 가능한 반복 없음'
          : `흔들림 후보 ${counts.flagged}/${counts.evaluated}회 (${counts.rate}%)`}
          {counts.withheld > 0 && ` · 판독 보류 ${counts.withheld}회`}
        </p>
      ))}
      <strong>{change === null ? '비교 보류' : change === 0 ? '비율 변화 없음'
        : `흔들림 후보 비율 ${Math.abs(change)}%p ${change < 0 ? '감소' : '증가'}`}</strong>
    </>
  )
}

function DepthGoalComparison({ previous, depth }) {
  const previousParallel = previous.parallel_goal === true || !Number.isFinite(previous.depth_goal_deg)
  const sameGoal = depth.parallel === previousParallel && (depth.parallel || depth.goal === previous.depth_goal_deg)
  if (!sameGoal) return <p>깊이 목표가 달라 달성률 비교를 보류했어요.</p>

  const statuses = (previous.reps ?? []).map(depth.goalStatus)
  const reached = statuses.filter((status) => status === '도달').length
  const evaluated = reached + statuses.filter((status) => status === '미달').length
  if (depth.score === null || !evaluated) return <p>두 세트에서 비교할 수 있는 깊이 측정값이 부족해요.</p>

  const score = Math.round(100 * reached / evaluated)
  const change = depth.score - score
  return (
    <p>{previous.set_no}세트 {reached}/{evaluated}회 ({score}%) → 이번 세트 {depth.reached}/{depth.evaluated}회 ({depth.score}%)
      {' · '}<strong>{change === 0 ? '변화 없음' : `${Math.abs(change)}%p ${change > 0 ? '증가' : '감소'}`}</strong>
    </p>
  )
}

function PracticeComparison({ previous, focus, basicPosture, depth }) {
  if (!previous) return null
  const stability = focus === 'trunk_stability'

  return (
    <section className="surface analysis-card">
      <ResultHeading icon="comparison">직전 세트와 비교 · {stability ? '상체 흔들림 줄이기' : '목표 깊이 유지'}</ResultHeading>
      {stability
        ? <StabilityComparison previous={previous} current={basicPosture} />
        : <DepthGoalComparison previous={previous} depth={depth} />}
    </section>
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
  const needsCaptureMessage = captureWarning && tip?.metric !== 'recording_setup'
  const basicPosture = Array.isArray(result.analysis?.basic_posture) ? result.analysis.basic_posture : []
  const measuredDepths = basicPosture.map((rep) => rep.knee_flexion_deg).filter(Number.isFinite)
  const depthGoal = result.analysis?.depth_goal_deg
  const parallelGoal = result.analysis?.parallel_goal === true || !Number.isFinite(depthGoal)
  const hasDepthGoal = parallelGoal || Number.isFinite(depthGoal)
  const goalLabel = parallelGoal ? '허벅지 수평 또는 그 아래' : `최소 무릎 굴곡 ${depthGoal}°`
  const goalValue = (rep) => parallelGoal ? rep.side_view?.thigh_below_horizontal_deg : rep.knee_flexion_deg
  const goalThreshold = parallelGoal ? 0 : depthGoal
  const goalStatus = (rep) => depthGoalStatus(goalValue(rep), goalThreshold, parallelGoal)
  const goalStatuses = hasDepthGoal ? basicPosture.map(goalStatus) : []
  const reachedDepthGoal = goalStatuses.filter((status) => status === '도달').length
  const evaluatedDepth = reachedDepthGoal + goalStatuses.filter((status) => status === '미달').length
  const borderlineDepth = goalStatuses.filter((status) => status === '수평 경계').length
  const missingDepth = goalStatuses.filter((status) => status === '측정 불가').length
  const depthScore = evaluatedDepth ? Math.round(100 * reachedDepthGoal / evaluatedDepth) : null
  const improvement = captureWarning ? [] : improvementPoints(reps, basicPosture, goalStatus)
  const depthComparison = result.analysis?.depth_correction
  const strategySummary = Object.entries({ neutral: '중간', hip_bias: '고관절 쪽', knee_bias: '무릎 쪽' })
    .map(([key, label]) => [label, basicPosture.filter((rep) => rep.side_view?.strategy === key).length])
    .filter(([, count]) => count > 0).map(([label, count]) => `${label} ${count}회`).join(' · ')
  const depthRange = measuredDepths.length
    ? `${Math.min(...measuredDepths).toFixed(1)}–${Math.max(...measuredDepths).toFixed(1)}°`
    : '측정 보류'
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
            note: evaluatedDepth ? `목표 ${reachedDepthGoal}/${evaluatedDepth}회 도달` : null,
            unavailableLabel: borderlineDepth && !evaluatedDepth ? '판정 보류' : undefined,
          }} />
      ) : (
        <h1 className="result-rep-count">{numberLabel(result.rep_count ?? (reps.length || null), '회')}</h1>
      )}

      <section className="surface analysis-card result-feedback">
        <ResultHeading icon="feedback">이번 세트의 피드백</ResultHeading>
        {improvement.length > 0 ? (
          <div>
            <p className="muted">개선 포인트 {improvement.length}개</p>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
              {improvement.map(({ icon, text }) => (
                <li key={text}>
                  <span aria-hidden="true" style={{ color: '#946016', marginInlineEnd: '.55em' }}>{icon}</span>{text}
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
        <PracticeComparison previous={result.analysis?.previous_depth} focus={result.analysis?.practice_focus}
          basicPosture={basicPosture} depth={{
            goal: depthGoal, parallel: parallelGoal, goalStatus,
            reached: reachedDepthGoal, evaluated: evaluatedDepth, score: depthScore,
          }} />
        <DepthComparison key={result.set_id} comparison={depthComparison}
          setId={result.set_id} loadFrame={loadCorrectionFrame} />
        {!depthComparison && (
          <section className="surface analysis-card">
            <ResultHeading icon="target">이번 세트 자세 비교</ResultHeading>
            <PostureCorrection focus={selectPostureCorrection(basicPosture, depthScore)} posture={basicPosture} reps={reps} />
          </section>
        )}
        {!captureWarning && !showComparison && (
          <p className="muted">
            {comparisonValues ? '이번 세트와 기준에서 함께 비교할 수 있는 지표가 없어요.' : '개인 기준이 생기면 이번 세트와 비교할 수 있어요.'}
          </p>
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
        {(reps.length > 0 || basicPosture.length > 0) && (
          <SideAnalysis key={result.set_id} reps={reps} basicPosture={basicPosture} goalStatus={goalStatus}
            captureWarning={captureWarning}
            depthOverview={basicPosture.length > 0 && (
              <div className="depth-overview">
                <span>깊이 목표 · {goalLabel}</span>
                {borderlineDepth > 0 && <small>수평 경계 {borderlineDepth}회</small>}
                {missingDepth > 0 && <small>측정되지 않음 {missingDepth}회</small>}
              </div>
            )}>
            {basicPosture.length > 0 && <details className="angle-note">
              <summary>세트 전체 각도와 판정 기준</summary>
              <p>{parallelGoal
                ? `최저점 허벅지 기울기 ${describeSideAngles(basicPosture, 'thigh_below_horizontal_deg')}`
                : `최저점 무릎 굴곡 ${depthRange}`}</p>
              <p>최저점 몸통 기울기 · {describeSideAngles(basicPosture, 'trunk_lean_deg')}</p>
              <p>최저점 정강이 기울기 · {describeSideAngles(basicPosture, 'shank_lean_deg')}</p>
              {parallelGoal && <p>허벅지가 수평보다 아래면 양수예요. 수평에서 ±3° 이내인 반복은 달성률 계산에서 제외해요.</p>}
              {strategySummary && <p>동작 전략 · {strategySummary} (−10°~+10°는 중간 전략)</p>}
            </details>}
          </SideAnalysis>
        )}
      </div>
    </>
  )
}
