const resultIconPaths = {
  feedback: 'M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-4 3v-3a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Zm2 5h10M7 13h6',
  overview: 'M4 19h16M7 16v-4m5 4V8m5 8V5',
  comparison: 'M4 8h15m-3-3 3 3-3 3M20 16H5m3-3-3 3 3 3',
  target: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-5 0a4 4 0 1 1-8 0 4 4 0 0 1 8 0Zm-4 0h.01',
  repetitions: 'M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01',
}

export function ResultIcon({ name }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={resultIconPaths[name]} />
    </svg>
  )
}

export function ResultHeading({ icon, children }) {
  return <h2 className="result-card-heading"><ResultIcon name={icon} /><span>{children}</span></h2>
}
