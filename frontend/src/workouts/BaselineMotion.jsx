import { useEffect, useState } from 'react'
import PersonFigure from './PersonFigure.jsx'
import { describeFigure } from './figureGeometry.js'
import './baseline-motion.css'

const radians = Math.PI / 180

function positive(value) {
  return Number.isFinite(value) && value > 0
}

function motionFromBaseline(values) {
  const {
    range_of_motion: range, min_knee_angle: minimum,
    bottom_torso_angle: bottom, mean_torso_angle: mean,
    descent_duration_sec: down, ascent_duration_sec: up, duration_sec: duration,
  } = values
  const hasMinimum = positive(minimum) && minimum < 180
  const travel = positive(range) ? range : hasMinimum ? 180 - minimum : 0
  if (!travel || travel >= 180 || !Number.isFinite(bottom) || Math.abs(bottom) > 90) return null

  // The medians for each phase and the full repetition can differ slightly.
  const bothPhases = positive(down) && positive(up)
  const period = positive(duration) ? duration : bothPhases ? down + up : 0
  if (!period) return null
  let descent = period / 2
  let ascent = period / 2
  if (bothPhases) {
    descent = down
    ascent = up
  } else if (positive(down) && down < period) {
    descent = down
    ascent = period - down
  } else if (positive(up) && up < period) {
    ascent = up
    descent = period - up
  }
  const scale = Math.min(1, period / (descent + ascent))
  const bottomLean = Math.abs(bottom)
  // Estimate the upright angle from the mean of the two ends of the motion.
  const upright = Number.isFinite(mean) ? Math.max(0, Math.min(bottomLean, 2 * Math.abs(mean) - bottomLean)) : 0
  return {
    period, descent: descent * scale, ascent: ascent * scale,
    startFlexion: hasMinimum ? Math.max(0, 180 - minimum - travel) : 0,
    travel, upright, bottomLean,
  }
}

function makeFigure(motion, depth) {
  const flexion = (motion.startFlexion + depth * motion.travel) * radians
  const trunk = (motion.upright + depth * (motion.bottomLean - motion.upright)) * radians
  // With no measured shin direction, split the knee bend between shin and thigh.
  const shin = flexion * .29
  const thigh = flexion - shin
  const ankle = { x: 0, y: 0 }
  const knee = { x: 46 * Math.sin(shin), y: -46 * Math.cos(shin) }
  const hip = { x: knee.x - 50 * Math.sin(thigh), y: knee.y - 50 * Math.cos(thigh) }
  const shoulder = { x: hip.x + 58 * Math.sin(trunk), y: hip.y - 58 * Math.cos(trunk) }
  return describeFigure({ shoulder, hip, knee, ankle, toe: { x: 22, y: 0 } })
}

function MotionPlayer({ motion }) {
  const { period, descent, ascent } = motion
  const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [elapsed, setElapsed] = useState(() => playing ? 0 : descent)

  useEffect(() => {
    if (!playing) return
    let frame
    let previous = performance.now()
    function tick(now) {
      const delta = Math.max(0, now - previous) / 1000
      previous = now
      setElapsed(time => (time + delta) % period)
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playing, period])

  const progress = Math.min(1, elapsed / descent, (period - elapsed) / ascent)
  const depth = (1 - Math.cos(Math.PI * progress)) / 2
  const phase = elapsed < descent ? '하강' : '상승'

  return (
    <div className="baseline-player">
      <div className="baseline-playback">
        <strong>{phase}</strong>
        <span>{elapsed.toFixed(2)} / {period.toFixed(2)}초</span>
        <button type="button" aria-label={playing ? '일시정지' : '재생'} onClick={() => setPlaying(!playing)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            {playing ? (
              <>
                <rect x="5" y="4" width="5" height="16" rx="1" />
                <rect x="14" y="4" width="5" height="16" rx="1" />
              </>
            ) : <path d="M6 4a1 1 0 0 1 1.5-.86l13 8a1 1 0 0 1 0 1.72l-13 8A1 1 0 0 1 6 20Z" />}
          </svg>
        </button>
      </div>
      <svg className="depth-stage" viewBox="-72 -190 164 202" role="img" aria-label="기준 동작의 측면 스쿼트">
        <path d="M-56 4 H76" stroke="var(--control-line)" />
        <PersonFigure figure={makeFigure(motion, depth)} />
      </svg>
      <input type="range" aria-label="기준 동작 재생 위치" min="0" max={period} step="any" value={elapsed}
        aria-valuetext={`${phase} ${elapsed.toFixed(2)}초`}
        onChange={event => {
          setPlaying(false)
          setElapsed(event.target.valueAsNumber)
        }} />
    </div>
  )
}

export default function BaselineMotion({ values }) {
  const motion = motionFromBaseline(values)
  if (!motion) return <p className="muted">동작을 그리려면 무릎 각도나 동작 범위, 최저점 상체 기울기, 반복 시간이 필요해요.</p>
  return <MotionPlayer motion={motion} />
}
