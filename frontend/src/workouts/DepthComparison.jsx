import { useEffect, useId, useMemo, useState } from 'react'
import PersonFigure from './PersonFigure.jsx'
import { ResultHeading } from './ResultHeading.jsx'
import { describeFigure } from './figureGeometry.js'

const RULER_STEPS = 50

function angleLabel(value) {
  return Number.isFinite(value) ? `${value.toFixed(1)}°` : '—'
}

function measurePose({ shoulder, hip, knee, ankle }) {
  const ux = hip.x - knee.x
  const uy = hip.y - knee.y
  const vx = ankle.x - knee.x
  const vy = ankle.y - knee.y
  return {
    trunk: Math.atan2(Math.abs(shoulder.x - hip.x), hip.y - shoulder.y) * 180 / Math.PI,
    knee: Math.atan2(Math.abs(ux * vy - uy * vx), ux * vx + uy * vy) * 180 / Math.PI,
  }
}

const segments = [['knee', 'ankle'], ['hip', 'knee'], ['shoulder', 'hip'], ['toe', 'ankle']]

function comparisonFigures(comparison) {
  if (comparison?.status !== 'available') return null
  const examples = [comparison.representative, comparison.largest_gap].filter(Boolean)
  const lengths = {}
  for (const [child, parent] of segments) {
    const samples = examples.map(({ source: { joints } }) => joints[child]
      ? Math.hypot(joints[child].x - joints[parent].x, joints[child].y - joints[parent].y) : 0)
      .filter((length) => length > 0)
    lengths[child] = comparison.segment_lengths?.[child] ??
      (samples.length ? samples.reduce((sum, length) => sum + length, 0) / samples.length : null)
  }
  lengths.toe ??= lengths.shoulder * .33

  function align(joints, facing) {
    const aligned = { ankle: { x: 0, y: 0 } }
    for (const [child, parent] of segments) {
      const point = joints[child]
      const dx = point ? point.x - joints[parent].x : facing
      const dy = point ? point.y - joints[parent].y : .22
      const distance = Math.hypot(dx, dy)
      const scale = distance ? lengths[child] / distance : 0
      aligned[child] = { x: aligned[parent].x + dx * scale, y: aligned[parent].y + dy * scale }
    }
    return describeFigure(aligned, facing)
  }

  const poses = examples.map(({ source, keyframes }) => {
    const { knee, hip, shoulder } = source.joints
    // Keep the arms facing forward even if the detected toe points back or straight down.
    const facing = Math.sign(knee.x - hip.x) || Math.sign(shoulder.x - hip.x) || 1
    return {
      facing,
      original: align(source.joints, facing),
      frames: keyframes.map(({ joints }) => align(joints, facing)),
    }
  })
  const points = poses.flatMap(({ original, frames }) =>
    [original, ...frames].flatMap(({ torso: _torso, ...joints }) => Object.values(joints)))
  const padding = lengths.shoulder * .24
  const xs = points.map(({ x }) => x)
  const ys = points.map(({ y }) => y)
  const left = Math.min(...xs) - padding
  const top = Math.min(...ys) - padding
  return { poses, left, top, width: Math.max(...xs) + padding - left, height: Math.max(...ys) + padding - top }
}

