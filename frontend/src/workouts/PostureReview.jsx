import { automaticSideScores, summarizeScores } from './postureScore.js'
import './posture-score.css'

export default function PostureReview({ repetitions, depth }) {
  const items = [
    ...automaticSideScores(repetitions),
    { label: '하체 깊이 목표', score: depth.score, note: depth.note, unavailableLabel: depth.unavailableLabel, color: '#81b5f0' },
  ]
  const total = summarizeScores(items)
  const scored = items.filter(({ score }) => score !== null).length
  const priorities = items
    .filter(({ score }) => score !== null && score < 100)
    .sort((left, right) => left.score - right.score)

  return (
    <div>
      <section className="posture-score-card" aria-label="스쿼트 점수 요약">
        <header className="posture-score-header">
          <div className="posture-score-ring" style={{ '--score': `${total ?? 0}%` }}>
            <strong>{total ?? '—'}</strong><span>{total === null ? '측정 불가' : scored < items.length ? '잠정 점수' : '시험 점수'}</span>
          </div>
          <div>
            <h2>스쿼트 자세 분석</h2>
            <p>총 {repetitions.length}회 · 점수 산출 {scored}/{items.length}항목</p>
          </div>
        </header>
        {items.map(({ label, score, note, color, unavailableLabel }) => (
          <div className="posture-score-row" key={label} style={{ '--metric-color': color }}>
            <div><strong>{label}</strong><span>{score === null ? unavailableLabel ?? '측정 불가' : `${score}점`}</span></div>
            <div className="posture-score-track" aria-hidden="true"><i style={{ width: `${score ?? 0}%` }} /></div>
            <small>{note}</small>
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
