import { numberLabel } from '../core/format.js'
import { summarizeConsistency } from './consistency.js'
import PostureReview from './PostureReview.jsx'
import { depthGoalStatus, describeSideAngles } from './postureScore.js'
import { baselineMedians, captureWarningMessage, compareWithBaseline, firstFeedback } from './report.js'

// Matches MIN_REPS_FOR_TREND in the personalization algorithm.
const minRepsForTrend = 4
const trendDescriptions = {
  '기준 범위와 유사': '초반과 후반의 동작 차이가 작았어요.',
  '일부 변화 관찰': '초반과 후반의 동작에 일부 변화가 있었어요.',
  '변화 확인 필요': '초반과 후반의 동작 차이를 확인해 보세요.',
  '큰 변화 관찰': '초반과 후반의 동작 차이가 컸어요.',
}
const repetitionMetrics = [
  { key: 'min_knee_angle', label: '최저 무릎 각도', unit: '°', digits: 1 },
  { key: 'max_torso_angle', label: '최대 상체 기울기', unit: '°', digits: 1 },
  { key: 'range_of_motion', label: '동작 범위', unit: '°', digits: 1 },
  { key: 'duration_sec', label: '소요 시간', unit: '초', digits: 2 },
  { key: 'descent_duration_sec', label: '하강 시간', unit: '초', digits: 2 },
  { key: 'ascent_duration_sec', label: '상승 시간', unit: '초', digits: 2 },
]
const qualityLabels = { evaluated: '평가 완료', caution: '주의', abstain: '평가 보류' }
const resultIconPaths = {
  feedback: 'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-4 3v-3a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm2 5h10M7 13h6',
  target: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-5 0a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm-4 0h.01',
  overview: 'M4 19h16M7 16v-4m5 4V8m5 8V5',
  comparison: 'M4 8h15m-3-3 3 3-3 3M20 16H5m3-3-3 3 3 3',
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

export default function SetResultScreen({ result, setNumber, demo, target, baseline }) {
  const { reps, feedback, personalization_report: personalization } = result
  const trend = personalization?.performance?.within_set_trend ?? result.verdict?.within_set_trend
  const repsNeededForTrend = minRepsForTrend - (trend?.repetitions ?? result.rep_count ?? reps.length)
  let trendMessage = trend?.status
  if (trend?.available) {
    trendMessage = trendDescriptions[trend.status] ?? trend.status ?? '초반과 후반의 동작을 비교했어요.'
  } else if (trend?.available === false && repsNeededForTrend > 0) {
    trendMessage = `앞으로 ${repsNeededForTrend}회 더해서 내 자세의 추세를 보세요!`
  }
  const reportFeatures = personalization?.baseline?.features
  const comparisonValues = reportFeatures
    ? baselineMedians(reportFeatures)
    : result.verdict?.reference ?? baseline?.values
  const isPreset = personalization?.baseline_profile === 'default_profile'
    || personalization?.baseline?.profile_type === 'default_seed_reference'
    || (!reportFeatures && baseline?.source === 'preset')
  const tip = isPreset ? null : firstFeedback(feedback)
  const comparisonTitle = '개인 기준과 비교'
  const captureWarning = !isPreset && (result.verdict?.capture_warning || Boolean(personalization?.capture_warnings?.length))
  const comparisons = compareWithBaseline(reps, comparisonValues)
  const isBaselineSet = baseline?.set_id != null && String(baseline.set_id) === String(result.set_id)
  const showComparison = !isPreset && !isBaselineSet && !captureWarning && comparisons.length > 0
  const needsCaptureMessage = !isBaselineSet && captureWarning && tip?.metric !== 'recording_setup'
  const columns = repetitionMetrics.filter(({ key }) => reps.some((rep) => Number.isFinite(rep[key])))
  const hasQuality = reps.some((rep) => qualityLabels[rep.quality_status])
  const hasRepScores = !isPreset && !captureWarning && reps.some((rep) => Number.isFinite(rep.performance_change_score))
  const basicPosture = result.analysis?.basic_posture ?? []
  const consistencyMetrics = [
    { label: '최저점 무릎 굴곡', unit: '°', digits: 1,
      values: basicPosture.map((rep) => ({ id: rep.rep_id, value: rep.knee_flexion_deg })) },
    ...[['하강 시간', 'descent_duration_sec'], ['상승 시간', 'ascent_duration_sec']].map(([label, key]) => ({
      label, unit: '초', digits: 2,
      values: reps.map((rep, index) => ({ id: rep.rep_index ?? rep.rep_id ?? index + 1,
        value: rep[key] > 0 ? rep[key] : null })),
    })),
  ]
  const measuredDepths = basicPosture.map((rep) => rep.knee_flexion_deg).filter(Number.isFinite)
  const depthGoal = result.analysis?.depth_goal_deg
  const parallelGoal = result.analysis?.parallel_goal === true || (!demo && !Number.isFinite(depthGoal))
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
  const hasRestTime = Number.isFinite(rest) && rest >= 0
  const roundedRest = hasRestTime ? Math.round(rest / 10) * 10 : 0
  const restMinutes = Math.floor(roundedRest / 60)
  const restSeconds = roundedRest % 60
  const nextTarget = result.next_target_reps
  const hasRestDecision = hasRestTime || Boolean(personalization?.rest_recommendation
    ?? personalization?.feedback?.rest_feedback ?? result.recommendation?.reason)
  const nextWorkout = personalization?.set_recommendation ?? personalization?.feedback?.next_session?.sets
  const nextWorkoutSets = nextWorkout?.recommended_sets

  return (
    <>
      <header className="screen-header">
        <p className="muted">{result.set_number ?? setNumber}세트 결과{demo && (personalization ? ' · 팀 분석 예시' : ' · 예시 데이터')}</p>
        <h1>{numberLabel(result.rep_count ?? (reps.length || null), '회')} <small>/ 목표 {numberLabel(result.target_reps ?? target, '회')}</small></h1>
      </header>

      <section className="surface analysis-card result-feedback">
        <ResultHeading icon="feedback">이번 세트의 피드백</ResultHeading>
        {tip ? (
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
                <h3>휴식 시간</h3>
                <strong className="result-feedback-value">
                  {(restMinutes > 0 || restSeconds === 0) && <>{restMinutes}<span className="result-feedback-unit">분</span></>}
                  {restMinutes > 0 && restSeconds > 0 && ' '}
                  {restSeconds > 0 && <>{restSeconds}<span className="result-feedback-unit">초</span></>}
                </strong>
              </>
            ) : (
              <>
                <h3>휴식 추천 보류</h3>
                <span className="muted">분석이 충분하지 않습니다</span>
              </>
            )}
          </section>
        )}
        <section className="result-feedback-part">
          <h3>다음 운동 세트 수</h3>
          <strong className="result-feedback-value">
            {Number.isInteger(nextWorkoutSets) ? <>{nextWorkoutSets}<span className="result-feedback-unit">세트</span></> : '-'}
          </strong>
        </section>
      </section>

      {result.baseline_notice ? (
        <p className="notice notice--error result-baseline-notice">{result.baseline_notice}</p>
      ) : isBaselineSet ? (
        <p className="notice result-baseline-notice">이번 세트를 기준으로 삼았어요. 다음 세트부터 차이를 확인할 수 있어요.</p>
      ) : !captureWarning && !showComparison && (
        <p className="muted result-baseline-notice">
          {comparisonValues ? '이번 세트와 기준에서 함께 비교할 수 있는 지표가 없어요.' : '개인 기준이 생기면 이번 세트와 비교할 수 있어요.'}
        </p>
      )}

      <div className="screen-stack set-result-content">
        {reps.length > 0 && (
          <ResultDetails icon="overview" title="반복 일관성">
            <p className="muted">대표 편차는 각 반복이 세트 중앙값에서 벗어난 크기의 중앙값(MAD)입니다. 자세 점수와 별도로 표시합니다.</p>
            <p className="muted">이 세트의 중앙값과 비교합니다. 같은 깊이와 속도를 의도한 세트에서 비교해 보세요.</p>
            {consistencyMetrics.map(({ label, unit, digits, values }) => {
              const { count, mad, center, differences } = summarizeConsistency(values)
              return (
                <section key={label}>
                  <h3>{label} · 측정 {count}/{reps.length}회</h3>
                  {mad === null ? <p>비교 보류 · 유효 측정 2회 이상 필요</p> : (
                    <>
                      <p>중앙값 {numberLabel(center, unit, digits)} · 대표 편차 {numberLabel(mad, unit, digits)}</p>
                      <ul>
                        {differences.map(({ id, delta }) => (
                          <li key={id}>{id}회 · {delta.toFixed(digits) > 0 ? '+' : ''}{numberLabel(delta, unit, digits)}</li>
                        ))}
                      </ul>
                    </>
                  )}
                </section>
              )
            })}
          </ResultDetails>
        )}
        {!demo && basicPosture.length > 0 && (
          <PostureReview key={result.set_id} repetitions={basicPosture}
            depth={{
              score: depthScore,
              note: !hasDepthGoal ? '깊이 목표 미설정' : `${goalLabel} · 도달 ${reachedDepthGoal}/${evaluatedDepth}회${parallelGoal ? ` · 수평 경계 ${borderlineDepth}회` : ''} · 측정 불가 ${missingDepth}회`,
              unavailableLabel: borderlineDepth && !evaluatedDepth ? '판정 보류' : undefined,
            }} />
        )}
        {basicPosture.length > 0 && (
          <ResultDetails icon="target" title="기본 자세 평가 · 측면 영상">
            <p>총 반복 {basicPosture.length}회 · {parallelGoal
              ? `최저점 허벅지 기울기 ${describeSideAngles(basicPosture, 'thigh_below_horizontal_deg')}`
              : `최저점 무릎 굴곡 ${depthRange}`}</p>
            {hasDepthGoal ? (
              <p>{goalLabel} · {depthScore !== null
                ? `달성 ${reachedDepthGoal}/${evaluatedDepth}회 (${depthScore}%)`
                : '달성률 보류'}{parallelGoal && ` · 수평 경계 ${borderlineDepth}회`} · 측정 불가 {missingDepth}회</p>
            ) : <p className="muted">깊이 측정 {measuredDepths.length}/{basicPosture.length}회</p>}
            {parallelGoal && <p className="muted">허벅지 기울기는 수평 아래가 양수예요. ±3° 이내는 시험 경계 구간으로, 달성률 계산에서 제외해요.</p>}
            {strategySummary && <p className="muted">동작 전략 · {strategySummary} (−10°~+10°는 중간 전략)</p>}
            <p className="muted">최저점 각도 · 몸통 {describeSideAngles(basicPosture, 'trunk_lean_deg')}
              {' · 정강이 '}{describeSideAngles(basicPosture, 'shank_lean_deg')}</p>
            <ul>
              {basicPosture.map((rep) => (
                <li key={rep.rep_id}>
                  {rep.rep_id}회 · 최저점 무릎 굴곡 {Number.isFinite(rep.knee_flexion_deg)
                    ? numberLabel(rep.knee_flexion_deg, '°', 1) : '측정 보류'}
                  {hasDepthGoal && ` · ${parallelGoal ? '허벅지 기울기 ' + numberLabel(goalValue(rep), '°', 1) + ' · ' : ''}${goalStatus(rep)}`}
                  {rep.side_view && (
                    <div className="muted">
                      <div>최저점 몸통−정강이: {numberLabel(rep.side_view.trunk_shank_deg, '°', 1)}
                      </div>
                      {rep.side_view.ascent_trunk_delta_deg >= 10 && (
                        <div>상승 초반 상체 숙임 관찰 · +{numberLabel(rep.side_view.ascent_trunk_delta_deg, '°', 1)} (시험 기준)</div>
                      )}
                      <details>
                      <summary>각도 상세</summary>
                      <div>최저점 몸통 기울기: {numberLabel(rep.side_view.trunk_lean_deg, '°', 1)}</div>
                      <div>최저점 정강이 기울기: {numberLabel(rep.side_view.shank_lean_deg, '°', 1)}</div>
                      <div>상승 초반 몸통 기울기 변화 (+ 앞으로 숙임, − 세워짐): {numberLabel(rep.side_view.ascent_trunk_delta_deg, '°', 1)}</div>
                      <div>시작 대비 종료 내각 차이 · 무릎 {numberLabel(rep.side_view.knee_return_delta_deg, '°', 1)}
                        {' · 몸통–허벅지 '}{numberLabel(rep.side_view.hip_return_delta_deg, '°', 1)}</div>
                      </details>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </ResultDetails>
        )}
        {Number.isFinite(nextTarget) && (
          <section className="rest-card">
            <div><ResultHeading icon="target">다음 세트 목표</ResultHeading><strong>{numberLabel(nextTarget, '회')}</strong></div>
          </section>
        )}
        {(trendMessage || qualityMessage) && (
          <section className="surface analysis-card">
            <ResultHeading icon="overview">세트 분석 요약</ResultHeading>
            <div className="result-metrics">
              {trendMessage && <div><span>세트 내 변화</span><strong>{trendMessage}</strong></div>}
              {qualityMessage && <div><span>반복 분석 품질</span><strong>{qualityMessage}</strong></div>}
            </div>
          </section>
        )}

        {showComparison && (
          <ResultDetails icon="comparison" title={comparisonTitle}>
            {Number.isFinite(personalization?.baseline?.baseline_reps) && (
              <p className="muted">기준 {personalization.baseline.baseline_reps}회와 이번 세트 {reps.length}회의 중앙값을 비교해요.</p>
            )}
            <div className="report-table-scroll" tabIndex={0} role="region" aria-label={comparisonTitle}>
              <table className="rep-table report-table">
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
          {reps.length > 0 ? (
            <div className="report-table-scroll" tabIndex={0} role="region" aria-label="반복별 분석표">
              <table className="rep-table report-table">
                <thead>
                  <tr>
                    <th scope="col">반복</th>
                    {columns.map(({ key, label }) => <th key={key} scope="col">{label}</th>)}
                    {hasQuality && <th scope="col">평가 상태</th>}
                    {hasRepScores && <th scope="col">변화 점수 / 100</th>}
                  </tr>
                </thead>
                <tbody>
                  {reps.map((rep, index) => (
                    <tr key={rep.rep_index ?? index}>
                      <th scope="row">{rep.rep_index ?? index + 1}회</th>
                      {columns.map(({ key, unit, digits }) => <td key={key}>{numberLabel(rep[key], unit, digits)}</td>)}
                      {hasQuality && <td>{qualityLabels[rep.quality_status] ?? '—'}</td>}
                      {hasRepScores && <td>{numberLabel(rep.performance_change_score, '', 1)}</td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <p className="muted report-help">표시할 반복별 결과가 없어요.</p>}
        </ResultDetails>
      </div>
    </>
  )
}
