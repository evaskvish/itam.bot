import { useState } from 'react'
import { formatDate, organizerInitialTimes } from '../../ui-formatters'
import type { Activity, MentorRequest, Registration } from '../../types'
import type { OrganizerActivityInput } from '../../api'

export function OrganizerPage({
  authorized,
  activities,
  requests,
  selectedActivityId,
  registrations,
  token,
  onCreate,
  onUpdate,
  onRequestDecision,
  onLoadRegistrations,
  onRegistrationDecision,
  onIssueToken,
  onAddSession,
}: {
  authorized: boolean | null
  activities: Activity[]
  requests: MentorRequest[]
  selectedActivityId: number | null
  registrations: Registration[]
  token: string
  onCreate: (activity: OrganizerActivityInput) => void
  onUpdate: (activityId: number, changes: { status?: 'draft' | 'published' | 'cancelled'; capacity?: number | null }) => void
  onRequestDecision: (requestId: number, status: 'accepted' | 'rejected') => void
  onLoadRegistrations: (activityId: number) => void
  onRegistrationDecision: (registrationId: number, status: 'confirmed' | 'rejected') => void
  onIssueToken: (sessionId: number) => void
  onAddSession: (activityId: number, session: OrganizerActivityInput['sessions'][number]) => void
}) {
  const [title, setTitle] = useState('')
  const [summary, setSummary] = useState('')
  const [description, setDescription] = useState('')
  const [kind, setKind] = useState<Activity['kind']>('event')
  const [participation, setParticipation] = useState<Activity['participation']>('one_click')
  const [capacity, setCapacity] = useState('')
  const [location, setLocation] = useState('')
  const [tags, setTags] = useState('')
  const [question, setQuestion] = useState('')
  const [startsAt, setStartsAt] = useState(organizerInitialTimes.startsAt)
  const [endsAt, setEndsAt] = useState(organizerInitialTimes.endsAt)
  const [checkinOpensAt, setCheckinOpensAt] = useState(organizerInitialTimes.checkinOpensAt)
  const [checkinClosesAt, setCheckinClosesAt] = useState(organizerInitialTimes.checkinClosesAt)
  const [sessionActivityId, setSessionActivityId] = useState<number | null>(null)
  const [sessionStart, setSessionStart] = useState(organizerInitialTimes.startsAt)
  const [sessionEnd, setSessionEnd] = useState(organizerInitialTimes.endsAt)

  if (authorized === null) return <div className="empty-state"><h2>Проверяем доступ организатора…</h2></div>
  if (!authorized) return <div className="empty-state"><h2>Нет доступа</h2><p>Этот раздел доступен только организаторам. Сервер проверяет права для каждой операции.</p></div>

  function submitCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const sessions = startsAt && endsAt && checkinOpensAt && checkinClosesAt
      ? [{
          starts_at: new Date(startsAt).toISOString(),
          ends_at: new Date(endsAt).toISOString(),
          checkin_opens_at: new Date(checkinOpensAt).toISOString(),
          checkin_closes_at: new Date(checkinClosesAt).toISOString(),
        }]
      : []
    onCreate({
      title: title.trim(),
      summary: summary.trim(),
      description: description.trim(),
      kind,
      participation,
      status: 'draft',
      capacity: capacity ? Number(capacity) : null,
      cover_url: null,
      location: location.trim(),
      online: location.trim().toLowerCase() === 'онлайн',
      university: null,
      faculty: null,
      tags: tags.split(',').map((item) => item.trim()).filter(Boolean),
      questions: question.trim() && participation === 'application'
        ? [{ key: 'motivation', label: question.trim(), required: true, max_length: 2000 }]
        : [],
      sessions,
    })
    setTitle('')
    setSummary('')
    setDescription('')
    setQuestion('')
  }

  function submitSession(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!sessionActivityId) return
    const start = new Date(sessionStart)
    const end = new Date(sessionEnd)
    onAddSession(sessionActivityId, {
      starts_at: start.toISOString(),
      ends_at: end.toISOString(),
      checkin_opens_at: new Date(start.getTime() - 15 * 60 * 1000).toISOString(),
      checkin_closes_at: new Date(end.getTime() + 15 * 60 * 1000).toISOString(),
    })
  }

  const selectedActivity = activities.find((item) => item.id === selectedActivityId)
  return (
    <div className="organizer-page">
      <div className="page-heading-row"><div><div className="eyebrow">УПРАВЛЕНИЕ ITAM</div><h1>Кабинет организатора<span className="heading-period">.</span></h1><p>Создавай активности, рассматривай заявки и выпускай чекин-токены.</p></div></div>
      <section className="organizer-section">
        <div className="section-heading"><div><h2>Новая активность</h2><p>Будет создана как черновик. Перед публикацией проверь описание и расписание.</p></div></div>
        <form className="organizer-form" onSubmit={submitCreate}>
          <label className="field-label">Название<input className="text-field" required maxLength={200} value={title} onChange={(event) => setTitle(event.target.value)} /></label>
          <label className="field-label">Краткое описание<input className="text-field" maxLength={1000} value={summary} onChange={(event) => setSummary(event.target.value)} /></label>
          <label className="field-label">Описание<textarea className="text-field" rows={3} maxLength={20000} value={description} onChange={(event) => setDescription(event.target.value)} /></label>
          <label className="field-label">Тип<select className="text-field" value={kind} onChange={(event) => setKind(event.target.value as Activity['kind'])}><option value="event">Событие</option><option value="course">Курс</option><option value="club">Клуб</option></select></label>
          <label className="field-label">Формат участия<select className="text-field" value={participation} onChange={(event) => setParticipation(event.target.value as Activity['participation'])}><option value="open">Без записи</option><option value="one_click">Запись в один клик</option><option value="application">По заявке</option></select></label>
          <label className="field-label">Вместимость<input className="text-field" type="number" min="1" value={capacity} onChange={(event) => setCapacity(event.target.value)} placeholder="Без лимита" /></label>
          <label className="field-label">Место<input className="text-field" maxLength={500} value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Напиши «Онлайн» для онлайн-формата" /></label>
          <label className="field-label">Теги через запятую<input className="text-field" value={tags} onChange={(event) => setTags(event.target.value)} /></label>
          {participation === 'application' && <label className="field-label">Вопрос анкеты<input className="text-field" maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} /></label>}
          <label className="field-label">Начало занятия<input className="text-field" type="datetime-local" value={startsAt} onChange={(event) => setStartsAt(event.target.value)} /></label>
          <label className="field-label">Окончание занятия<input className="text-field" type="datetime-local" value={endsAt} onChange={(event) => setEndsAt(event.target.value)} /></label>
          <label className="field-label">Чекин открыт с<input className="text-field" type="datetime-local" value={checkinOpensAt} onChange={(event) => setCheckinOpensAt(event.target.value)} /></label>
          <label className="field-label">Чекин открыт до<input className="text-field" type="datetime-local" value={checkinClosesAt} onChange={(event) => setCheckinClosesAt(event.target.value)} /></label>
          <button className="button button-dark">Создать черновик</button>
        </form>
      </section>
      <section className="organizer-section">
        <div className="section-heading"><div><h2>Активности · {activities.length}</h2><p>Для существующих активностей доступны статус и вместимость.</p></div></div>
        {activities.map((activity) => (
          <article className="organizer-row" key={activity.id}>
            <div><strong>{activity.title}</strong><span>{activity.status} · {activity.kind}</span></div>
            <label>Статус<select value={activity.status} onChange={(event) => onUpdate(activity.id, { status: event.target.value as 'draft' | 'published' | 'cancelled' })}><option value="draft">Черновик</option><option value="published">Опубликована</option><option value="cancelled">Отменена</option></select></label>
            <label>Вместимость<input type="number" min="1" value={activity.capacity ?? ''} placeholder="Без лимита" onBlur={(event) => {
              const next = event.target.value ? Number(event.target.value) : null
              if (next !== activity.capacity) onUpdate(activity.id, { capacity: next })
            }} /></label>
            <button className="button button-outline" onClick={() => onLoadRegistrations(activity.id)}>Заявки</button>
            <button className="button button-outline" onClick={() => setSessionActivityId(sessionActivityId === activity.id ? null : activity.id)}>Добавить занятие</button>
            {activity.sessions.map((session) => <button className="button button-outline" key={session.id} onClick={() => onIssueToken(session.id)}>Токен чекина · {formatDate(session.starts_at)}</button>)}
          </article>
        ))}
        {sessionActivityId && <form className="organizer-form" onSubmit={submitSession}><strong>Новое занятие для активности #{sessionActivityId}</strong><label className="field-label">Начало<input className="text-field" type="datetime-local" value={sessionStart} onChange={(event) => setSessionStart(event.target.value)} /></label><label className="field-label">Окончание<input className="text-field" type="datetime-local" value={sessionEnd} onChange={(event) => setSessionEnd(event.target.value)} /></label><button className="button button-dark">Добавить занятие</button></form>}
        {token && <p className="token-display"><strong>Последний чекин-токен</strong><code>{token}</code></p>}
      </section>
      {selectedActivity && <section className="organizer-section"><div className="section-heading"><div><h2>Заявки: {selectedActivity.title}</h2></div></div>{registrations.map((item) => <article className="organizer-row" key={item.id}><div><strong>Участник #{item.user_id} · {item.status}</strong><span>{formatDate(item.created_at)}</span>{Object.entries(item.answers).map(([key, answer]) => <p key={key}>{key}: {answer}</p>)}</div>{item.status === 'pending' && <><button className="button button-dark" onClick={() => onRegistrationDecision(item.id, 'confirmed')}>Принять</button><button className="button button-outline" onClick={() => onRegistrationDecision(item.id, 'rejected')}>Отклонить</button></>}</article>)}</section>}
      <section className="organizer-section"><div className="section-heading"><div><h2>Запросы к менторам · {requests.length}</h2></div></div>{requests.length ? requests.map((request) => <article className="organizer-row" key={request.id}><div><strong>Участник #{request.user_id}</strong><p>{request.message}</p><span>{formatDate(request.created_at)}</span></div><button className="button button-dark" onClick={() => onRequestDecision(request.id, 'accepted')}>Принять</button><button className="button button-outline" onClick={() => onRequestDecision(request.id, 'rejected')}>Отклонить</button></article>) : <p>Ожидающих запросов нет.</p>}</section>
    </div>
  )
}
