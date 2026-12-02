import { numberLabel } from '../core/format.js'
import { baselineMedians, compareWithBaseline, firstFeedback } from './report.js'

// Matches MIN_REPS_FOR_TREND in the personalization algorithm.
const minRepsForTrend = 4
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

function differenceLabel({ current, reference, unit, digits }) {
  const rounded = Number((current - reference).toFixed(digits))
  if (rounded === 0) return numberLabel(0, unit, digits)
  return (rounded > 0 ? '+' : '−') + numberLabel(Math.abs(rounded), unit, digits)
}

export default function SetResultScreen({ result, setNumber, demo, target, baseline }) {
  const { reps, feedback, personalization_report: personalization } = result
  const trend = personalization?.performance?.within_set_trend ?? result.verdict?.within_set_trend
  const repsNeededForTrend = minRepsForTrend - (trend?.repetitions ?? result.rep_count ?? reps.length)
  const trendMessage = trend?.available === false && (
    repsNeededForTrend > 0 ? `앞으로 ${repsNeededForTrend}회 더해서 내 자세의 추세를 보세요!` : trend.status
  )
  const tip = firstFeedback(feedback)
  const reportFeatures = personalization?.baseline?.features
  const comparisonValues = reportFeatures
    ? baselineMedians(reportFeatures)
    : result.verdict?.reference ?? baseline?.values
  const captureWarning = result.verdict?.capture_warning || Boolean(personalization?.capture_warnings?.length)
  const comparisons = compareWithBaseline(reps, comparisonValues)
  const isBaselineSet = baseline?.set_id != null && String(baseline.set_id) === String(result.set_id)
  const showComparison = !isBaselineSet && !captureWarning && comparisons.length > 0
  const needsCaptureMessage = !isBaselineSet && captureWarning && tip?.metric !== 'recording_setup'
  const columns = repetitionMetrics.filter(({ key }) => reps.some((rep) => Number.isFinite(rep[key])))
  const hasQuality = reps.some((rep) => qualityLabels[rep.quality_status])
  const changeScore = personalization?.performance?.performance_change_score ?? result.change_score
  const fatigueScore = personalization?.fatigue?.score
  const quality = personalization?.quality_summary
  const showChangeScore = !captureWarning && Number.isFinite(changeScore)
  const showTrendScore = trend?.available && Number.isFinite(trend.score)
  const rest = result.recommended_rest_seconds
  const hasRestTime = Number.isFinite(rest) && rest >= 0
  const nextTarget = result.next_target_reps
  const restMessage = personalization?.feedback?.rest_feedback?.message
    ?? personalization?.rest_recommendation?.explanation ?? result.recommendation?.reason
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
          <p className="notice notice--error">기준 영상과 차이가 커요. 같은 위치와 각도에서 촬영했는지 확인해 주세요.</p>
        )}
        {(hasRestTime || restMessage) && (
          <section className="result-feedback-part">
            {hasRestTime ? (
              <>
                <h3>휴식 시간</h3>
                <strong className="result-feedback-value">{Number((rest / 60).toFixed(1))}분</strong>
              </>
            ) : (
              <>
                <h3>휴식 추천 보류</h3>
                <span className="muted">분석이 충분하지 않습니다</span>
              </>
            )}
          </section>
        )}
        {Number.isInteger(nextWorkoutSets) && (
          <section className="result-feedback-part">
            <h3>다음 운동 세트 수</h3>
            <strong className="result-feedback-value">{nextWorkoutSets}세트</strong>
          </section>
        )}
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

      <div className="screen-stack set-result-grid">
        {Number.isFinite(nextTarget) && (
          <section className="rest-card">
            <div><ResultHeading icon="target">다음 세트 목표</ResultHeading><strong>{numberLabel(nextTarget, '회')}</strong></div>
          </section>
        )}
        {(showTrendScore || trendMessage || showChangeScore || Number.isFinite(fatigueScore) || quality) && (
          <section className="surface analysis-card">
            <ResultHeading icon="overview">세트 분석 요약</ResultHeading>
            <div className="result-metrics">
              {showTrendScore && <div><span>초반 대비 후반 변화</span><strong>{numberLabel(trend.score, '', 1)} / 100</strong></div>}
              {trendMessage && <p className="muted result-metric-wide">{trendMessage}</p>}
              {showChangeScore && <div><span>동작 변화 점수</span><strong>{numberLabel(changeScore, '', 1)} / 100</strong></div>}
              {Number.isFinite(fatigueScore) && <div><span>피로도 종합 점수</span><strong>{numberLabel(fatigueScore, '', 2)} / 100</strong></div>}
              {quality && (
                <div className="result-metric-wide">
                  <span>반복 분석 품질</span>
                  <strong>평가 {quality.evaluated ?? 0}회 · 주의 {quality.caution ?? 0}회 · 보류 {quality.abstained ?? 0}회</strong>
                </div>
              )}
            </div>
          </section>
        )}

        {showComparison && (
          <section className="surface analysis-card">
            <ResultHeading icon="comparison">개인 기준과 비교</ResultHeading>
            {Number.isFinite(personalization?.baseline?.baseline_reps) && (
              <p className="muted">기준 {personalization.baseline.baseline_reps}회와 이번 세트 {reps.length}회의 중앙값을 비교해요.</p>
            )}
            <div className="report-table-scroll" tabIndex={0} role="region" aria-label="개인 기준 비교표">
              <table className="rep-table report-table">
                <thead>
                  <tr><th scope="col">지표</th><th scope="col">내 기준</th><th scope="col">이번 세트</th><th scope="col">차이</th></tr>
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
          </section>
        )}
      </div>

      <section className="surface analysis-card result-repetitions">
        <ResultHeading icon="repetitions">반복별 분석</ResultHeading>
        {reps.length > 0 ? (
          <div className="report-table-scroll" tabIndex={0} role="region" aria-label="반복별 분석표">
            <table className="rep-table report-table">
              <thead>
                <tr>
                  <th scope="col">반복</th>
                  {columns.map(({ key, label }) => <th key={key} scope="col">{label}</th>)}
                  {hasQuality && <th scope="col">평가 상태</th>}
                </tr>
              </thead>
              <tbody>
                {reps.map((rep, index) => (
                  <tr key={rep.rep_index ?? index}>
                    <th scope="row">{rep.rep_index ?? index + 1}회</th>
                    {columns.map(({ key, unit, digits }) => <td key={key}>{numberLabel(rep[key], unit, digits)}</td>)}
                    {hasQuality && <td>{qualityLabels[rep.quality_status] ?? '—'}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <p className="muted report-help">표시할 반복별 결과가 없어요.</p>}
      </section>
    </>
  )
}
