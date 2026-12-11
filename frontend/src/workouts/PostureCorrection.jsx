import { useId } from 'react'
import { median } from './report.js'

const standing = {
  shoulder: [77, -17], hip: [74, 48], knee: [83, 101],
  elbow: [91, 9], wrist: [113, -1], head: [78, -35],
}
const reference = {
  bottom: {
    shoulder: [85, 51], hip: [50, 104], knee: [102, 100],
    elbow: [103, 75], wrist: [124, 65], head: [95, 36],
  },
}
const cues = {
  torso: '내려갈 때 가슴이 바닥 쪽으로 과하게 떨어지지 않도록 해 보세요.',
  depth: '발바닥을 바닥에 둔 채, 균형을 유지할 수 있는 범위에서 엉덩이를 조금 더 낮춰 보세요.',
}
const radians = Math.PI / 180

function measuredPose(posture, reps) {
  const sideMedian = key => median(posture.map(rep => rep.side_view?.[key]))
  const trunk = sideMedian('trunk_lean_deg') ?? median(reps.map(rep => rep.bottom_torso_angle))
  const flexion = median(posture.map(rep => rep.knee_flexion_deg))
    ?? median(reps.map(rep => Number.isFinite(rep.min_knee_angle) ? 180 - rep.min_knee_angle : undefined))
  const thigh = sideMedian('thigh_below_horizontal_deg')
  const shank = sideMedian('shank_lean_deg')
  if (trunk === undefined || (thigh === undefined && flexion === undefined)) return null

  // Knee flexion = 90° + forward shank lean + thigh angle below horizontal.
  // With flexion alone, use the reference shank direction to orient the leg.
  const shankAngle = shank ?? (thigh !== undefined && flexion !== undefined
    ? flexion - 90 - thigh : Math.atan2(27, 37) / radians)
  const thighAngle = thigh ?? (flexion - 90 - shankAngle)
  const knee = [75 + 46 * Math.sin(shankAngle * radians), 137 - 46 * Math.cos(shankAngle * radians)]
  const hip = [knee[0] - 52 * Math.cos(thighAngle * radians), knee[1] + 52 * Math.sin(thighAngle * radians)]
  const shoulder = [hip[0] + 64 * Math.sin(trunk * radians), hip[1] - 64 * Math.cos(trunk * radians)]
  const elbow = [shoulder[0] + 18, shoulder[1] + 24]
  const wrist = [elbow[0] + 21, elbow[1] - 10]
  const head = [shoulder[0] + 18 * Math.sin(trunk * radians), shoulder[1] - 18 * Math.cos(trunk * radians)]
  return { bottom: { shoulder, hip, knee, elbow, wrist, head } }
}
const joints = ['shoulder', 'elbow', 'hip', 'knee']
const motionTiming = { dur: '2.5s', repeatCount: 'indefinite', keyTimes: '0;0.15;0.3;0.45;0.6;1' }

function bodyPath({ shoulder, hip, knee, elbow, wrist }) {
  return `M${shoulder.join(' ')} L${hip.join(' ')} L${knee.join(' ')} L75 137 H98 M${shoulder.join(' ')} L${elbow.join(' ')} L${wrist.join(' ')}`
}

function Joint({ poses, name, radius, animated }) {
  return (
    <circle cx={poses[0][name][0]} cy={poses[0][name][1]} r={radius}>
      {animated && ['cx', 'cy'].map((axis, index) => (
        <animate key={axis} attributeName={axis} {...motionTiming}
          values={poses.map((pose) => pose[name][index]).join(';')} />
      ))}
    </circle>
  )
}

function CorrectionPose({ example, animated }) {
  const maskId = useId()
  const { bottom } = example
  const middle = Object.fromEntries(Object.entries(standing).map(([joint, point]) => [
    joint, point.map((coordinate, axis) => (coordinate + bottom[joint][axis]) / 2),
  ]))
  const poses = animated ? [standing, middle, bottom, middle, standing, standing] : [bottom]

  return (
    <g className={animated ? 'squat-motion-animated' : 'squat-motion-still'}>
      <defs>
        <mask id={maskId} maskUnits="userSpaceOnUse" x="-200" y="-200" width="520" height="520">
          <rect x="-200" y="-200" width="520" height="520" fill="white" />
          {joints.map((joint) => <Joint key={joint} poses={poses} name={joint} radius={2.25} animated={animated} />)}
          <circle cx="75" cy="137" r="2.25" />
        </mask>
      </defs>
      <g fill="none" stroke="var(--blue)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
        <path d={bodyPath(poses[0])} strokeWidth="6" mask={`url(#${maskId})`}>
          {animated && <animate attributeName="d" {...motionTiming} values={poses.map(bodyPath).join(';')} />}
        </path>
        <Joint poses={poses} name="head" radius={12} animated={animated} />
      </g>
    </g>
  )
}

function SquatMotion({ example, label, viewBox = '0 -55 150 208' }) {
  return (
    <svg className="squat-motion" viewBox={viewBox} width="150" height="208"
      role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      <path d="M10 137 H140" stroke="#98a2b3" strokeOpacity=".45" />
      <CorrectionPose example={example} animated />
      <CorrectionPose example={example} />
    </svg>
  )
}

function SquatComparisonFigure({ label, example, viewBox }) {
  return (
    <figure>
      <figcaption>{label}</figcaption>
      <SquatMotion example={example} viewBox={viewBox} />
    </figure>
  )
}

export default function PostureCorrection({ focus, posture, reps }) {
  const measured = measuredPose(posture, reps)
  if (!measured) {
    return <>
      <SquatMotion example={reference} label="기준 동작" />
      <p className="muted">최저점 각도가 부족해 기준 동작만 표시해요.</p>
      {focus && <p className="muted">{cues[focus]}</p>}
    </>
  }

  const points = Object.values(measured.bottom)
  const left = Math.min(0, ...points.map(([x]) => x - 15))
  const top = Math.min(-55, ...points.map(([, y]) => y - 15))
  const width = Math.max(150, ...points.map(([x]) => x + 15)) - left
  const height = Math.max(153, ...points.map(([, y]) => y + 15)) - top
  const viewBox = `${left} ${top} ${width} ${height}`
  return (
    <>
      <div className="squat-correction">
        <SquatComparisonFigure label="기준 동작" example={reference} viewBox={viewBox} />
        <SquatComparisonFigure label="나의 이번 동작" example={measured} viewBox={viewBox} />
      </div>
      {focus && <p className="muted">{cues[focus]}</p>}
    </>
  )
}
