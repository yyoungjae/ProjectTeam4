import { useEffect, useState } from 'react'
import { dateLabel, numberLabel, timeLabel } from '../core/format.js'
import { unwrap } from '../core/response.js'
import { getSetId, getSets, isReady, sessionStart, sessionStats, statusOf } from './session.js'
import { ScoreChart } from './components.jsx'
import { mostFrequentFeedback } from './report.js'
import { normalizeSetResult } from './result.js'

export default function WorkoutSummaryScreen({ summary, demo, summaryBack, loadSetResult }) {
  const [setFeedback, setSetFeedback] = useState(null)
  const stats = sessionStats(summary)
  const sets = getSets(summary)
  const tip = mostFrequentFeedback(setFeedback?.summary === summary ? setFeedback.sets : sets)
  const scores = sets.map((set, index) => ({
    label: `${set.set_number ?? set.set_no ?? index + 1}세트`,
    value: set.change_score ?? set.result?.change_score ?? set.recommendation?.change_score,
  }))

  useEffect(() => {
    const controller = new AbortController()
    const missing = getSets(summary).filter((set) => (
      !Array.isArray(set.feedback) && isReady(statusOf(set)) && getSetId(set) != null
    ))
    if (!missing.length) return

    async function loadFeedback() {
      const replies = await Promise.allSettled(missing.map(async (set) => {
        const id = getSetId(set)
        const detail = unwrap(await loadSetResult(id, controller.signal))
        return [id, normalizeSetResult(detail).feedback]
      }))
      if (controller.signal.aborted) return

      const feedbackById = new Map(replies.filter((reply) => reply.status === 'fulfilled').map((reply) => reply.value))
      setSetFeedback({ summary, sets: getSets(summary).map((set) => ({
        ...set,
        feedback: feedbackById.get(getSetId(set)) ?? set.feedback,
      })) })
    }

    loadFeedback()
    return () => controller.abort()
  }, [summary, loadSetResult])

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
