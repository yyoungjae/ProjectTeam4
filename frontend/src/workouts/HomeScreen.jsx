import { dateLabel } from "../core/format.js"
import { getSessionId } from "./session.js"
import { WorkoutList } from "./components.jsx"

export default function HomeScreen({
  pending,
  loading,
  startWorkout,
  active,
  baseline,
  go,
  history,
  openWorkout,
}) {
  return (
    <div className="screen-stack">
      <header className="screen-header">
        <h1>FormFit</h1>
        <p className="muted">오늘도 스쿼트 해볼까요?</p>
      </header>
      <section className="hero-card">
        <h2>나의 운동 영상을 업로드하고 피드백을 확인하세요</h2>
        <button className="coach-button coach-button--light" type="button" disabled={pending || loading} onClick={startWorkout}>
          {pending ? '불러오는 중…' : getSessionId(active) != null ? '운동 이어하기' : '운동 시작'}
        </button>
      </section>
      <section className="surface panel-heading">
        <div>
          <h2>나의 기준 자세</h2>
          <p className="muted">{baseline?.source === 'preset' ? '팀 예시 기준 사용 중' : baseline ? dateLabel(baseline.created_at) + ' 기준' : '아직 등록된 기준 동작이 없어요.'}</p>
        </div>
        {baseline && <button className="text-button" type="button" disabled={pending} onClick={() => go('profile')}>보기</button>}
      </section>
      <section className="recent-workout">
        <div className="panel-heading"><h2>최근 운동</h2><button className="text-button" type="button" disabled={pending} onClick={() => go('history')}>전체 보기</button></div>
        <WorkoutList sessions={history.slice(0, 2)} onOpen={openWorkout} />
      </section>
    </div>
  )
}
