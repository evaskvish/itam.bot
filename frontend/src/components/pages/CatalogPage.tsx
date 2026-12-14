import { ArrowUpRight, Bookmark, CalendarDays, Check, ChevronDown, Clock3, Filter, MapPin, Search } from 'lucide-react'
import { activityAudienceLabel, registrationLabel, nextSession } from '../../utils'
import { shortDate, kindLabels, participationLabels } from '../../ui-formatters'
import { EmptyState } from '../EmptyState'
import type { Activity } from '../../types'
import type { KindFilter, ParticipationFilter } from '../../app-types'

export function CatalogPage({
  activities,
  searchInput,
  kindFilter,
  participationFilter,
  plannedOnly,
  universityFilter,
  facultyFilter,
  universities,
  faculties,
  planIds,
  registrations,
  onSearch,
  onKind,
  onParticipation,
  onPlannedOnly,
  onUniversity,
  onFaculty,
  onOpen,
  onTogglePlan,
  onClearFilters,
}: {
  activities: Activity[]
  searchInput: string
  kindFilter: KindFilter
  participationFilter: ParticipationFilter
  plannedOnly: boolean
  universityFilter: string
  facultyFilter: string
  universities: string[]
  faculties: string[]
  planIds: Set<number>
  registrations: Record<number, string>
  onSearch: (value: string) => void
  onKind: (value: KindFilter) => void
  onParticipation: (value: ParticipationFilter) => void
  onPlannedOnly: (value: boolean) => void
  onUniversity: (value: string) => void
  onFaculty: (value: string) => void
  onOpen: (activity: Activity) => void
  onTogglePlan: (activity: Activity) => void
  onClearFilters: () => void
}) {
  const kinds: { id: KindFilter; label: string }[] = [
    { id: 'all', label: 'Всё' },
    { id: 'event', label: 'Мероприятия' },
    { id: 'course', label: 'Курсы' },
    { id: 'club', label: 'Клубы' },
  ]

  return (
    <div className="catalog-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> ОТКРЫВАЙ СВОЁ</div><h1>Найди свой движ<span className="heading-period">.</span></h1><p>Курсы, люди и события, которые могут стать началом чего-то большого.</p></div>
        <div className="catalog-count"><strong>{activities.length.toString().padStart(2, '0')}</strong><span>активностей<br />под рукой</span></div>
      </div>
      <div className="catalog-toolbar">
        <label className="search-box">
          <Search size={18} />
          <input value={searchInput} onChange={(event) => onSearch(event.target.value)} placeholder="Поиск по названию или теме" />
          <kbd>{navigator.platform.includes('Mac') ? '⌘ K' : 'Ctrl K'}</kbd>
        </label>
        <button className={`filter-toggle ${plannedOnly ? 'filter-toggle-active' : ''}`} onClick={() => onPlannedOnly(!plannedOnly)}>
          <Filter size={16} /> Мои планы {plannedOnly && <span className="filter-on-dot" />}
        </button>
      </div>
      <div className="filter-row">
        <div className="filter-pills" role="group" aria-label="Тип активности">
          {kinds.map(({ id, label }) => <button key={id} className={`filter-pill ${kindFilter === id ? 'filter-pill-active' : ''}`} onClick={() => onKind(id)}>{label}</button>)}
        </div>
        <label className="select-wrap">
          <span>Участие</span>
          <select value={participationFilter} onChange={(event) => onParticipation(event.target.value as ParticipationFilter)}>
            <option value="all">Любой формат</option>
            <option value="open">Без регистрации</option>
            <option value="one_click">В один клик</option>
            <option value="application">По заявке</option>
          </select>
          <ChevronDown size={14} />
        </label>
        <label className="select-wrap">
          <span>Вуз</span>
          <select value={universityFilter} onChange={(event) => onUniversity(event.target.value)}>
            <option value="">Любой вуз</option>
            {universities.map((university) => <option key={university} value={university}>{university}</option>)}
          </select>
          <ChevronDown size={14} />
        </label>
        <label className="select-wrap">
          <span>Факультет</span>
          <select value={facultyFilter} onChange={(event) => onFaculty(event.target.value)}>
            <option value="">Любой факультет</option>
            {faculties.map((faculty) => <option key={faculty} value={faculty}>{faculty}</option>)}
          </select>
          <ChevronDown size={14} />
        </label>
      </div>

      <div className="catalog-results-heading">
        <span>{searchInput ? 'Результаты поиска' : kindFilter === 'all' ? 'Все активности' : ({ event: 'Мероприятия', course: 'Курсы', club: 'Клубы' } satisfies Record<Activity['kind'], string>)[kindFilter]}</span>
        <span>{activities.length} найдено</span>
      </div>
      {activities.length ? (
        <div className="activity-grid">
          {activities.map((activity, index) => (
            <ActivityCard
              key={activity.id}
              activity={activity}
              index={index}
              planned={planIds.has(activity.id)}
              registrationStatus={registrations[activity.id] ?? activity.registration_status}
              onOpen={() => onOpen(activity)}
              onTogglePlan={() => onTogglePlan(activity)}
            />
          ))}
        </div>
      ) : (
        <EmptyState
          title="Ничего не найдено"
          description="Попробуй изменить запрос или сбросить фильтры."
          actionLabel="Сбросить фильтры"
          onAction={onClearFilters}
        />
      )}
    </div>
  )
}

function ActivityCard({
  activity,
  index,
  planned,
  registrationStatus,
  onOpen,
  onTogglePlan,
}: {
  activity: Activity
  index: number
  planned: boolean
  registrationStatus?: string | null
  onOpen: () => void
  onTogglePlan: () => void
}) {
  const startsAt = nextSession(activity)?.starts_at
  const date = shortDate(startsAt)
  const time = startsAt
    ? new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' }).format(new Date(startsAt))
    : 'Время уточняется'
  const artClass = `activity-art activity-art-${index % 4}`
  return (
    <article className="activity-card">
      <div className={artClass}>
        <span className="activity-art-top"><span>{kindLabels[activity.kind].toUpperCase()}</span><button className={`save-button ${planned ? 'save-button-active' : ''}`} aria-label={planned ? 'Убрать из планов' : 'Добавить в планы'} onClick={(event) => { event.stopPropagation(); onTogglePlan() }}>{planned ? <Check size={16} /> : <Bookmark size={16} />}</button></span>
        <span className="activity-art-shape" />
        <span className="activity-art-title">{activity.title}</span>
        <span className="activity-art-footer"><span>{date.day} {date.month}</span><span>{activity.online ? 'ONLINE' : activity.location || 'ITAM'}</span></span>
      </div>
      <div className="activity-card-content">
        <div className="activity-card-tags"><span className={`participation-tag participation-${activity.participation}`}>{participationLabels[activity.participation]}</span><span className="activity-audience-tag">{activityAudienceLabel(activity)}</span>{registrationStatus && <span className="status-tag">{registrationLabel(registrationStatus)}</span>}</div>
        <button className="activity-card-title" onClick={onOpen}>{activity.title}<ArrowUpRight size={17} /></button>
        <p>{activity.summary || activity.description}</p>
        <div className="activity-card-meta">
          <span><CalendarDays size={14} />{date.day} {date.month}</span>
          <span><Clock3 size={14} />{time}</span>
          <span><MapPin size={14} />{activity.online ? 'Онлайн' : activity.location || 'Место уточняется'}</span>
          <span>{activity.spots_remaining === null ? 'Мест без лимита' : activity.spots_remaining !== undefined ? `${activity.spots_remaining} мест` : 'Уточнить места'}</span>
        </div>
      </div>
    </article>
  )
}
