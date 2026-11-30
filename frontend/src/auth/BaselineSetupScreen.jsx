export default function BaselineSetupScreen({ pending, demo, choosePreset, chooseVideo }) {
  return (
    <div className="screen-stack">
      <header className="screen-header screen-header--baseline-setup">
        <h1>내 자세를 비교할 기준을 고르세요</h1>
      </header>
      <section className="surface analysis-card">
        <div>
          <h2>기본 기준으로 시작</h2>
          <p className="muted">{demo ? '영상을 보내지 않고 미리 정해 둔 기준으로 시작해요.' : '지금은 기준 저장 기능을 준비 중이에요. 바로 운동을 시작할 수 있어요.'}</p>
        </div>
        <button className="coach-button" type="button" disabled={pending} onClick={choosePreset}>
          {pending ? '저장 중…' : demo ? '기본 기준 사용' : '홈으로'}
        </button>
      </section>
      <section className="surface analysis-card">
        <div>
          <h2>내 영상으로 기준 만들기</h2>
          <p className="muted">{demo ? '측면에서 찍은 첫 세트를 분석해 내 기준 동작으로 저장해요.' : '지금은 영상을 첫 세트로 올려 분석 결과를 확인할 수 있어요.'}</p>
        </div>
        <button className="coach-button coach-button--secondary" type="button" disabled={pending} onClick={chooseVideo}>
          내 영상 보내기
        </button>
      </section>
    </div>
  )
}