export default function DepthComparison({ comparison, setId, loadFrame }) {
  const sliderId = useId()
  const [showLargest, setShowLargest] = useState(false)
  const [step, setStep] = useState(0)
  const [videoMode, setVideoMode] = useState(true)
  const [preview, setPreview] = useState(null)
  const display = useMemo(() => comparisonFigures(comparison), [comparison])
  const example = (showLargest && comparison?.largest_gap) || comparison?.representative
  const repId = example?.rep_id
  const source = example?.source
  const canLoadFrame = Boolean(loadFrame && comparison?.status === 'available' &&
    setId != null && repId != null && source?.image_width > 0 && source?.image_height > 0)

  useEffect(() => {
    if (!canLoadFrame || !videoMode) return
    const controller = new AbortController()
    let url
    loadFrame(setId, repId, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      url = URL.createObjectURL(blob)
      setPreview({ repId, url })
    }).catch(() => {
      if (!controller.signal.aborted) setPreview({ repId, url: null })
    })
    return () => {
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [canLoadFrame, loadFrame, repId, setId, videoMode])

  if (!comparison) return null
  if (comparison.status !== 'available') {
    return <p className="muted">이 세트에서 표시할 자세 조정 예시가 없어요.</p>
  }
  const { keyframes } = example
  const stages = example.stages ?? [{ type: 'depth', start: 0, end: keyframes.length - 1 }]
  const upper = stages.find(({ type }) => type === 'upper')
  const lower = stages.find(({ type }) => type === 'depth')
  const upperChange = upper
    ? Math.abs(measurePose(keyframes[upper.start].joints).trunk - measurePose(keyframes[upper.end].joints).trunk)
    : 0
  const lowerChange = lower ? example.depth_gap_deg ?? 0 : 0
  const lowerShare = lower && upper ? (lowerChange / (lowerChange + upperChange) || .5) : lower ? 1 : 0
  const boundary = lower && upper
    ? Math.max(1, Math.min(RULER_STEPS - 1, Math.round(lowerShare * RULER_STEPS)))
    : lower ? RULER_STEPS : 0
  const stageAt = (index) => lower && (!upper || index <= boundary) ? lower : upper
  const stage = stageAt(step)
  const upperDone = !upper || step === RULER_STEPS
  const lowerDone = !lower || step >= boundary
  const stageLabel = stage.type === 'upper' ? '상체 기울기' : '하체 깊이'
  const firstTick = stage === upper ? boundary : 0
  const lastTick = stage === lower ? boundary : RULER_STEPS
  const frameIndex = Math.round(stage.start + (stage.end - stage.start) * (step - firstTick) / (lastTick - firstTick))
  const frame = keyframes[frameIndex]
  const percent = Math.round(step / RULER_STEPS * 100)
  const angles = measurePose(frame.joints)
  const gridId = `${sliderId}-grid`
  const goal = comparison.goal === 'parallel' ? '허벅지 수평 목표' : `최소 무릎 굴곡 ${comparison.target_deg}°`
  const { poses } = display
  const { facing, original: originalFigure, frames: figures } = poses[showLargest && comparison.largest_gap ? 1 : 0]
  const videoUrl = canLoadFrame && videoMode && preview?.repId === repId ? preview.url : null
  const { left, top, width, height } = videoUrl
    ? { left: 0, top: 0, width: source.image_width, height: source.image_height }
    : display

  function select(largest) {
    const nextRepId = (largest ? comparison.largest_gap : comparison.representative).rep_id
    if (nextRepId !== repId) setPreview(null)
    setShowLargest(largest)
    setStep(0)
  }

  function selectVideoMode(showVideo) {
    if (videoMode !== showVideo) setPreview(null)
    setVideoMode(showVideo)
  }

  return (
    <section className="surface analysis-card depth-comparison">
      <ResultHeading icon="target">나의 자세와 조정 예시</ResultHeading>
      <p>{repId}회차{videoUrl && Number.isFinite(source.timestamp_ms) && ` · 영상 ${(source.timestamp_ms / 1000).toFixed(2)}초`} · {example.depth_gap_deg == null
        ? '몸통 기울기 연습 목표 45°'
        : `${goal} · 목표까지 ${example.depth_gap_deg.toFixed(1)}°`}</p>
      {comparison.largest_gap && (
        <div className="depth-comparison-choices">
          <button type="button" aria-pressed={!showLargest} onClick={() => select(false)}>대표 반복</button>
          <button type="button" aria-pressed={showLargest} onClick={() => select(true)}>깊이 차이가 가장 큰 반복</button>
        </div>
      )}
      {canLoadFrame && (
        <div className="depth-comparison-choices depth-jump">
          <button type="button" aria-pressed={videoMode} onClick={() => selectVideoMode(true)}>영상 위 비교</button>
          <button type="button" aria-pressed={!videoMode} onClick={() => selectVideoMode(false)}>골격만 보기</button>
        </div>
      )}
      {canLoadFrame && videoMode && !videoUrl && (
        <p className="muted" role="status">{preview?.repId === repId
          ? '영상 프레임을 불러올 수 없어 골격을 표시해요.'
          : '최저점 영상 프레임을 불러오는 중이에요.'}</p>
      )}
      <div className="depth-stage-meta">
        <span>교정 단계</span><strong>{stageLabel}</strong>
      </div>
      <svg className="depth-stage" viewBox={`${left} ${top} ${width} ${height}`} role="img"
        aria-label={videoUrl ? '원본 영상 위에 표시한 최저점 자세와 조정 예시' : '측면 인체 그림으로 보는 실제 최저점과 자세 조정 예시'}>
        <defs>
          <pattern id={gridId} width="32" height="32" patternUnits="userSpaceOnUse">
            <path d="M 0 32 V 0 H 32" fill="none" stroke="currentColor" strokeOpacity=".13" />
          </pattern>
        </defs>
        {videoUrl ? <image href={videoUrl} width={width} height={height} />
          : <rect x={left} y={top} width={width} height={height} fill={`url(#${gridId})`} />}
        <PersonFigure figure={videoUrl ? describeFigure(source.joints, facing) : originalFigure} className="depth-comparison-original" />
        <PersonFigure figure={videoUrl ? describeFigure(frame.joints, facing) : figures[frameIndex]} className="depth-comparison-moving"
          lowerDone={lowerDone} upperDone={upperDone} />
      </svg>
      <label className="depth-progress" htmlFor={sliderId}>
        <span>교정 진행률</span>
        <strong aria-hidden="true">{percent}%</strong>
      </label>
      <div className="depth-ruler">
        <div className="depth-ticks" aria-hidden="true">
          {Array.from({ length: RULER_STEPS + 1 }, (_, index) => (
            <i key={index} data-reached={index <= step}
              data-current={index === step ? 'true' : undefined} />
          ))}
        </div>
        <input id={sliderId} type="range" min="0" max={RULER_STEPS} value={step}
          aria-valuetext={`${stageLabel} · 교정 진행률 ${percent}%`}
          onChange={(event) => setStep(Number(event.target.value))} />
      </div>
      <dl className="depth-angles">
        <div><dt>몸통 기울기</dt><dd>{angleLabel(angles.trunk)}</dd></div>
        <div><dt>무릎 내각</dt><dd>{angleLabel(angles.knee)}</dd></div>
      </dl>
      <div className="depth-comparison-choices depth-jump">
        <button type="button" onClick={() => setStep(0)}>초기 자세</button>
        {stages.length > 1 && (
          <button type="button" onClick={() => setStep(boundary)}>하체 조정 완료</button>
        )}
        <button type="button" onClick={() => setStep(RULER_STEPS)}>목표 예시</button>
      </div>
    </section>
  )
}
