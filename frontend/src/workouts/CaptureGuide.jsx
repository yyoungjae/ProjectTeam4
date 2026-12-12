import './capture-guide.css'

const body = ['head', 'shoulder', 'hip', 'knee', 'ankle']

export default function CaptureGuide({ guide }) {
  const { width, height, joints, head_radius: radius } = guide
  const foot = Math.max(joints.heel.y, joints.toe.y)
  const top = joints.head.y - radius
  const points = (names) => names.map((name) => {
    const { x, y } = joints[name]
    return `${x},${y}`
  }).join(' ')

  return (
    <figure className="capture-guide">
      <div className="capture-guide-frame" style={{ maxWidth: `${16 * width / height}rem` }}>
        <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="기준 영상의 측면 기립 구도">
          {[1 / 3, 2 / 3].map((fraction) => (
            <g className="capture-guide-grid" key={fraction}>
              <line x1={width * fraction} x2={width * fraction} y1={0} y2={height} />
              <line x1={0} x2={width} y1={height * fraction} y2={height * fraction} />
            </g>
          ))}
          <line className="capture-guide-level" x1={0} x2={width} y1={top} y2={top} />
          <line className="capture-guide-hip" x1={0} x2={width} y1={joints.hip.y} y2={joints.hip.y} />
          <line className="capture-guide-level" x1={0} x2={width} y1={foot} y2={foot} />
          <polyline className="capture-guide-body" points={points(body)} />
          <polyline className="capture-guide-body" points={points(['heel', 'ankle', 'toe'])} />
          <circle className="capture-guide-head" cx={joints.head.x} cy={joints.head.y} r={radius} />
        </svg>
        <span className="capture-guide-label capture-guide-label-head"
          style={{ '--guide-level': `${100 * top / height}%` }}>머리 위 여백</span>
        <span className="capture-guide-label capture-guide-label-foot"
          style={{ '--guide-level': `${100 * foot / height}%` }}>발 위치</span>
      </div>
      <figcaption>기준 영상과 비슷한 방향에서 몸의 크기와 발 위치를 맞춰 주세요.</figcaption>
    </figure>
  )
}
