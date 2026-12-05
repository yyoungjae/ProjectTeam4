import { useRef } from 'react'
import { effortLabels, MAX_TARGET_REPS, VIDEO_EXTENSIONS, VIDEO_FORMAT_LABEL, VIDEO_LIMIT_MB } from './constants.js'

export default function SetInputScreen({
  pending,
  onBack,
  calibrating,
  setNumber,
  handleAnalyze,
  video,
  fileInput,
  handleVideoChange,
  previewUrl,
  videoState,
  setVideoState,
  videoError,
  demo,
  handleSampleAnalyze,
  target,
  depthGoal,
  setDepthGoal,
  setTarget,
  rpe,
  setRpe,
}) {
  const cameraInput = useRef(null)

  return (
    <>
      <header className="screen-header screen-header--back">
        <button className="back-button" type="button" aria-label="이전 화면" disabled={pending}
          onClick={onBack}>‹</button>
        <h1>{calibrating ? '나만의 기준 정하기' : `${setNumber}세트`}</h1>
      </header>
      <form id="set-form" className="screen-stack" onSubmit={handleAnalyze}>
        <section className="surface video-guide">
          <h2>촬영 가이드</h2>
          <ul className="guide-list">
            <li>몸 전체가 보이게 옆에서 촬영하세요.</li>
            <li>{VIDEO_FORMAT_LABEL}, {VIDEO_LIMIT_MB}MB 이하</li>
          </ul>
        </section>
        <div className="video-panel">
          <label className="video-picker">
            <span className="upload-symbol" aria-hidden="true">↑</span>
            <strong>{video ? '영상 바꾸기' : '영상 파일 선택'}</strong>
            {video && <span className="video-picker-name">{video.name}</span>}
            <input type="file" accept={VIDEO_EXTENSIONS.join(',')} ref={fileInput}
              aria-label="스쿼트 영상 파일" disabled={pending} onChange={handleVideoChange} />
          </label>
          {calibrating && (
            <div className="preview-message">
              <input ref={cameraInput} type="file" accept="video/*" capture="environment" hidden onChange={handleVideoChange} />
              <button className="text-button" type="button" disabled={pending} onClick={() => cameraInput.current?.click()}>
                카메라로 촬영
              </button>
            </div>
          )}
          {previewUrl && videoState !== 'server-check' && (
            <video key={previewUrl} src={previewUrl} controls playsInline preload="metadata"
              aria-label="선택한 영상 미리보기" onError={() => setVideoState('server-check')} />
          )}
          {videoState === 'server-check' && <p className="preview-message" role="status">브라우저에서 미리 볼 수 없어요. 파일은 선택되어 있습니다.</p>}
          {videoError && <p className="notice notice--error" role="alert">{videoError}</p>}
          {demo && !calibrating && (
            <div className="preview-message">
              <button className="text-button" type="button" disabled={pending} onClick={handleSampleAnalyze}>
                영상 없이 시연
              </button>
            </div>
          )}
        </div>
        {!calibrating && !demo && (
          <details className="surface analysis-card">
            <summary>{depthGoal === 'parallel' ? '깊이 목표 · 허벅지 수평' : `깊이 목표 ${depthGoal}° 이상`}</summary>
            <label htmlFor="depth-goal">깊이 목표</label>
            <select id="depth-goal" value={depthGoal} disabled={pending} onChange={(event) => setDepthGoal(event.target.value)}>
              <option value="70">70° 이상</option>
              <option value="90">90° 이상</option>
              <option value="110">110° 이상</option>
              <option value="parallel">허벅지 수평 또는 그 아래</option>
            </select>
            <p className="muted">무릎 굴곡이나 측면 영상의 허벅지 수평을 목표로 선택할 수 있어요.</p>
          </details>
        )}
        <section className="surface target-row">
          <div><h2>목표 횟수</h2><p className="muted">이번 세트에서 하려는 횟수</p></div>
          <div className="stepper">
            <button type="button" aria-label="목표 횟수 줄이기" disabled={pending || target <= 1} onClick={() => setTarget(target - 1)}>−</button>
            <output aria-label="목표 횟수">{target}</output>
            <button type="button" aria-label="목표 횟수 늘리기" disabled={pending || target >= MAX_TARGET_REPS} onClick={() => setTarget(target + 1)}>+</button>
          </div>
        </section>
        <fieldset className="surface fatigue-card" disabled={pending}>
          <legend className="sr-only">체감 피로도</legend>
          <h2>방금 세트, 얼마나 힘들었나요?</h2>
          <p className="muted">휴식 시간 추천에 사용하는 값이에요.</p>
          <div className="fatigue-scale">
            {effortLabels.map((label, index) => (
              <label key={label}>
                <input type="radio" name="rpe" value={index + 1} checked={rpe === index + 1}
                  onChange={() => setRpe(index + 1)} />
                <span><strong>{index + 1}</strong><small>{label}</small></span>
              </label>
            ))}
          </div>
        </fieldset>
      </form>
    </>
  )
}
