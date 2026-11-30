import { dateLabel, numberLabel, timeLabel } from '../core/format.js'
import { getSets, sessionStart, sessionStats } from './session.js'
import { ScoreChart } from './components.jsx'
import { mostFrequentFeedback } from './report.js'

export default function WorkoutSummaryScreen({ summary, demo, summaryBack }) {
  const stats = sessionStats(summary)
  const sets = getSets(summary)
  const tip = mostFrequentFeedback(sets)
  const scores = sets.map((set, index) => ({
    label: `${set.set_number ?? set.set_no ?? index + 1}세트`,
    value: set.change_score ?? set.result?.change_score ?? set.recommendation?.change_score,
  }))

  return (
    <>
      <header className="screen-header">
        <p className="muted">{dateLabel(sessionStart(summary))}{demo ? ' · 예시 데이터' : ''}</p>
        <h1>{summaryBack === 'home' ? '오늘 운동 완료' : '운동 요약'}</h1>
      </header>

      <dl className="summary-stats">
        <div className="surface"><dt>세트</dt><dd>{numberLabel(stats.sets, '세트')}</dd></div>
        <div className="surface"><dt>총 횟수</dt><dd>{numberLabel(stats.reps, '회')}</dd></div>
        <div className="surface"><dt>운동 시간</dt><dd>{timeLabel(stats.duration)}</dd></div>
      </dl>

      <div className="screen-stack">
        <section className="surface">
          <h2>세트별 동작 변화 점수</h2>
          <ScoreChart points={scores} />
        </section>

        {(tip || demo) && <section className="surface analysis-card">
          <h2>다음 운동 점검점</h2>
          {tip ? (
            <div>
              <strong>{tip.title}</strong>
              <p className="muted report-help">{tip.count}개 세트에서 나온 피드백이에요.</p>
              {tip.message && <p className="report-help">{tip.message}</p>}
            </div>
          ) : <p className="muted">기록된 세트별 피드백이 없어요.</p>}
        </section>}
      </div>
    </>
  )
}
