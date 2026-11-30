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
        <section className="surface">
          <h2>운동별 평균 변화 점수</h2>
          <ScoreChart points={progressPoints.map((session) => ({
            label: dateLabel(sessionStart(session)),
            value: session.avg_change_score,
          }))} />
        </section>
        <section className="recent-workout">
          <h2>지난 운동</h2>
          <WorkoutList sessions={history} onOpen={openWorkout} />
        </section>
      </div>
    </>
  )
}
