export default function BaselineSetupScreen({ pending, choosePreset, chooseVideo }) {
  return (
    <div className="screen-stack">
      <header className="screen-header screen-header--baseline-setup">
        <h1>내 자세를 비교할 기준을 고르세요</h1>
      </header>
      <section className="surface analysis-card">
        <div>
          <h2>기본 기준으로 시작</h2>
          <p className="muted">사전 영상 없이 시작해요. 첫 운동에서 측면 영상을 분석하면 기본 자세 피드백을 받을 수 있어요.</p>
        </div>
        <button className="coach-button" type="button" disabled={pending} onClick={choosePreset}>
          {pending ? '저장 중…' : '기본 기준 사용'}
        </button>
      </section>
      <section className="surface analysis-card">
        <div>
          <h2>내 영상으로 기준 만들기</h2>
          <p className="muted">내 기준을 만들려면 스쿼트 측면 영상을 올려 주세요. 5회 이상 촬영을 권장해요.</p>
        </div>
        <button className="coach-button coach-button--secondary" type="button" disabled={pending} onClick={chooseVideo}>
          내 영상 보내기
        </button>
      </section>
    </div>
  )
}
