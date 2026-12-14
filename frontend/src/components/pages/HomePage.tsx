import { useRef, useState } from 'react'
import { ArrowRight, ArrowUpRight, Bookmark, CalendarDays, Check, ChevronRight, Clock3, Compass, Flame, GraduationCap, MapPin, Search, Sparkles, Users } from 'lucide-react'
import { russianPlural, nextSession } from '../../utils'
import { formatDate, shortDate, kindLabels, todayLabel } from '../../ui-formatters'
import { Mascot } from '../Mascot'
import type { Profile, AttendancePassport, Activity, Recommendation } from '../../types'
import type { Intent, Page, DirectoryTab } from '../../app-types'

export function HomePage({
  profile,
  passport,
  planIds,
  upcoming,
  recommendation,
  intent,
  onReaction,
  reaction,
  heroIndex,
  mascotMessage,
  searchInput,
  onSearch,
  onIntent,
  onNavigate,
  onCommunity,
  onOpen,
  onTogglePlan,
  onRandom,
}: {
  profile: Profile | null
  passport: AttendancePassport | null
  planIds: Set<number>
  upcoming: Activity[]
  recommendation: Recommendation | null
  intent: Intent
  onIntent: (intent: Intent) => void
  onNavigate: (page: Page) => void
  onCommunity: (tab: DirectoryTab) => void
  onOpen: (activity: Activity) => void
  onTogglePlan: (activity: Activity) => void
  onRandom: () => void
  onReaction: (value: 'like' | 'dislike') => void
  reaction: 'like' | 'dislike' | null
  heroIndex: number
  mascotMessage: string
  searchInput: string
  onSearch: (value: string) => void
}) {
  const firstName = profile?.first_name && profile.first_name !== 'Участник' ? profile.first_name : 'исследователь'
  const nextActivity = upcoming.find((activity) => planIds.has(activity.id))
  const featured = recommendation?.activity ?? upcoming[0]
  const [swipeDirection, setSwipeDirection] = useState<'left' | 'right' | ''>('')
  const swipeStart = useRef<number | null>(null)
  const moods = [
    { id: 'beginner', label: 'С нуля' },
    { id: 'team', label: 'Ищу команду' },
    { id: 'social', label: 'Потусить' },
    { id: 'grow', label: 'Вкачать скилл' },
    { id: 'explore', label: 'Исследовать' },
  ] as const

  return (
    <div className="home-page">
      <div className="welcome-line">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> ТВОЁ IT-СООБЩЕСТВО</div>
          <h1>Привет, {firstName}<span className="wave">✳</span></h1>
          <p className="welcome-subtitle">Что хочется сегодня?</p>
          <form className="home-catalog-search" onSubmit={(event) => { event.preventDefault(); onNavigate('catalog') }}>
            <label className="home-search-box">
              <Search size={17} aria-hidden="true" />
              <input aria-label="Быстрый поиск активностей" value={searchInput} onChange={(event) => onSearch(event.target.value)} placeholder="Найти событие, клуб или курс" />
            </label>
            <button type="submit"><span>Каталог</span><ArrowRight size={16} /></button>
          </form>
          <div className="intent-switcher" role="group" aria-label="Выбери настроение">
            {moods.map(({ id, label }) => (
              <button key={id} className={intent === id ? 'intent-active' : ''} onClick={() => onIntent(id)}>{label}</button>
            ))}
          </div>
        </div>
        <div className="today-date">
          <span>СЕГОДНЯ</span>
          <strong>{todayLabel}</strong>
        </div>
      </div>

      <div
        className={`home-hero ${swipeDirection ? `home-hero-swipe-${swipeDirection}` : ''}`}
        onTouchStart={(event) => {
          if (event.target instanceof Element && event.target.closest('button, a')) return
          swipeStart.current = event.changedTouches[0]?.clientX ?? null
        }}
        onTouchEnd={(event) => {
          const start = swipeStart.current
          swipeStart.current = null
          const end = event.changedTouches[0]?.clientX
          if (start === null || end === undefined || Math.abs(end - start) < 70) return
          if (end < start) {
            setSwipeDirection('left')
            onRandom()
          } else if (featured) {
            setSwipeDirection('right')
            onTogglePlan(featured)
          }
        }}
        onTransitionEnd={() => setSwipeDirection('')}
      >
        <div className="hero-copy">
          <span className="hero-label"><Sparkles size={14} /> ПОДБОРКА ДЛЯ ТЕБЯ</span>
          <h2>{featured?.title ?? 'Начни с интереса'}<em>.</em></h2>
          <p>{recommendation?.reasons[0] ?? featured?.summary ?? 'Выбери настроение — найдём, куда двигаться.'}</p>
          <div className="hero-card-meta">
            <span><CalendarDays size={15} />{formatDate(featured ? nextSession(featured)?.starts_at : undefined)}</span>
            <span><MapPin size={15} />{featured?.location || 'Место уточняется'}</span>
          </div>
          <div className="hero-actions">
            <button className="button button-ink" disabled={!featured} onClick={() => featured && onOpen(featured)}>
              Посмотреть <ArrowRight size={16} />
            </button>
            <button className={`button hero-save ${featured && planIds.has(featured.id) ? 'hero-save-active' : ''}`} disabled={!featured} onClick={() => featured && onTogglePlan(featured)}>
              {featured && planIds.has(featured.id) ? <Check size={15} /> : <Bookmark size={15} />}
              {featured && planIds.has(featured.id) ? 'В планах' : 'В планы'}
            </button>
            <button className="hero-another" onClick={onRandom}>Другой вариант <ArrowUpRight size={14} /></button>
          </div>
          <div className="hero-feedback">
            <button aria-pressed={reaction === 'like'} onClick={() => onReaction('like')}>Нравится</button>
            <button aria-pressed={reaction === 'dislike'} onClick={() => onReaction('dislike')}>Не подходит</button>
          </div>
          <div className="hero-index">{String(heroIndex).padStart(2, '0')} <span /> 03</div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="hero-art-sun" />
          <div className="hero-art-orbit hero-art-orbit-one" />
          <div className="hero-art-orbit hero-art-orbit-two" />
          <div className="hero-art-card art-card-one"><span>ITAM / 01</span><Sparkles size={16} /></div>
          <div className="hero-art-card art-card-two"><Flame size={19} /><span>GO!</span></div>
          <div className="hero-art-caption">START<br />SOMETHING<br /><b>NEW.</b></div>
          <div className="hero-art-star"><Sparkles size={27} /></div>
        </div>
      </div>
      <div className={`mascot-bubble mascot-${intent}`} role="status"><Mascot variant={intent} className="mascot-art" /><div><p>{mascotMessage || ({
        beginner: 'Любопытство — отличный первый шаг.',
        team: 'Ищем людей, с которыми идеи становятся проектами.',
        social: 'Сегодня хороший день для новых знакомств.',
        grow: 'Маленький шаг — тоже движение вперёд.',
        explore: 'Давай посмотрим, что ещё есть в ITAM.',
      }[intent])}</p><small>Свайпни влево за другим вариантом или вправо, чтобы добавить в планы.</small></div></div>

      <section className="section-block">
        <div className="section-heading">
          <div><div className="eyebrow">ТВОЯ СЛЕДУЮЩАЯ ТОЧКА</div><h2>Ближайшее в планах</h2></div>
          <button className="text-link" onClick={() => onNavigate('plans')}>Все планы <ArrowUpRight size={15} /></button>
        </div>
        {nextActivity ? (
          <UpcomingRow activity={nextActivity} onOpen={onOpen} />
        ) : upcoming[0] ? (
          <UpcomingRow activity={upcoming[0]} onOpen={onOpen} />
        ) : (
          <div className="empty-panel">Пока нет ближайших событий. Добавь активность в планы.</div>
        )}
      </section>

      <section className="passport-strip">
        <div className="passport-strip-copy"><span><Flame size={16} /></span><div><strong>Твоё участие — твоя история</strong><small>Паспорт показывает чекины, а не навыки</small></div></div>
        <div className="passport-strip-stats"><strong>{passport?.xp ?? 0}<small> XP</small></strong><span>{russianPlural(passport?.attendance_count ?? 0, ['посещение', 'посещения', 'посещений'])}</span></div>
        <button onClick={() => onNavigate('profile')}>Мой паспорт <ArrowUpRight size={15} /></button>
      </section>

      <section className="section-block service-shortcuts">
        <div className="section-heading">
          <div><div className="eyebrow">СВОИ ЛЮДИ И МЕСТА</div><h2>Комьюнити рядом</h2></div>
        </div>
        <div className="shortcut-grid">
          <button className="shortcut-card shortcut-mentor" onClick={() => onCommunity('mentors')}>
            <span className="shortcut-icon"><GraduationCap size={19} /></span><span><strong>Менторы</strong><small>Найди того, кто подскажет</small></span><ArrowUpRight size={17} />
          </button>
          <button className="shortcut-card shortcut-people" onClick={() => onCommunity('people')}>
            <span className="shortcut-icon"><Users size={19} /></span><span><strong>Люди</strong><small>Знакомься и находи команду</small></span><ArrowUpRight size={17} />
          </button>
          <button className="shortcut-card shortcut-services" onClick={() => onCommunity('services')}>
            <span className="shortcut-icon"><Compass size={19} /></span><span><strong>Сервисы ITAM</strong><small>Всё полезное в одном месте</small></span><ArrowUpRight size={17} />
          </button>
        </div>
      </section>
    </div>
  )
}

function UpcomingRow({ activity, onOpen }: { activity: Activity; onOpen: (item: Activity) => void }) {
  const startsAt = nextSession(activity)?.starts_at
  const date = shortDate(startsAt)
  const time = startsAt
    ? new Intl.DateTimeFormat('ru-RU', { hour: '2-digit', minute: '2-digit' }).format(new Date(startsAt))
    : 'Время уточняется'
  return (
    <button className="upcoming-row" onClick={() => onOpen(activity)}>
      <div className="upcoming-date"><strong>{date.day}</strong><span>{date.month}</span></div>
      <div className="upcoming-info"><span className="upcoming-kind">{kindLabels[activity.kind].toUpperCase()} · {activity.online ? 'ОНЛАЙН' : activity.location || 'МЕСТО УТОЧНЯЕТСЯ'}</span><strong>{activity.title}</strong><span>{activity.summary}</span></div>
      <div className="upcoming-time"><Clock3 size={15} />{time}</div>
      <ChevronRight className="upcoming-arrow" size={19} />
    </button>
  )
}
