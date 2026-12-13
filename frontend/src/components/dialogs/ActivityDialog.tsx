import { useState } from 'react'
import { ArrowRight, Bookmark, CalendarDays, Check, CheckCircle2, Clock3, GraduationCap, MapPin, Users, X } from 'lucide-react'
import { activityAudienceLabel, nextSession } from '../../utils'
import { formatDate, kindLabels, participationLabels } from '../../ui-formatters'
import type { Activity } from '../../types'

export function ActivityDialog({
  activity,
  planned,
  registrationStatus,
  error,
  onClose,
  onTogglePlan,
  onRegister,
  registrationAnswers,
  onEditRegistration,
  onBrowse,
  onCancel,
  busy,
}: {
  activity: Activity
  planned: boolean
  registrationStatus?: string | null
  error: string
  onClose: () => void
  onTogglePlan: () => void
  onRegister: (answers: Record<string, string>) => void
  registrationAnswers: Record<string, string>
  onEditRegistration: (answers: Record<string, string>) => void
  onBrowse: () => void
  onCancel: () => void
  busy: boolean
}) {
  const [answers, setAnswers] = useState<Record<string, string>>(registrationAnswers)
  const [formError, setFormError] = useState('')
  const [editing, setEditing] = useState(false)
  const session = nextSession(activity) ?? activity.sessions[0]
  const alreadyRegistered = registrationStatus === 'pending' || registrationStatus === 'confirmed'
  const editingApplication = registrationStatus === 'pending' && editing
  const activityFull = activity.spots_remaining === 0
  const noUpcomingSession = !nextSession(activity)

  function submit() {
    const required = activity.questions.filter((question) => question.required)
    const missing = required.find((question) => !answers[question.key]?.trim())
    if (missing) {
      setFormError(`Заполни поле «${missing.label}»`)
      return
    }
    setFormError('')
    if (registrationStatus === 'pending' && editing) onEditRegistration(answers)
    else onRegister(answers)
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="dialog-card activity-dialog" role="dialog" aria-modal="true" aria-labelledby="activity-dialog-title">
        <button className="dialog-close" aria-label="Закрыть" onClick={onClose}><X size={19} /></button>
        <div className={`dialog-art activity-art-${activity.id % 4}`}>
          <span>{kindLabels[activity.kind].toUpperCase()}</span><span className="dialog-art-shape" /><span className="dialog-art-id">ITAM / {String(activity.id).padStart(2, '0')}</span>
        </div>
        <div className="dialog-body">
          <div className="tag-row"><span className="tag tag-dark">{participationLabels[activity.participation]}</span><span className="tag tag-audience"><GraduationCap size={13} />{activityAudienceLabel(activity)}</span>{activity.tags.slice(0, 3).map((tag) => <span className="tag" key={tag}>#{tag}</span>)}</div>
          <h2 id="activity-dialog-title">{activity.title}</h2>
          <p className="dialog-intro">{activity.description || activity.summary}</p>
          <div className="dialog-meta-grid">
            <div><CalendarDays size={17} /><span><small>КОГДА</small>{formatDate(session?.starts_at)}</span></div>
            <div><MapPin size={17} /><span><small>ГДЕ</small>{activity.online ? 'Онлайн' : activity.location || 'Место уточняется'}</span></div>
            <div><Users size={17} /><span><small>МЕСТА</small>{activity.spots_remaining === null ? 'Без ограничений' : activity.spots_remaining === undefined ? 'Уточнить' : `${activity.spots_remaining} осталось`}</span></div>
            <div><Clock3 size={17} /><span><small>ФОРМАТ</small>{participationLabels[activity.participation]}</span></div>
          </div>
          {activity.sessions.length > 1 && (
            <div className="dialog-sessions">
              <span>ВСЕ ЗАНЯТИЯ</span>
              {activity.sessions.map((item, index) => (
                <div className="dialog-session-row" key={item.id}>
                  <CalendarDays size={14} />
                  <span>{index + 1}. {formatDate(item.starts_at)} — {formatDate(item.ends_at)}</span>
                </div>
              ))}
            </div>
          )}
          {activity.questions.length > 0 && (!alreadyRegistered || editingApplication) && activity.participation === 'application' && (
            <div className="application-form"><div className="form-section-heading">Заявка на участие <span>пара минут</span></div>{activity.questions.map((question) => <label className="field-label" key={question.key}>{question.label}{question.required && <em> *</em>}<textarea className="text-field" rows={3} maxLength={question.max_length} value={answers[question.key] ?? ''} onChange={(event) => setAnswers((state) => ({ ...state, [question.key]: event.target.value }))} placeholder="Расскажи немного о себе..." /></label>)}{formError && <p className="form-error">{formError}</p>}</div>
          )}
          {error && <div className="dialog-error-state" role="alert"><strong>{error}</strong>{error.includes('другие активности') && <button className="text-link" onClick={onBrowse}>Открыть каталог <ArrowRight size={14} /></button>}</div>}
          {alreadyRegistered && <div className="registration-notice"><CheckCircle2 size={18} /><span><strong>{registrationStatus === 'confirmed' ? 'Ты записан' : 'Заявка отправлена'}</strong><small>{registrationStatus === 'confirmed' ? 'До встречи на событии!' : 'Организаторы скоро рассмотрят заявку.'}</small></span>{registrationStatus === 'pending' && <button onClick={() => setEditing((value) => !value)} disabled={busy}>{editing ? 'Не менять' : 'Изменить ответы'}</button>}<button onClick={onCancel} disabled={busy}>Отменить</button></div>}
          {(registrationStatus === 'rejected' || registrationStatus === 'cancelled') && <div className="registration-notice"><span><strong>{registrationStatus === 'rejected' ? 'Заявка отклонена' : 'Запись отменена'}</strong><small>{registrationStatus === 'rejected' ? 'Можно подать новую заявку.' : 'Можно записаться снова, если есть места.'}</small></span></div>}
          <div className="dialog-actions dialog-actions-sticky">
            <button className={`button button-outline ${planned ? 'button-saved' : ''}`} onClick={onTogglePlan} disabled={busy}>{planned ? <Check size={15} /> : <Bookmark size={15} />}{planned ? 'В планах' : 'Добавить в планы'}</button>
            {activity.participation !== 'open' && (!alreadyRegistered || editingApplication) && <button className="button button-dark" onClick={submit} disabled={busy || activityFull || noUpcomingSession}>{busy ? 'Отправляем…' : activityFull ? 'Мест нет' : noUpcomingSession ? 'Регистрация закрыта' : editingApplication ? 'Сохранить ответы' : activity.participation === 'application' ? 'Подать заявку' : 'Записаться'} <ArrowRight size={15} /></button>}
            {activity.participation === 'open' && <button className="button button-dark" onClick={onClose}>Понятно <Check size={15} /></button>}
          </div>
        </div>
      </section>
    </div>
  )
}
