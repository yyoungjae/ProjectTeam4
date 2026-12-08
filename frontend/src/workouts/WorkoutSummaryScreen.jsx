import { useEffect, useState } from 'react'
import { dateLabel, numberLabel, timeLabel } from '../core/format.js'
import { unwrap } from '../core/response.js'
import { getSetId, getSets, isReady, sessionStart, sessionStats, statusOf } from './session.js'
import { ScoreChart } from './components.jsx'
import { mostFrequentFeedback } from './report.js'
import { normalizeSetResult } from './result.js'

function baselineKind(set) {
  const report = set.personalization_report ?? set.result?.personalization_report
  const profile = set.baseline_profile ?? report?.baseline_profile
  if (profile === 'user_profile') return 'personal'
  if (profile === 'default_profile' ||
      ['literature_depth_reference', 'default_seed_reference'].includes(report?.baseline?.profile_type)) return 'preset'
  return report?.baseline?.features ? 'personal' : undefined
}

export default function WorkoutSummaryScreen({ summary, summaryBack, loadSetResult }) {
  const [analysis, setAnalysis] = useState(null)
  const stats = sessionStats(summary)
  const sets = getSets(summary)
  const loaded = analysis?.summary === summary
  const analyzedSets = (loaded ? analysis.sets : sets).filter((set) => isReady(statusOf(set)) || !statusOf(set))
  const presetOnly = analyzedSets.length > 0 && analyzedSets.every((set) => baselineKind(set) === 'preset')
  const checkingBaseline = !loaded && analyzedSets.some((set) => !baselineKind(set) && getSetId(set) != null && isReady(statusOf(set)))
  const tip = mostFrequentFeedback(loaded ? analysis.sets : sets)
  const scores = sets.map((set, index) => ({
    label: `${set.set_number ?? set.set_no ?? index + 1}세트`,
    value: set.change_score ?? set.result?.change_score ?? set.recommendation?.change_score,
  }))

  useEffect(() => {
    const controller = new AbortController()
    const missing = getSets(summary).filter((set) => (
      (!Array.isArray(set.feedback) || !baselineKind(set)) && isReady(statusOf(set)) && getSetId(set) != null
    ))
    if (!missing.length) return

    async function loadFeedback() {
      const replies = await Promise.allSettled(missing.map(async (set) => {
        const id = getSetId(set)
        const detail = unwrap(await loadSetResult(id, controller.signal))
        const normalized = normalizeSetResult(detail)
        return [id, { personalization_report: normalized.personalization_report, feedback: normalized.feedback }]
      }))
      if (controller.signal.aborted) return

      const detailsById = new Map(replies.filter((reply) => reply.status === 'fulfilled').map((reply) => reply.value))
      setAnalysis({ summary, sets: getSets(summary).map((set) => ({
        ...set,
        personalization_report: detailsById.get(getSetId(set))?.personalization_report ?? set.personalization_report,
        feedback: Array.isArray(set.feedback) ? set.feedback : detailsById.get(getSetId(set))?.feedback,
      })) })
    }

    loadFeedback()
    return () => controller.abort()
  }, [summary, loadSetResult])

  return (
    <>
      <header className="screen-header">
        <p className="muted">{dateLabel(sessionStart(summary))}</p>
        <h1>{summaryBack === 'home' ? '오늘 운동 완료' : '운동 요약'}</h1>
      </header>

      <dl className="summary-stats">
        <div className="surface"><dt>세트</dt><dd>{numberLabel(stats.sets, '세트')}</dd></div>
        <div className="surface"><dt>총 횟수</dt><dd>{numberLabel(stats.reps, '회')}</dd></div>
        <div className="surface"><dt>운동 시간</dt><dd>{timeLabel(stats.duration)}</dd></div>
      </dl>

      <div className="screen-stack">
        {!checkingBaseline && !presetOnly && (
          <section className="surface workout-summary-chart">
            <h2>내 기준 대비 동작 변화 · 세트별</h2>
            <ScoreChart points={scores} />
          </section>
        )}

        {tip && (
          <section className="surface analysis-card">
            <h2>다음 운동 점검점</h2>
            <div>
              <strong>{tip.title}</strong>
              <p className="muted report-help">{tip.count}개 세트에서 나온 피드백이에요.</p>
              {tip.message && <p className="report-help">{tip.message}</p>}
            </div>
          </section>
        )}
      </div>
    </>
  )
}
