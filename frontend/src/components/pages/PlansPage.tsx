import { ArrowDownRight, ArrowRight, ArrowUpRight, CalendarDays, Sparkles } from 'lucide-react'
import { registrationLabel, nextSession } from '../../utils'
import { shortDate, kindLabels, participationLabels } from '../../ui-formatters'
import type { Activity } from '../../types'
import type { Page } from '../../app-types'

export function PlansPage({
  activities,
  registrations,
  onOpen,
  onNavigate,
  onTogglePlan,
}: {
  activities: Activity[]
  registrations: Record<number, string>
  onOpen: (activity: Activity) => void
  onNavigate: (page: Page) => void
  onTogglePlan: (activity: Activity) => void
}) {
  return (
    <div className="plans-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> ТВОЯ ЛИЧНАЯ КАРТА</div><h1>Мои планы<span className="heading-period">.</span></h1><p>События, которые ты выбрал. Всё в одном месте, ничего не потеряется.</p></div>
        <div className="plans-total"><strong>{activities.length.toString().padStart(2, '0')}</strong><span>в планах<br />и заявках</span></div>
      </div>
      {activities.length ? (
        <div className="plans-list">
          {activities.map((activity, index) => {
            const date = shortDate(nextSession(activity)?.starts_at)
            const registrationStatus = registrations[activity.id] ?? activity.registration_status
            return (
              <article className="plan-row" key={activity.id}>
                <div className={`plan-date plan-date-${index % 3}`}><strong>{date.day}</strong><span>{date.month}</span></div>
                <button className="plan-row-main" onClick={() => onOpen(activity)}>
                  <span className="plan-row-kicker">{kindLabels[activity.kind].toUpperCase()} · {participationLabels[activity.participation]}</span>
                  <strong>{activity.title}</strong>
                  <span>{activity.summary}</span>
                </button>
                <div className={`plan-status ${registrationStatus ? `plan-status-${registrationStatus}` : ''}`}>
                  <span className="status-dot" />{registrationLabel(registrationStatus) || 'В планах'}
                </div>
                <button className="icon-button plan-row-arrow" aria-label="Подробнее" onClick={() => onOpen(activity)}><ArrowUpRight size={18} /></button>
                <button className="plan-remove" onClick={() => onTogglePlan(activity)}>Убрать</button>
              </article>
            )
          })}
        </div>
      ) : (
        <div className="empty-state">
          <img className="empty-mascot" src="/mascot.svg" alt="" />
          <div className="empty-state-icon"><CalendarDays size={23} /></div>
          <h3>Пока план пустой</h3>
          <p>Сохраняй понравившиеся активности — они появятся здесь.</p>
          <button className="button button-dark" onClick={() => onNavigate('catalog')}>Найти активность <ArrowRight size={15} /></button>
        </div>
      )}
      <section className="plans-tip"><div className="plans-tip-icon"><Sparkles size={18} /></div><div><strong>План — это только намерение</strong><span>Чтобы занять место на курсе, не забудь отдельно записаться.</span></div><ArrowDownRight size={18} /></section>
    </div>
  )
}
