import { useState } from 'react'
import { ArrowUpRight, Award, CalendarDays, Check, CheckCircle2, Flame, LockKeyhole, LogOut, Medal, Sparkles, TicketCheck, Trophy, Users } from 'lucide-react'
import { mentorRequestLabel, registrationLabel, russianPlural } from '../../utils'
import { formatDate } from '../../ui-formatters'
import { CosmicSprite } from '../CosmicSprite'
import type { Profile, AttendancePassport, Activity, Registration, ScheduleItem, Attendance, MentorRequest } from '../../types'
import type { Connection, ProfileChanges } from '../../app-types'

export function ProfilePage({
  profile,
  passport,
  planCount,
  connection,
  onLogout,
  onCheckin,
  onSave,
  saving,
  onOpenOrganizer,
  editing,
  onEdit,
  registrations,
  activities,
  schedule,
  attendance,
  mentorRequests,
  activityLoading,
  onCancelRequest,
  onOpenActivity,
}: {
  profile: Profile | null
  passport: AttendancePassport | null
  planCount: number
  connection: Connection
  onLogout: () => void
  onCheckin: () => void
  onSave: (changes: ProfileChanges) => void
  saving: boolean
  onOpenOrganizer: () => void
  editing: boolean
  onEdit: () => void
  registrations: Registration[]
  activities: Activity[]
  schedule: ScheduleItem[]
  attendance: Attendance[]
  mentorRequests: MentorRequest[]
  activityLoading: boolean
  onCancelRequest: (requestId: number) => void
  onOpenActivity: (activityId: number) => void
}) {
  const [draft, setDraft] = useState<ProfileChanges>(() => ({
    first_name: profile?.first_name ?? '',
    university: profile?.university ?? '',
    faculty: profile?.faculty ?? '',
    study_group: profile?.study_group ?? '',
    bio: profile?.bio ?? '',
    is_public: profile?.is_public ?? false,
    notifications_enabled: profile?.notifications_enabled ?? true,
    interests: profile?.interests ?? [],
  }))

  return (
    <div className="profile-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> ТВОЯ ИСТОРИЯ</div><h1>Профиль<span className="heading-period">.</span></h1><p>Маленькие шаги тоже складываются в большой путь.</p></div>
      </div>
      <section className="profile-cover">
        <div className="profile-cover-orbit profile-cover-orbit-one" /><div className="profile-cover-orbit profile-cover-orbit-two" />
        <div className="profile-identity"><div className="profile-avatar-large">{profile?.photo_url ? <img src={profile.photo_url} alt="" /> : profile?.first_name?.slice(0, 1) ?? 'У'}</div><div><span className="profile-kicker">ITAM COMMUNITY MEMBER</span><h2>{profile?.first_name || 'Участник ITAM'}</h2><span>{[profile?.faculty, profile?.university].filter(Boolean).join(' · ') || 'Заполни профиль, чтобы рассказать о себе'}</span></div></div>
        <div className="profile-cover-badge"><Sparkles size={15} /> твоя история участия</div>
      </section>
      {connection === 'telegram' && (
        <section className="profile-edit-panel">
          <div className="section-heading"><div><div className="eyebrow">ЛИЧНЫЕ ДАННЫЕ</div><h2>Профиль сообщества</h2></div><button className="button button-outline" onClick={onEdit}>{editing ? 'Свернуть' : 'Редактировать'}</button></div>
          {editing && (
            <form className="profile-edit-form" onSubmit={(event) => { event.preventDefault(); onSave(draft) }}>
              <label className="field-label">Имя<input className="text-field" required maxLength={100} value={draft.first_name} onChange={(event) => setDraft({ ...draft, first_name: event.target.value })} /></label>
              <label className="field-label">Вуз<input className="text-field" maxLength={200} value={draft.university} onChange={(event) => setDraft({ ...draft, university: event.target.value })} /></label>
              <label className="field-label">Факультет<input className="text-field" maxLength={200} value={draft.faculty} onChange={(event) => setDraft({ ...draft, faculty: event.target.value })} /></label>
              <label className="field-label">Группа<input className="text-field" maxLength={100} value={draft.study_group} onChange={(event) => setDraft({ ...draft, study_group: event.target.value })} /></label>
              <label className="field-label">О себе<textarea className="text-field" rows={3} maxLength={2000} value={draft.bio} onChange={(event) => setDraft({ ...draft, bio: event.target.value })} /></label>
              <label className="field-label">Интересы через запятую<input className="text-field" maxLength={1500} value={draft.interests.join(', ')} onChange={(event) => setDraft({ ...draft, interests: event.target.value.split(',').map((item) => item.trim()).filter(Boolean).slice(0, 30) })} /></label>
              <label><input type="checkbox" checked={draft.is_public} onChange={(event) => setDraft({ ...draft, is_public: event.target.checked })} /> Показывать профиль участникам</label>
              <label><input type="checkbox" checked={draft.notifications_enabled} onChange={(event) => setDraft({ ...draft, notifications_enabled: event.target.checked })} /> Получать уведомления</label>
              <button className="button button-dark" disabled={saving}>{saving ? 'Сохраняем…' : 'Сохранить профиль'}</button>
            </form>
          )}
        </section>
      )}
      <div className="passport-grid">
        <article className="passport-card passport-xp"><span className="passport-label"><Flame size={16} /> XP УЧАСТИЯ</span><strong>{passport?.xp ?? 0}<small>xp</small></strong><span>За реальные чекины на событиях</span><div className="xp-decoration passport-3d-accent"><CosmicSprite name="cosmic-star" className="passport-cosmic-star" /></div></article>
        <article className="passport-card passport-visits"><span className="passport-label"><CheckCircle2 size={16} /> ПОСЕЩЕНИЯ</span><strong>{passport?.attendance_count ?? 0}</strong><span>Встреч, на которых ты был</span><div className="visit-stamps">{Array.from({ length: Math.min(passport?.attendance_count ?? 0, 6) }).map((_, index) => <span key={index}><Check size={11} /></span>)}</div></article>
        <article className="passport-card passport-plans"><span className="passport-label"><CalendarDays size={16} /> В ПЛАНАХ</span><strong>{planCount}</strong><span>Историй, которые ещё впереди</span><div className="plans-decoration passport-3d-accent"><CalendarDays size={31} /></div></article>
      </div>
      <section className="passport-stickers">
        <div><div className="eyebrow">КОЛЛЕКЦИЯ УЧАСТИЯ</div><h2>Стикеры сообщества</h2><p>Открываются за чекины — это памятные отметки, а не оценка навыков.</p></div>
        <div className="sticker-list">
          {[1, 3, 5].map((threshold, index) => {
            const StickerIcon = [Medal, Award, Trophy][index]
            const unlocked = (passport?.attendance_count ?? 0) >= threshold
            return <div className={`passport-sticker ${unlocked ? 'passport-sticker-unlocked' : ''}`} key={threshold} aria-label={`${threshold} посещений: ${unlocked ? 'открыт' : 'закрыт'}`}>
              <span className="passport-sticker-icon">{unlocked ? <StickerIcon size={24} strokeWidth={1.8} /> : <LockKeyhole size={21} strokeWidth={1.8} />}</span><strong>{russianPlural(threshold, ['чекин', 'чекина', 'чекинов'])}</strong><small>{unlocked ? 'Открыт' : 'Ещё впереди'}</small>
            </div>
          })}
        </div>
      </section>
      <div className="passport-note"><span className="note-star"><Sparkles size={17} /></span><p><strong>Это паспорт участия, а не навыков.</strong> XP показывает, что ты был частью сообщества. Он не подтверждает компетенции и не заменяет оценку знаний.</p></div>
      <div className="profile-actions">
        <button className="profile-action-card" onClick={onCheckin}><span className="profile-action-icon"><TicketCheck size={18} /></span><span><strong>Отметить посещение</strong><small>Введи код или сканируй QR</small></span><ArrowUpRight size={17} /></button>
        {connection === 'telegram' && <button className="profile-action-card" onClick={onOpenOrganizer}><span className="profile-action-icon"><Users size={18} /></span><span><strong>Кабинет организатора</strong><small>Управление активностями и заявками</small></span><ArrowUpRight size={17} /></button>}
        {connection === 'telegram' && <button className="profile-action-card profile-logout" onClick={onLogout}><span className="profile-action-icon"><LogOut size={18} /></span><span><strong>Выйти из аккаунта</strong><small>Токен будет отозван</small></span><ArrowUpRight size={17} /></button>}
      </div>
      <section className="profile-history">
        <div className="section-heading"><div><div className="eyebrow">МОИ ДАННЫЕ</div><h2>Расписание и история</h2></div></div>
        {activityLoading ? <p>Загружаем историю…</p> : (
          <>
            <details><summary>Расписание · {schedule.length}</summary>{schedule.map((item) => <button className="history-row" key={item.session_id} onClick={() => onOpenActivity(item.activity.id)}><span>{formatDate(item.starts_at)}</span><strong>{item.activity.title}</strong></button>)}</details>
            <details><summary>Регистрации · {registrations.length}</summary>{registrations.map((item) => <div className="history-row" key={item.id}><button onClick={() => onOpenActivity(item.activity_id)}><strong>{activities.find((activity) => activity.id === item.activity_id)?.title ?? 'Активность недоступна'}</strong><span>{registrationLabel(item.status) || item.status}</span></button>{item.status === 'pending' && <button className="text-link" onClick={() => onOpenActivity(item.activity_id)}>Изменить ответы</button>}</div>)}</details>
            <details><summary>История посещений · {attendance.length}</summary>{attendance.map((item) => <div className="history-row" key={item.id}><span>{formatDate(item.created_at)}</span><strong>+{item.xp_awarded} XP</strong></div>)}</details>
            <details><summary>Запросы к менторам · {mentorRequests.length}</summary>{mentorRequests.map((item) => <div className="history-row" key={item.id}><span>{item.message}</span><strong>{mentorRequestLabel(item.status)}</strong>{item.status === 'submitted' && <button className="text-link" onClick={() => onCancelRequest(item.id)}>Отменить</button>}</div>)}</details>
          </>
        )}
      </section>
    </div>
  )
}
