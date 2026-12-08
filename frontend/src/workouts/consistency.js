function median(sorted) {
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
}

export function summarizeConsistency(entries) {
  const valid = entries.filter(({ value }) => Number.isFinite(value) && value >= 0)
  if (valid.length < 2) return { count: valid.length, center: valid[0]?.value ?? null, mad: null, differences: [] }
  const center = median(valid.map(({ value }) => value).sort((a, b) => a - b))
  const differences = valid.map(({ id, value }) => ({ id, delta: value - center }))
  const mad = median(differences.map(({ delta }) => Math.abs(delta)).sort((a, b) => a - b))
  return { count: valid.length, mad, center, differences }
}
