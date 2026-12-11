import { automaticSideScores, summarizeScores } from './postureScore.js'
import './posture-score.css'

export default function PostureReview({ repetitions, depth, setNumber }) {
  const [upper] = automaticSideScores(repetitions)
  const [trunk] = upper.components
  const items = [
    { ...upper, note: trunk.measured ? `기울기 기준 ${trunk.passed}/${trunk.measured}회 충족` : null },
    { ...depth, label: '하체 깊이' },
  ]
  const total = summarizeScores(items)
  const provisional = total !== null && items.some(({ score, partial }) => score === null || partial)

  return (
    <div className="posture-score">
      <section className="posture-score-card" aria-label="자세 기준 달성률 요약">
        <header className="posture-score-header">
          <div className="posture-score-ring" style={{ '--score': `${total ?? 0}%` }}>
            <strong>{total == null ? '—' : <>{total}<small>%</small></>}</strong><span>{setNumber}세트</span>
          </div>
          <div>
            <h1>자세 기준 달성률</h1>
            <p>총 {repetitions.length}회</p>
            {provisional && <p>일부 항목만 반영</p>}
          </div>
        </header>
        {items.map(({ label, score, note, unavailableLabel }) => (
          <div className="posture-score-row" key={label}>
            <div>
              <div className="posture-score-row-label">
                <strong>{label}</strong>
                {note && <small>· {note}</small>}
              </div>
              <span className={score === null ? 'muted' : 'posture-score-value'}>
                {score === null ? unavailableLabel ?? '측정 불가' : `${score}%`}
              </span>
            </div>
            <div className="posture-score-track" aria-hidden="true"><i style={{ width: `${score ?? 0}%` }} /></div>
          </div>
        ))}
      </section>
    </div>
  )
}
