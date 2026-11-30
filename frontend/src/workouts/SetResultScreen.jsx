import { numberLabel, timeLabel } from '../core/format.js'
import { effortLabels } from './constants.js'
import { compareWithBaseline, compareWithPersonalization, firstFeedback } from './report.js'

// Matches MIN_REPS_FOR_TREND in the personalization algorithm.
const minRepsForTrend = 4

function differenceLabel({ current, reference, unit, digits }) {
  const rounded = Number((current - reference).toFixed(digits))
  if (rounded === 0) return numberLabel(0, unit, digits)
  return (rounded > 0 ? '+' : '−') + numberLabel(Math.abs(rounded), unit, digits)
}

export default function SetResultScreen({ result, setNumber, demo, target, rpe, baseline }) {
  const { reps, feedback, personalization_report: personalization } = result
  const trend = personalization?.performance.within_set_trend ?? result.verdict?.within_set_trend
  const repsNeededForTrend = minRepsForTrend - (trend?.repetitions ?? result.rep_count ?? reps.length)
  const trendMessage = trend?.available === false && (
    repsNeededForTrend > 0 ? `앞으로 ${repsNeededForTrend}회 더해서 내 자세의 추세를 보세요!` : trend.status
  )
  const tip = firstFeedback(feedback)
  const hasServerReference = result.verdict && Object.hasOwn(result.verdict, 'reference')
  const comparisonBaseline = hasServerReference ? { values: result.verdict.reference } : baseline
  const captureWarning = Boolean(result.verdict?.capture_warning)
  const comparisons = personalization
    ? compareWithPersonalization(reps, personalization)
    : compareWithBaseline(reps, comparisonBaseline)
  const isBaselineSet = !personalization && baseline?.set_id != null && String(baseline.set_id) === String(result.set_id) && !result.verdict?.reference
  const hasKneeAngle = !personalization && reps.some((rep) => Number.isFinite(rep.min_knee_angle))
  const hasThighAngle = !personalization && reps.some((rep) => Number.isFinite(rep.min_thigh_angle))
  const effort = result.rpe ?? rpe
  const effortLabel = effortLabels[effort - 1]

  return (
    <>
      <header className="screen-header">
        <p className="muted">{result.set_number ?? setNumber}세트 결과{personalization ? ' · 팀 분석 예시' : demo ? ' · 예시 데이터' : ''}</p>
        <h1>{numberLabel(result.rep_count ?? (reps.length || null), '회')} <small>/ 목표 {numberLabel(result.target_reps ?? target, '회')}</small></h1>
        {personalization ? (
          <p className="muted">팀 예시의 피로도 입력 {numberLabel(personalization.fatigue.subjective_input)} / 10점</p>
        ) : effort != null && <p className="muted">피로도 {effort}점{effortLabel ? ` · ${effortLabel}` : ''}</p>}
      </header>

      <div className="screen-stack">
        <section className="rest-card">
          <div><p>추천 휴식</p><strong>{timeLabel(result.recommended_rest_seconds)}</strong></div>
          {Number.isFinite(result.next_target_reps) && (
            <div><p>다음 세트 목표</p><strong>{numberLabel(result.next_target_reps, '회')}</strong></div>
          )}
        </section>
        {result.recommendation?.reason && <p className="muted">{result.recommendation.reason}</p>}
        {result.baseline_notice && <p className="notice notice--error">{result.baseline_notice}</p>}
        {!personalization && trend && (
          <section className="surface analysis-card">
            <h2>세트 내 추세</h2>
            {trend.available
              ? <p>초반 대비 후반 변화 점수 {numberLabel(trend.score, '', 1)} / 100</p>
              : <p className="muted">{trendMessage}</p>}
          </section>
        )}

        {personalization && (
          <section className="surface analysis-card">
            <h2>개인화 분석 요약</h2>
            <div className="result-metrics">
              <div><span>동작 변화 점수</span><strong>{numberLabel(personalization.performance.performance_change_score, '', 1)} / 100</strong></div>
              <div><span>피로도 종합 점수</span><strong>{numberLabel(personalization.fatigue.score, '', 2)} / 100</strong></div>
            </div>
            <p className="muted">{personalization.rest_recommendation.explanation}</p>
            {trendMessage && <p className="muted">{trendMessage}</p>}
            {personalization.capture_warnings.length > 0 && (
              <p className="notice notice--error">기준 영상과 차이가 커요. 같은 위치와 각도에서 촬영했는지 확인해 주세요.</p>
            )}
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
          {captureWarning && <p className="notice notice--error">기준 영상과 차이가 커요. 같은 위치와 각도에서 촬영했는지 확인해 주세요.</p>}
          {personalization && (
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
          {!isBaselineSet && comparisons.length === 0 && (
            <p className="muted">{baseline ? '이번 세트와 기준에서 함께 비교할 수 있는 지표가 없어요.' : '개인 기준이 생기면 이번 세트와 비교할 수 있어요.'}</p>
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
                    {hasKneeAngle && <th scope="col">최저 무릎 각도</th>}
                    {hasThighAngle && <th scope="col">최저 허벅지 각도</th>}
                    {personalization && <th scope="col">동작 범위</th>}
                    <th scope="col">소요 시간</th>
                  </tr>
                </thead>
                <tbody>
                  {reps.map((rep, index) => (
                    <tr key={rep.rep_index ?? index}>
                      <th scope="row">{rep.rep_index ?? index + 1}회</th>
                      {hasKneeAngle && <td>{numberLabel(rep.min_knee_angle, '°', 1)}</td>}
                      {hasThighAngle && <td>{numberLabel(rep.min_thigh_angle, '°', 1)}</td>}
                      {personalization && <td>{numberLabel(rep.range_of_motion, '°', 1)}</td>}
                      <td>{numberLabel(rep.duration_sec, '초', 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <p className="muted report-help">표시할 반복별 결과가 없어요.</p>}
        </details>
      </div>
    </>
  )
}
