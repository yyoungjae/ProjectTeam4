import { numberLabel, timeLabel } from '../core/format.js'
import { effortLabels } from './constants.js'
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

function differenceLabel({ current, reference, unit, digits }) {
  const rounded = Number((current - reference).toFixed(digits))
  if (rounded === 0) return numberLabel(0, unit, digits)
  return (rounded > 0 ? '+' : '−') + numberLabel(Math.abs(rounded), unit, digits)
}

export default function SetResultScreen({ result, setNumber, demo, target, rpe, baseline }) {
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
  const columns = repetitionMetrics.filter(({ key }) => reps.some((rep) => Number.isFinite(rep[key])))
  const hasQuality = reps.some((rep) => qualityLabels[rep.quality_status])
  const effort = personalization?.fatigue?.subjective_input ?? result.rpe ?? rpe
  const effortLabel = effortLabels[effort - 1]
  const changeScore = personalization?.performance?.performance_change_score ?? result.change_score
  const fatigueScore = personalization?.fatigue?.score
  const quality = personalization?.quality_summary
  const rest = result.recommended_rest_seconds
  const nextTarget = result.next_target_reps
  const hasRestCard = Number.isFinite(rest) || Number.isFinite(nextTarget)
  const restMessage = personalization?.feedback?.rest_feedback?.message
    ?? personalization?.rest_recommendation?.explanation ?? result.recommendation?.reason
  const nextWorkout = personalization?.set_recommendation ?? personalization?.feedback?.next_session?.sets

  return (
    <>
      <header className="screen-header">
        <p className="muted">{result.set_number ?? setNumber}세트 결과{demo && (personalization ? ' · 팀 분석 예시' : ' · 예시 데이터')}</p>
        <h1>{numberLabel(result.rep_count ?? (reps.length || null), '회')} <small>/ 목표 {numberLabel(result.target_reps ?? target, '회')}</small></h1>
        {demo && Number.isFinite(personalization?.fatigue?.subjective_input) ? (
          <p className="muted">팀 예시의 피로도 입력 {numberLabel(personalization.fatigue.subjective_input)} / 10점</p>
        ) : effort != null && <p className="muted">피로도 {effort}점{effortLabel ? ` · ${effortLabel}` : ''}</p>}
      </header>

      <div className="screen-stack">
        {hasRestCard && (
          <section className="rest-card">
            {Number.isFinite(rest) && <div><p>추천 휴식</p><strong>{timeLabel(rest)}</strong></div>}
            {Number.isFinite(nextTarget) && <div><p>다음 세트 목표</p><strong>{numberLabel(nextTarget, '회')}</strong></div>}
          </section>
        )}
        {restMessage && (
          <section className="surface analysis-card">
            {!Number.isFinite(rest) && <h2>휴식 추천 보류</h2>}
            <p className="muted">{restMessage}</p>
          </section>
        )}
        {result.baseline_notice && <p className="notice notice--error">{result.baseline_notice}</p>}
        {(trend?.available || trendMessage) && (
          <section className="surface analysis-card">
            <h2>세트 내 추세</h2>
            {trend.available
              ? <p>초반 대비 후반 변화 점수 {numberLabel(trend.score, '', 1)} / 100</p>
              : <p className="muted">{trendMessage}</p>}
          </section>
        )}

        {(Number.isFinite(changeScore) || Number.isFinite(fatigueScore) || quality) && (
          <section className="surface analysis-card">
            <h2>개인화 분석 요약</h2>
            <div className="result-metrics">
              {Number.isFinite(changeScore) && <div><span>동작 변화 점수{captureWarning ? ' · 참고용' : ''}</span><strong>{numberLabel(changeScore, '', 1)} / 100</strong></div>}
              {Number.isFinite(fatigueScore) && <div><span>피로도 종합 점수</span><strong>{numberLabel(fatigueScore, '', 2)} / 100</strong></div>}
              {quality && (
                <div>
                  <span>반복 분석 품질</span>
                  <strong>평가 {quality.evaluated ?? 0}회 · 주의 {quality.caution ?? 0}회 · 보류 {quality.abstained ?? 0}회</strong>
                </div>
              )}
            </div>
          </section>
        )}

        <section className="surface analysis-card">
          <h2>이번 세트의 피드백</h2>
          {tip ? (
            <div>
              <strong>{tip.title}</strong>
              {tip.message && <p className="muted report-help">{tip.message}</p>}
            </div>
          ) : <p className="muted">이번 세트에 표시할 피드백이 없어요.</p>}
        </section>

        <section className="surface analysis-card">
          <h2>개인 기준과 비교</h2>
          {!isBaselineSet && captureWarning && <p className="notice notice--error">기준 영상과 차이가 커요. 같은 위치와 각도에서 촬영했는지 확인해 주세요.</p>}
          {!isBaselineSet && !captureWarning && Number.isFinite(personalization?.baseline?.baseline_reps) && (
            <p className="muted">기준 {personalization.baseline.baseline_reps}회와 이번 세트 {reps.length}회의 중앙값을 비교해요.</p>
          )}
          {isBaselineSet && <p className="muted">이번 세트를 기준으로 삼았어요. 다음 세트부터 차이를 확인할 수 있어요.</p>}
          {!isBaselineSet && !captureWarning && comparisons.length > 0 && (
            <div className="report-table-scroll">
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
          )}
          {!isBaselineSet && !captureWarning && comparisons.length === 0 && (
            <p className="muted">{comparisonValues ? '이번 세트와 기준에서 함께 비교할 수 있는 지표가 없어요.' : '개인 기준이 생기면 이번 세트와 비교할 수 있어요.'}</p>
          )}
        </section>

        <details className="surface report-details">
          <summary>반복별 분석 보기</summary>
          {reps.length > 0 ? (
            <div className="report-table-scroll">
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
        </details>
        {(Number.isInteger(nextWorkout?.recommended_sets) || nextWorkout?.status) && (
          <section className="surface analysis-card">
            <h2>다음 운동 세트 수</h2>
            {Number.isInteger(nextWorkout.recommended_sets) && <strong>{nextWorkout.recommended_sets}세트</strong>}
            {nextWorkout.status && <p className="muted">{nextWorkout.status}</p>}
          </section>
        )}
      </div>
    </>
  )
}
