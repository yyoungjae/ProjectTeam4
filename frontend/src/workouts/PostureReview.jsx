import { automaticSideScores, summarizeScores } from './postureScore.js'
import './posture-score.css'

export default function PostureReview({ repetitions, depth, setNumber }) {
  const items = [
    ...automaticSideScores(repetitions),
    { label: '하체 깊이 목표', score: depth.score, note: depth.note, unavailableLabel: depth.unavailableLabel },
  ]
  const total = summarizeScores(items)
  const scored = items.filter(({ score }) => score !== null).length
  const provisional = total !== null && (scored < items.length || items.some(({ partial }) => partial))
  const priorities = items
    .filter(({ score }) => score !== null && score < 100)
    .sort((left, right) => left.score - right.score)

  return (
    <div className="posture-score">
      <section className="posture-score-card" aria-label="자세 기준 달성률 요약">
        <header className="posture-score-header">
          <div className="posture-score-ring" style={{ '--score': `${total ?? 0}%` }}>
            <strong>{total == null ? '—' : <>{total}<small>%</small></>}</strong><span>{setNumber}세트</span>
          </div>
          <div>
            <h1>자세 기준 달성률</h1>
            <p>총 {repetitions.length}회 · 평가 가능 {scored}/{items.length}항목</p>
            {provisional && <p>잠정 점수</p>}
          </div>
        </header>
        {items.map(({ label, score, note, unavailableLabel, components }) => (
          <div className="posture-score-row" key={label}>
            <div>
              <strong>{label}</strong>
              <span className={score === null ? 'muted' : 'posture-score-value'}>
                {score === null ? unavailableLabel ?? '측정 불가' : `${score}%`}
              </span>
            </div>
            <div className="posture-score-track" aria-hidden="true"><i style={{ width: `${score ?? 0}%` }} /></div>
            <small>{note}</small>
            {components?.map((component) => (
              <div key={component.label}>
                <small>{component.label} · {component.note}</small>
                <span>{component.score === null ? '측정 불가' : `${Math.round(component.score)}%`}</span>
              </div>
            ))}
          </div>
        ))}
        {priorities.length > 0 && (
          <section className="posture-score-note">
            <h3>먼저 확인할 항목</h3>
            <ol>{priorities.map(({ label }) => <li key={label}>{label}</li>)}</ol>
          </section>
        )}
      </section>
    </div>
  )
}
