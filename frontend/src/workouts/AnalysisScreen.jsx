import { networkErrorMessage, networkErrorTitle } from '../core/http.js'
import SquatLoader from './SquatLoader.jsx'

const steps = ['세트 접수 완료', '결과 준비 중']

export default function AnalysisScreen({
  analysisError,
  setNumber,
  analysisStep,
  calibrating,
}) {
  const connectionError = analysisError === networkErrorMessage ? analysisError.split(networkErrorTitle) : null
  const heading = calibrating ? '기준 영상을 분석하고 있어요' : `${setNumber}세트 결과를 준비하고 있어요`

  return (
    <>
      <header className="analysis-heading">
        {!analysisError && <SquatLoader />}
        <h1>{analysisError ? '분석 상태를 확인해 주세요' : heading}</h1>
        {!analysisError && <p className="muted">결과가 준비되면 자동으로 열려요.</p>}
      </header>
      {!analysisError ? (
        <ol className="surface analysis-steps" aria-label="분석 진행 단계">
          {steps.map((stage, index) => (
            <li key={stage} className={index <= analysisStep ? 'step-reached' : ''}
              aria-current={index === analysisStep ? 'step' : undefined}>
              <span className={index < analysisStep ? 'step-dot step-dot--done' : 'step-dot'} aria-hidden="true">
                {index < analysisStep ? '✓' : ''}
              </span>{stage}
            </li>
          ))}
        </ol>
      ) : (
        <p className="notice notice--error" role="alert">
          {connectionError ? <>{connectionError[0]}<strong>{networkErrorTitle}</strong>{connectionError[1]}</> : analysisError}
        </p>
      )}
    </>
  )
}
