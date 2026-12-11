import { useState } from "react"
import { dateLabel, numberLabel } from "../core/format.js"
import { getSessionId } from "./session.js"
import { WorkoutList } from "./components.jsx"
import { baselineMetrics } from "./report.js"
import BaselineMotion from "./BaselineMotion.jsx"

export default function HomeScreen({
  pending,
  loading,
  startWorkout,
  active,
  baseline,
  rebuildBaseline,
  go,
  history,
  openWorkout,
}) {
  const [showMotion, setShowMotion] = useState(false)
  const baselineValues = baseline?.values ?? baseline
  const availableMetrics = baselineMetrics.filter(({ key }) => Number.isFinite(baselineValues?.[key]))

  return (
    <div className="screen-stack">
      <header className="screen-header">
        <p className="muted">오늘도 스쿼트 해볼까요?</p>
      </header>
      <section className="hero-card">
        <h2>나의 운동 영상을 업로드하고 피드백을 확인하세요</h2>
        <button className="coach-button coach-button--light" type="button" disabled={pending || loading} onClick={startWorkout}>
          {pending ? '불러오는 중…' : getSessionId(active) != null ? '운동 이어하기' : '운동 시작'}
        </button>
      </section>
      <section className="surface screen-stack">
        <div>
          <div className="baseline-heading">
            <h2>나의 기준 동작</h2>
            {availableMetrics.length > 0 && (
              <button className="text-button" type="button" aria-expanded={showMotion}
                aria-controls="baseline-motion" onClick={() => setShowMotion(!showMotion)}>
                {showMotion ? '접기' : '시각화'}
              </button>
            )}
          </div>
          <p className="muted">{baseline?.source === 'preset' ? '기본 기준 자세를 사용하고 있어요.' : baseline ? dateLabel(baseline.created_at) + '에 만든 기준이에요.' : '기준으로 쓸 운동을 먼저 완료해 주세요.'}</p>
        </div>
        {availableMetrics.length > 0 && (
          <div id="baseline-motion" hidden={!showMotion}>
            {showMotion && <BaselineMotion key={baseline.set_id ?? baseline.created_at} values={baselineValues} />}
          </div>
        )}
        {availableMetrics.length > 0 && (
          <dl className="baseline-metrics">
            {availableMetrics.map(({ key, label, unit, digits }) => (
              <div key={key}>
                <dt className={key === 'mean_torso_angle' || key === 'bottom_torso_angle' ? 'baseline-metric-label--compact' : undefined}>
                  {key === 'bottom_torso_angle' ? '최저 상체 기울기' : label}
                </dt>
                <dd>{numberLabel(baselineValues[key], unit, digits)}</dd>
              </div>
            ))}
          </dl>
        )}
        <button className="coach-button coach-button--secondary" type="button" disabled={pending || loading} onClick={rebuildBaseline}>
          {pending ? '처리 중…' : baseline ? '기준 다시 만들기' : '개인 기준 만들기'}
        </button>
      </section>
      <section className="recent-workout">
        <div className="panel-heading"><h2>최근 운동</h2><button className="text-button" type="button" disabled={pending} onClick={() => go('history')}>전체 보기</button></div>
        <WorkoutList sessions={history.slice(0, 2)} onOpen={openWorkout} />
      </section>
    </div>
  )
}
