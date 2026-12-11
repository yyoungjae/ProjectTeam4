export function describeFigure(joints, facingDirection) {
  const { shoulder, hip, knee, ankle } = joints
  const torso = Math.hypot(shoulder.x - hip.x, shoulder.y - hip.y)
  const facing = facingDirection ?? (
    Math.sign((joints.toe?.x ?? shoulder.x) - ankle.x) || Math.sign(knee.x - hip.x) || 1
  )
  const toe = joints.toe ?? { x: ankle.x + facing * torso * .32, y: ankle.y + torso * .07 }
  const head = { x: shoulder.x + (shoulder.x - hip.x) * .24, y: shoulder.y + (shoulder.y - hip.y) * .34 }
  const elbow = { x: shoulder.x + facing * torso * .30, y: shoulder.y + torso * .24 }
  const hand = { x: elbow.x + facing * torso * .35, y: elbow.y - torso * .12 }
  return { shoulder, hip, knee, ankle, toe, head, elbow, hand, torso }
}
