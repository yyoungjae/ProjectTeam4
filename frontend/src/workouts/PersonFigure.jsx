import './depth-comparison.css'

export default function PersonFigure({ figure, className, upperDone = false, lowerDone = false }) {
  const { shoulder, hip, knee, ankle, toe, head, elbow, hand, torso } = figure
  const segments = [
    [shoulder, elbow, .12, 'arm'], [elbow, hand, .10, 'arm'],
    [shoulder, hip, .27, 'torso'], [hip, knee, .19, 'thigh'],
    [knee, ankle, .14, 'shin'], [ankle, toe, .11, 'foot'],
  ]
  return (
    <g className={className} data-upper-done={upperDone} data-lower-done={lowerDone}>
      {segments.map(([from, to, width, name], index) => (
        <line key={index} className={`depth-person-${name}`} x1={from.x} y1={from.y}
          x2={to.x} y2={to.y} strokeWidth={torso * width} />
      ))}
      <circle className="depth-person-head" cx={head.x} cy={head.y} r={torso * .16} />
      {[shoulder, hip, knee, ankle].map(({ x, y }, index) => (
        <circle className="depth-person-joint" key={index} cx={x} cy={y}
          r={torso * .035} vectorEffect="non-scaling-stroke" />
      ))}
    </g>
  )
}
