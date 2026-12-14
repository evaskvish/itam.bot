import { ArrowUpRight, Bookmark, CalendarDays, Check, Clock3, Eye, EyeOff, MapPin, Search } from 'lucide-react'
import { activityAudienceLabel, registrationLabel, nextSession } from '../../utils'
import { shortDate, kindLabels, participationLabels } from '../../ui-formatters'
import { EmptyState } from '../EmptyState'
import { FilterDropdown } from '../FilterDropdown'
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
  hiddenActivityIds,
  hiddenOnly,
  hiddenCount,
  registrations,
  onSearch,
  onKind,
  onParticipation,
  onPlannedOnly,
  onUniversity,
  onFaculty,
  onOpen,
  onTogglePlan,
  onToggleHidden,
  onHiddenOnly,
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
  hiddenActivityIds: Set<number>
  hiddenOnly: boolean
  hiddenCount: number
  registrations: Record<number, string>
  onSearch: (value: string) => void
  onKind: (value: KindFilter) => void
  onParticipation: (value: ParticipationFilter) => void
  onPlannedOnly: (value: boolean) => void
  onUniversity: (value: string) => void
  onFaculty: (value: string) => void
  onOpen: (activity: Activity) => void
  onTogglePlan: (activity: Activity) => void
  onToggleHidden: (activity: Activity) => void
  onHiddenOnly: (value: boolean) => void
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
        <div className="catalog-count"><strong>{activities.length.toString().padStart(2, '0')}</strong><span>{hiddenOnly ? <>скрытых активностей<br />в списке</> : plannedOnly ? <>активностей<br />в планах</> : <>активностей<br />под рукой</>}</span></div>
      </div>
      <div className="catalog-toolbar">
        <label className="search-box">
          <Search size={18} />
          <input value={searchInput} onChange={(event) => onSearch(event.target.value)} placeholder="Поиск по названию или теме" />
          <kbd>{navigator.platform.includes('Mac') ? '⌘ K' : 'Ctrl K'}</kbd>
        </label>
      </div>
      <div className="catalog-view-tabs" role="tablist" aria-label="Вид каталога">
        <button role="tab" aria-selected={!hiddenOnly && !plannedOnly} className={!hiddenOnly && !plannedOnly ? 'catalog-view-tab-active' : ''} onClick={() => { onHiddenOnly(false); onPlannedOnly(false) }}>Активности</button>
        <button role="tab" aria-selected={hiddenOnly} className={hiddenOnly ? 'catalog-view-tab-active' : ''} onClick={() => { onHiddenOnly(true); onPlannedOnly(false) }}>
          Скрытое <span>{hiddenCount}</span>
        </button>
        <button
          role="tab"
          aria-selected={!hiddenOnly && plannedOnly}
          className={!hiddenOnly && plannedOnly ? 'catalog-view-tab-active' : ''}
          title="Показать только активности, добавленные в планы"
          onClick={() => { onHiddenOnly(false); onPlannedOnly(true) }}
        >
          В планах
        </button>
      </div>
      <div className="filter-row">
        <div className="filter-pills" role="group" aria-label="Тип активности">
          {kinds.map(({ id, label }) => <button key={id} className={`filter-pill ${kindFilter === id ? 'filter-pill-active' : ''}`} onClick={() => onKind(id)}>{label}</button>)}
        </div>
        <FilterDropdown label="Участие" value={participationFilter} onChange={(value) => onParticipation(value as ParticipationFilter)} options={[
          { value: 'all', label: 'Любой формат' },
          { value: 'open', label: 'Без регистрации' },
          { value: 'one_click', label: 'В один клик' },
          { value: 'application', label: 'По заявке' },
        ]} />
        <FilterDropdown label="Вуз" value={universityFilter} onChange={onUniversity} options={[
          { value: '', label: 'Любой вуз' },
          ...universities.map((university) => ({ value: university, label: university })),
        ]} />
        <FilterDropdown label="Факультет" value={facultyFilter} onChange={onFaculty} options={[
          { value: '', label: 'Любой факультет' },
          ...faculties.map((faculty) => ({ value: faculty, label: faculty })),
        ]} />
      </div>

      <div className="catalog-results-heading">
        <span>{hiddenOnly ? 'Скрытые активности' : plannedOnly ? 'Активности в планах' : searchInput ? 'Результаты поиска' : kindFilter === 'all' ? 'Все активности' : ({ event: 'Мероприятия', course: 'Курсы', club: 'Клубы' } satisfies Record<Activity['kind'], string>)[kindFilter]}</span>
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
              hidden={hiddenActivityIds.has(activity.id)}
              registrationStatus={registrations[activity.id] ?? activity.registration_status}
              onOpen={() => onOpen(activity)}
              onTogglePlan={() => onTogglePlan(activity)}
              onToggleHidden={() => onToggleHidden(activity)}
            />
          ))}
        </div>
      ) : (
        <EmptyState
          title={hiddenOnly && hiddenCount === 0 ? 'Скрытых активностей нет' : 'Ничего не найдено'}
          description={hiddenOnly && hiddenCount === 0 ? 'Активности, которые ты скроешь, появятся здесь.' : 'Попробуй изменить запрос или сбросить фильтры.'}
          actionLabel={hiddenOnly && hiddenCount === 0 ? 'Вернуться в каталог' : 'Сбросить фильтры'}
          onAction={hiddenOnly && hiddenCount === 0 ? () => onHiddenOnly(false) : onClearFilters}
        />
      )}
    </div>
  )
}

function ActivityCard({
  activity,
  index,
  planned,
  hidden,
  registrationStatus,
  onOpen,
  onTogglePlan,
  onToggleHidden,
}: {
  activity: Activity
  index: number
  planned: boolean
  hidden: boolean
  registrationStatus?: string | null
  onOpen: () => void
  onTogglePlan: () => void
  onToggleHidden: () => void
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
        <span className="activity-art-top">
          <span>{kindLabels[activity.kind].toUpperCase()}</span>
          <span className="activity-card-actions">
            <button className={`save-button ${planned ? 'save-button-active' : ''}`} aria-label={planned ? 'Убрать из планов' : 'Добавить в планы'} title={planned ? 'Убрать из планов' : 'Добавить в планы'} onClick={(event) => { event.stopPropagation(); onTogglePlan() }}>{planned ? <Check size={16} /> : <Bookmark size={16} />}</button>
            <button className={`save-button ${hidden ? 'save-button-active' : ''}`} aria-label={hidden ? 'Вернуть в ленты' : 'Скрыть из лент'} title={hidden ? 'Вернуть в ленты' : 'Скрыть из лент'} aria-pressed={hidden} onClick={(event) => { event.stopPropagation(); onToggleHidden() }}>{hidden ? <EyeOff size={16} /> : <Eye size={16} />}</button>
          </span>
        </span>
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
