import { dateLabel, numberLabel } from "../core/format.js"
import { VIDEO_FORMAT_LABEL, VIDEO_LIMIT_MB } from '../workouts/constants.js'
import { baselineMetrics } from '../workouts/report.js'

export default function ProfileScreen({
  profile,
  pending,
  setNickname,
  setEditingProfile,
  editingProfile,
  saveProfile,
  saveVideoPreference,
  nickname,
  baseline,
  loading,
  rebuildBaseline,
  showGuide,
  setShowGuide,
  logout,
  openDeleteAccount,
}) {
  const baselineValues = baseline?.values ?? baseline
  const availableMetrics = baselineMetrics.filter(({ key }) => Number.isFinite(baselineValues?.[key]))

  return (
    <>
      <header className="screen-header"><h1>내 정보</h1></header>
      <div className="screen-stack">
        {profile && (
          <section className="surface screen-stack">
            <div className="profile-row">
              <span className="avatar" aria-hidden="true">{(profile.nickname || '?').slice(0, 1)}</span>
              <div>
                <h2>{profile.nickname || '사용자'}</h2>
                {profile.email && <p className="muted">{profile.email}</p>}
              </div>
              <button className="text-button" type="button" disabled={pending}
                onClick={() => { setNickname(profile.nickname ?? ''); setEditingProfile(!editingProfile) }}>
                {editingProfile ? '취소' : '수정'}
              </button>
            </div>
            {editingProfile && (
              <form className="screen-stack" onSubmit={saveProfile}>
                <label className="field"><span>닉네임</span><input value={nickname} minLength={2} maxLength={50} onChange={(event) => setNickname(event.target.value)} required /></label>
                <button className="coach-button" type="submit" disabled={pending || nickname.trim().length < 2}>{pending ? '저장 중…' : '저장'}</button>
              </form>
            )}
          </section>
        )}
        <section className="surface screen-stack">
          <div><h2>개인 기준 동작</h2><p className="muted">{baseline?.source === 'preset' ? '기본 기준 자세를 사용하고 있어요.' : baseline ? dateLabel(baseline.created_at) + '에 만든 기준이에요.' : '기준으로 쓸 운동을 먼저 완료해 주세요.'}</p></div>
          {availableMetrics.length > 0 && (
            <dl className="baseline-metrics">
              {availableMetrics.map(({ key, label, unit, digits }) => (
                <div key={key}><dt>{label}</dt><dd>{numberLabel(baselineValues[key], unit, digits)}</dd></div>
              ))}
            </dl>
          )}
          <button className="coach-button coach-button--secondary" type="button" disabled={pending || loading} onClick={rebuildBaseline}>
            {pending ? '처리 중…' : baseline ? '기준 다시 만들기' : '개인 기준 만들기'}
          </button>
        </section>
        {typeof profile?.delete_video_after_analysis === 'boolean' && (
          <label className="surface panel-heading">
            <span>분석 후 영상 삭제</span>
            <input type="checkbox" checked={profile.delete_video_after_analysis} disabled={pending}
              onChange={(event) => saveVideoPreference(event.target.checked)} />
          </label>
        )}
        <section className="surface profile-actions">
          <button className="text-button" type="button" aria-expanded={showGuide} onClick={() => setShowGuide(!showGuide)}>촬영 가이드 {showGuide ? '닫기' : '보기'}</button>
          {showGuide && <p className="muted">몸 전체가 보이도록 측면에서 촬영하세요. {VIDEO_FORMAT_LABEL} 형식의 {VIDEO_LIMIT_MB}MB 이하 영상을 올릴 수 있어요.</p>}
        </section>
        {logout && <button className="coach-button coach-button--secondary" type="button" disabled={pending} onClick={logout}>로그아웃</button>}
        {openDeleteAccount && (
          <button className="text-button profile-withdraw" type="button" disabled={pending} onClick={openDeleteAccount}>
            회원 탈퇴
          </button>
        )}
      </div>
    </>
  )
}
