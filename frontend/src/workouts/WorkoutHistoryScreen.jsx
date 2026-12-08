import { dateLabel } from "../core/format.js"
import { ScoreChart, WorkoutList } from "./components.jsx"
import { sessionStart } from './session.js'

export default function WorkoutHistoryScreen({
  history,
  openWorkout,
}) {
  const progressPoints = history.filter((session) => Number.isFinite(session.avg_change_score)).slice(0, 8).reverse()

  return (
    <>
      <header className="screen-header"><h1>기록</h1></header>
      <div className="screen-stack">
        {progressPoints.length > 0 && (
          <section className="surface">
            <h2>내 기준 대비 동작 변화 · 운동별 평균</h2>
            <ScoreChart points={progressPoints.map((session) => ({
              label: dateLabel(sessionStart(session)),
              value: session.avg_change_score,
            }))} />
          </section>
        )}
        <section className="recent-workout">
          <h2>지난 운동</h2>
          <WorkoutList sessions={history} onOpen={openWorkout} />
        </section>
      </div>
    </>
  )
}
