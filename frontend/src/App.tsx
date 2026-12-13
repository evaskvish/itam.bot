/** Экраны Mini App, Telegram-поток авторизации и действия участника. */
import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowDownRight,
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Bookmark,
  CalendarDays,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock3,
  Compass,
  ExternalLink,
  Filter,
  Flame,
  GraduationCap,
  Home,
  LogOut,
  MapPin,
  Menu,
  Search,
  Send,
  Sparkles,
  TicketCheck,
  Users,
  X,
} from 'lucide-react'
import {
  addPlan,
  ApiError,
  cancelRegistration,
  checkin,
  createMentorRequest,
  getActivities,
  getMembers,
  getMentors,
  getMe,
  getPlans,
  getPassport,
  getRecommendations,
  getServices,
  login,
  logout,
  register,
  removePlan,
} from './api'
import {
  demoActivities,
  demoMembers,
  demoMentors,
  demoServices,
} from './demo-data'
import type {
  Activity,
  AttendancePassport,
  Member,
  Mentor,
  Profile,
  Recommendation,
  ServiceCard,
} from './types'
import './App.css'
import './Aurora.css'

type Page = 'home' | 'catalog' | 'plans' | 'services' | 'profile'
type Connection = 'loading' | 'telegram' | 'preview' | 'error'
type DirectoryTab = 'mentors' | 'services' | 'people'
type KindFilter = 'all' | 'event' | 'course' | 'club'
type ParticipationFilter = 'all' | 'open' | 'one_click' | 'application'

const navigation: { id: Page; label: string; icon: typeof Home }[] = [
  { id: 'home', label: 'Главная', icon: Home },
  { id: 'catalog', label: 'Активности', icon: Compass },
  { id: 'plans', label: 'Мои планы', icon: CalendarDays },
  { id: 'profile', label: 'Профиль', icon: GraduationCap },
]

const kindLabels: Record<Activity['kind'], string> = {
  event: 'Событие',
  course: 'Курс',
  club: 'Клуб',
}

const participationLabels: Record<Activity['participation'], string> = {
  open: 'Без записи',
  one_click: 'Запись в один клик',
  application: 'По заявке',
}

const previewProfile: Profile = {
  id: 0,
  first_name: 'Участник',
  university: 'НИТУ МИСИС',
  faculty: 'ИТ',
  bio: '',
  telegram_id: 0,
  username: null,
  study_group: '',
  is_public: false,
  notifications_enabled: true,
  interests: ['комьюнити', 'разработка'],
}

const previewRecommendation: Recommendation = {
  activity: demoActivities[1],
  score: 5,
  reasons: ['Подойдёт для первого шага'],
  cold_start: true,
}

const todayLabel = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'long',
}).format(new Date())

function formatDate(value?: string) {
  if (!value) return 'Дата уточняется'
  return new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

function shortDate(value?: string) {
  if (!value) return { day: '—', month: '' }
  const date = new Date(value)
  return {
    day: new Intl.DateTimeFormat('ru-RU', { day: '2-digit' }).format(date),
    month: new Intl.DateTimeFormat('ru-RU', { month: 'short' }).format(date).replace('.', ''),
  }
}

function getErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.code === 'init_data_replayed') return 'Откройте Mini App заново, чтобы войти с новой Telegram-сессией.'
    if (error.status === 401) return 'Сессия истекла. Откройте Mini App заново.'
    if (error.status === 409) return error.message || 'Действие конфликтует с текущим статусом.'
    if (error.status === 422) return error.message || 'Проверьте заполнение формы.'
    if (error.status === 429) return 'Слишком много попыток. Попробуйте чуть позже.'
    return error.message || 'Не удалось выполнить запрос.'
  }
  return error instanceof Error ? error.message : 'Что-то пошло не так.'
}

function App() {
  const [telegramInitData] = useState(() => window.Telegram?.WebApp?.initData ?? '')
  const [connection, setConnection] = useState<Connection>(() =>
    telegramInitData ? 'loading' : 'preview',
  )
  const [accessToken, setAccessToken] = useState<string | null>(null)
  const [connectionError, setConnectionError] = useState('')
  const [canRetryLogin, setCanRetryLogin] = useState(true)
  const [page, setPage] = useState<Page>('home')
  const [intent, setIntent] = useState<'beginner' | 'team' | 'social' | 'grow'>('beginner')
  const [activities, setActivities] = useState<Activity[]>(() =>
    telegramInitData ? [] : demoActivities,
  )
  const [plans, setPlans] = useState<Activity[]>([])
  const [services, setServices] = useState<ServiceCard[]>(() =>
    telegramInitData ? [] : demoServices,
  )
  const [mentors, setMentors] = useState<Mentor[]>(() =>
    telegramInitData ? [] : demoMentors,
  )
  const [members, setMembers] = useState<Member[]>(() =>
    telegramInitData ? [] : demoMembers,
  )
  const [profile, setProfile] = useState<Profile | null>(() =>
    telegramInitData ? null : previewProfile,
  )
  const [passport, setPassport] = useState<AttendancePassport | null>(() =>
    telegramInitData ? null : { xp: 20, attendance_count: 2 },
  )
  const [recommendation, setRecommendation] = useState<Recommendation | null>(() =>
    telegramInitData ? null : previewRecommendation,
  )
  const [previewPlans, setPreviewPlans] = useState<number[]>([4])
  const [previewRegistrations, setPreviewRegistrations] = useState<Record<number, string>>({})
  const [selectedActivity, setSelectedActivity] = useState<Activity | null>(null)
  const [directoryTab, setDirectoryTab] = useState<DirectoryTab>('mentors')
  const [kindFilter, setKindFilter] = useState<KindFilter>('all')
  const [participationFilter, setParticipationFilter] =
    useState<ParticipationFilter>('all')
  const [plannedOnly, setPlannedOnly] = useState(false)
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [toast, setToast] = useState('')
  const [mentorMessage, setMentorMessage] = useState('')
  const [mentorTarget, setMentorTarget] = useState<Mentor | null | undefined>(undefined)
  const [checkinOpen, setCheckinOpen] = useState(false)
  const [checkinToken, setCheckinToken] = useState('')
  const [checkinBusy, setCheckinBusy] = useState(false)
  const [busyAction, setBusyAction] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [refreshVersion, setRefreshVersion] = useState(0)

  const allActivities = useMemo(() => {
    const byId = new Map<number, Activity>()
    for (const activity of [...activities, ...plans]) byId.set(activity.id, activity)
    return [...byId.values()]
  }, [activities, plans])

  const planIds = useMemo(
    () => new Set(connection === 'preview' ? previewPlans : plans.map((item) => item.id)),
    [connection, plans, previewPlans],
  )

  function chooseIntent(nextIntent: 'beginner' | 'team' | 'social' | 'grow') {
    setIntent(nextIntent)
    if (connection === 'preview') {
      const previewByIntent = { beginner: 1, team: 2, social: 4, grow: 5 }
      setRecommendation({
        activity: demoActivities[previewByIntent[nextIntent]],
        score: 5,
        reasons: ['Подойдёт для выбранного настроения'],
        cold_start: true,
      })
    }
  }

  const showToast = useCallback((message: string) => {
    setToast(message)
    window.setTimeout(() => setToast(''), 3400)
  }, [])

  const loadData = useCallback(async (token: string) => {
    const [me, catalog, myPlans, servicePage, mentorPage, passportData] =
      await Promise.all([
        getMe(token),
        getActivities(token, { limit: 100, sort: 'upcoming' }),
        getPlans(token),
        getServices(token),
        getMentors(token),
        getPassport(token),
      ])
    setProfile(me)
    setActivities(catalog.items)
    setPlans(myPlans.items.map((item) => item.activity))
    setServices(servicePage.items)
    setMentors(mentorPage.items)
    setPassport(passportData)
  }, [])

  useEffect(() => {
    const telegram = window.Telegram?.WebApp
    telegram?.ready()
    telegram?.expand()

    if (!telegramInitData) return

    let active = true
    login(telegramInitData)
      .then(async ({ access_token }) => {
        if (!active) return
        setAccessToken(access_token)
        await loadData(access_token)
        if (active) setConnection('telegram')
      })
      .catch((error: unknown) => {
        if (!active) return
        setConnectionError(getErrorMessage(error))
        setCanRetryLogin(!(error instanceof ApiError && error.code === 'init_data_replayed'))
        setConnection('error')
      })

    return () => {
      active = false
    }
  }, [loadData, refreshVersion, telegramInitData])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken) return
    let active = true
    getRecommendations(accessToken, intent)
      .then((response) => {
        if (active) setRecommendation(response.items[0] ?? null)
      })
      .catch((error: unknown) => {
        if (active) showToast(getErrorMessage(error))
      })
    return () => {
      active = false
    }
  }, [accessToken, connection, intent, showToast])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken || directoryTab !== 'people') return
    getMembers(accessToken)
      .then((response) => setMembers(response.items))
      .catch((error: unknown) => showToast(getErrorMessage(error)))
  }, [accessToken, connection, directoryTab, showToast])

  useEffect(() => {
    const timeout = window.setTimeout(() => setSearch(searchInput.trim()), 250)
    return () => window.clearTimeout(timeout)
  }, [searchInput])

  const filteredActivities = useMemo(() => {
    const needle = search.toLocaleLowerCase('ru')
    return allActivities.filter((activity) => {
      if (kindFilter !== 'all' && activity.kind !== kindFilter) return false
      if (participationFilter !== 'all' && activity.participation !== participationFilter)
        return false
      if (plannedOnly && !planIds.has(activity.id)) return false
      if (!needle) return true
      return [activity.title, activity.summary, activity.description, ...activity.tags]
        .join(' ')
        .toLocaleLowerCase('ru')
        .includes(needle)
    })
  }, [allActivities, kindFilter, participationFilter, plannedOnly, planIds, search])

  const upcoming = useMemo(
    () =>
      allActivities
        .filter((activity) => activity.sessions.some((session) => new Date(session.starts_at) > new Date()))
        .sort(
          (left, right) =>
            new Date(left.sessions[0]?.starts_at ?? 0).getTime() -
            new Date(right.sessions[0]?.starts_at ?? 0).getTime(),
        ),
    [allActivities],
  )

  async function togglePlan(activity: Activity) {
    if (connection === 'preview') {
      setPreviewPlans((current) =>
        current.includes(activity.id)
          ? current.filter((id) => id !== activity.id)
          : [...current, activity.id],
      )
      showToast(
        previewPlans.includes(activity.id)
          ? 'Убрали из планов · предпросмотр'
          : 'Добавили в планы · предпросмотр',
      )
      return
    }
    if (!accessToken) return
    setBusyAction(true)
    try {
      if (planIds.has(activity.id)) {
        await removePlan(accessToken, activity.id)
        showToast('Активность убрана из планов')
      } else {
        await addPlan(accessToken, activity.id)
        showToast('Добавили в планы')
      }
      await loadData(accessToken)
      setSelectedActivity((current) => (current?.id === activity.id ? { ...current, planned: !planIds.has(activity.id) } : current))
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  async function submitRegistration(activity: Activity, answers: Record<string, string>) {
    if (connection === 'preview') {
      const current = previewRegistrations[activity.id]
      setPreviewRegistrations((state) => ({
        ...state,
        [activity.id]: current === 'pending' ? 'pending' : activity.participation === 'application' ? 'pending' : 'confirmed',
      }))
      showToast(activity.participation === 'application' ? 'Заявка отправлена · предпросмотр' : 'Ты записан · предпросмотр')
      setSelectedActivity(null)
      return
    }
    if (!accessToken) return
    setBusyAction(true)
    try {
      await register(accessToken, activity.id, answers)
      showToast(activity.participation === 'application' ? 'Заявка отправлена' : 'Ты записан!')
      await loadData(accessToken)
      setSelectedActivity(null)
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  async function removeRegistration(activity: Activity) {
    if (connection === 'preview') {
      setPreviewRegistrations((state) => ({ ...state, [activity.id]: 'cancelled' }))
      showToast('Заявка отменена · предпросмотр')
      return
    }
    if (!accessToken) return
    setBusyAction(true)
    try {
      await cancelRegistration(accessToken, activity.id)
      showToast('Запись отменена')
      await loadData(accessToken)
      setSelectedActivity(null)
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  async function openRandomActivity() {
    if (connection === 'preview') {
      setSelectedActivity(demoActivities[Math.floor(Math.random() * demoActivities.length)])
      return
    }
    if (!accessToken) return
    try {
      const result = await getRecommendations(accessToken, intent, true)
      if (result) {
        setRecommendation(result)
        setSelectedActivity(result.activity)
      } else {
        showToast('Пока нет подходящих активностей')
      }
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function submitMentorRequest() {
    if (!mentorMessage.trim()) return
    if (connection === 'preview') {
      showToast('Запрос доступен после входа в Telegram')
      return
    }
    if (!accessToken) return
    setBusyAction(true)
    try {
      await createMentorRequest(accessToken, mentorTarget?.id ?? null, mentorMessage.trim())
      setMentorTarget(undefined)
      setMentorMessage('')
      showToast('Запрос отправлен координатору')
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  async function submitCheckin(value = checkinToken) {
    if (!value.trim()) return
    if (connection === 'preview') {
      showToast('Чекин доступен только в авторизованном Mini App')
      return
    }
    if (!accessToken) return
    setCheckinBusy(true)
    try {
      const result = await checkin(accessToken, value.trim())
      setCheckinOpen(false)
      setCheckinToken('')
      showToast(`Посещение отмечено · +${result.xp_awarded} XP`)
      const updatedPassport = await getPassport(accessToken)
      setPassport(updatedPassport)
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setCheckinBusy(false)
    }
  }

  async function handleLogout() {
    if (!accessToken) return
    try {
      await logout(accessToken)
      setAccessToken(null)
      setConnectionError('Сессия завершена. Закройте и заново откройте Mini App в Telegram.')
      setCanRetryLogin(false)
      setConnection('error')
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  if (connection === 'loading') {
    return (
      <div className="boot-screen">
        <div className="brand-mark">i.</div>
        <div className="boot-spinner" />
        <p>Открываем ITAM</p>
      </div>
    )
  }

  if (connection === 'error') {
    return (
      <div className="boot-screen error-screen">
        <div className="brand-mark">i.</div>
        <div className="error-illustration"><X size={25} /></div>
        <p className="error-title">Не получилось войти</p>
        <p className="error-copy">{connectionError}</p>
        {canRetryLogin && <button className="button button-dark" onClick={() => {
          setConnection('loading')
          setRefreshVersion((value) => value + 1)
        }}>
          Попробовать снова <ArrowRight size={16} />
        </button>}
      </div>
    )
  }

  const currentPageLabel = navigation.find((item) => item.id === page)?.label ?? 'Сообщество'

  return (
    <div className="app-shell theme-aurora">
      <aside className={`sidebar ${mobileMenuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark">i.</div>
          <span>itam<span className="brand-dot">.</span>bot</span>
          <button className="icon-button mobile-close" aria-label="Закрыть меню" onClick={() => setMobileMenuOpen(false)}>
            <X size={19} />
          </button>
        </div>

        <div className="sidebar-label">МЕНЮ</div>
        <nav className="side-nav" aria-label="Основная навигация">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-item ${page === id ? 'nav-item-active' : ''}`}
              key={id}
              onClick={() => {
                setPage(id)
                setMobileMenuOpen(false)
              }}
            >
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {id === 'plans' && planIds.size > 0 && <span className="nav-count">{planIds.size}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-promo">
          <div className="promo-spark"><Sparkles size={16} /></div>
          <p>Не знаешь, с чего начать?</p>
          <span>Пусть ITAM выберет за тебя</span>
          <button onClick={openRandomActivity}>Мне повезёт <ArrowUpRight size={14} /></button>
          <div className="promo-orbit orbit-one" />
          <div className="promo-orbit orbit-two" />
        </div>
        <button className="sidebar-profile" onClick={() => setPage('profile')}>
          <div className="avatar avatar-small">{profile?.first_name?.slice(0, 1) ?? 'У'}</div>
          <span className="profile-summary">
            <strong>{profile?.first_name || 'Участник'}</strong>
            <small>{connection === 'preview' ? 'Предпросмотр' : profile?.faculty || 'Участник ITAM'}</small>
          </span>
          <ChevronDown size={16} className="sidebar-profile-arrow" />
        </button>
      </aside>

      {mobileMenuOpen && <button className="mobile-backdrop" aria-label="Закрыть меню" onClick={() => setMobileMenuOpen(false)} />}

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button mobile-menu-button" aria-label="Открыть меню" onClick={() => setMobileMenuOpen(true)}>
            <Menu size={21} />
          </button>
          <div className="breadcrumb"><span>ITAM.BOT</span><ChevronRight size={14} /><strong>{currentPageLabel}</strong></div>
          <div className="topbar-right">
            <button className="checkin-trigger" onClick={() => setCheckinOpen(true)}>
              <TicketCheck size={17} /> <span>Отметить посещение</span>
            </button>
            <button className="avatar topbar-avatar" aria-label="Открыть профиль" onClick={() => setPage('profile')}>
              {profile?.first_name?.slice(0, 1) ?? 'У'}
            </button>
          </div>
        </header>

        {connection === 'preview' && (
          <div className="preview-notice">
            <span className="preview-pulse" />
            <span><strong>Режим предпросмотра</strong> · демо-данные, изменения не сохраняются</span>
            <span className="preview-notice-help">Открой Mini App в Telegram, чтобы войти</span>
          </div>
        )}

        <div className="page-content">
          {page === 'home' && (
            <HomePage
              profile={profile}
              passport={passport}
              planIds={planIds}
              upcoming={upcoming}
              recommendation={recommendation}
              intent={intent}
              onIntent={chooseIntent}
              onNavigate={setPage}
              onCommunity={(tab) => {
                setDirectoryTab(tab)
                setPage('services')
              }}
              onOpen={setSelectedActivity}
              onTogglePlan={togglePlan}
              onRandom={openRandomActivity}
            />
          )}
          {page === 'catalog' && (
            <CatalogPage
              activities={filteredActivities}
              searchInput={searchInput}
              kindFilter={kindFilter}
              participationFilter={participationFilter}
              plannedOnly={plannedOnly}
              planIds={planIds}
              registrations={previewRegistrations}
              onSearch={setSearchInput}
              onKind={setKindFilter}
              onParticipation={setParticipationFilter}
              onPlannedOnly={setPlannedOnly}
              onOpen={setSelectedActivity}
              onTogglePlan={togglePlan}
            />
          )}
          {page === 'plans' && (
            <PlansPage
              activities={connection === 'preview' ? allActivities.filter((item) => planIds.has(item.id)) : plans}
              registrations={previewRegistrations}
              onOpen={setSelectedActivity}
              onNavigate={setPage}
              onTogglePlan={togglePlan}
            />
          )}
          {page === 'services' && (
            <CommunityPage
              tab={directoryTab}
              mentors={mentors}
              services={services}
              members={connection === 'preview' ? demoMembers : members}
              onTab={setDirectoryTab}
              onNavigate={setPage}
              onRequest={(mentor) => {
                setMentorTarget(mentor)
                setMentorMessage('')
              }}
            />
          )}
          {page === 'profile' && (
            <ProfilePage
              profile={profile}
              passport={passport}
              planCount={planIds.size}
              connection={connection}
              onLogout={handleLogout}
              onCheckin={() => setCheckinOpen(true)}
            />
          )}
        </div>
      </main>

      <nav className="mobile-nav" aria-label="Навигация">
        {navigation.slice(0, 4).map(({ id, label, icon: Icon }) => (
          <button key={id} className={page === id ? 'mobile-nav-active' : ''} onClick={() => setPage(id)}>
            <Icon size={20} strokeWidth={1.8} /><span>{label}</span>
          </button>
        ))}
      </nav>

      {selectedActivity && (
        <ActivityDialog
          activity={selectedActivity}
          planned={planIds.has(selectedActivity.id)}
          registrationStatus={
            connection === 'preview'
              ? previewRegistrations[selectedActivity.id] ?? selectedActivity.registration_status
              : selectedActivity.registration_status
          }
          onClose={() => setSelectedActivity(null)}
          onTogglePlan={() => togglePlan(selectedActivity)}
          onRegister={(answers) => submitRegistration(selectedActivity, answers)}
          onCancel={() => removeRegistration(selectedActivity)}
          busy={busyAction}
        />
      )}

      {mentorTarget !== undefined && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setMentorTarget(undefined)
        }}>
          <section className="dialog-card request-dialog" role="dialog" aria-modal="true" aria-labelledby="request-title">
            <button className="dialog-close" aria-label="Закрыть" onClick={() => setMentorTarget(undefined)}><X size={19} /></button>
            <div className="dialog-kicker">МЕНТОРСКАЯ ПРОГРАММА</div>
            <h2 id="request-title">{mentorTarget ? `Запрос к ${mentorTarget.display_name}` : 'Найти своего ментора'}</h2>
            <p className="dialog-intro">Расскажи, с чем нужна помощь. Координатор подберёт подходящий формат.</p>
            <label className="field-label" htmlFor="mentor-message">Твой запрос</label>
            <textarea
              id="mentor-message"
              className="text-field"
              rows={4}
              maxLength={2000}
              placeholder="Например, хочу подготовиться к первой стажировке во frontend..."
              value={mentorMessage}
              onChange={(event) => setMentorMessage(event.target.value)}
            />
            <div className="dialog-actions">
              <button className="button button-quiet" onClick={() => setMentorTarget(undefined)}>Не сейчас</button>
              <button className="button button-dark" disabled={!mentorMessage.trim() || busyAction} onClick={submitMentorRequest}>
                Отправить запрос <Send size={15} />
              </button>
            </div>
          </section>
        </div>
      )}

      {checkinOpen && (
        <CheckinDialog
          token={checkinToken}
          busy={checkinBusy}
          onTokenChange={setCheckinToken}
          onClose={() => setCheckinOpen(false)}
          onSubmit={submitCheckin}
        />
      )}

      {toast && <div className="toast-message" role="status"><CheckCircle2 size={17} />{toast}</div>}
    </div>
  )
}

function HomePage({
  profile,
  passport,
  planIds,
  upcoming,
  recommendation,
  intent,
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
  intent: 'beginner' | 'team' | 'social' | 'grow'
  onIntent: (intent: 'beginner' | 'team' | 'social' | 'grow') => void
  onNavigate: (page: Page) => void
  onCommunity: (tab: DirectoryTab) => void
  onOpen: (activity: Activity) => void
  onTogglePlan: (activity: Activity) => void
  onRandom: () => void
}) {
  const firstName = profile?.first_name && profile.first_name !== 'Участник' ? profile.first_name : 'исследователь'
  const nextActivity = upcoming.find((activity) => planIds.has(activity.id))
  const featured = recommendation?.activity ?? upcoming[0]
  const moods = [
    { id: 'beginner', label: 'С нуля' },
    { id: 'team', label: 'Ищу команду' },
    { id: 'social', label: 'Потусить' },
    { id: 'grow', label: 'Вкачать скилл' },
  ] as const

  return (
    <div className="home-page">
      <div className="welcome-line">
        <div>
          <div className="eyebrow"><span className="eyebrow-dot" /> ТВОЁ IT-СООБЩЕСТВО</div>
          <h1>Привет, {firstName}<span className="wave">✳</span></h1>
          <p className="welcome-subtitle">Что хочется сегодня?</p>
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

      <div className="home-hero">
        <div className="hero-copy">
          <span className="hero-label"><Sparkles size={14} /> ПОДБОРКА ДЛЯ ТЕБЯ</span>
          <h2>{featured?.title ?? 'Начни с интереса'}<em>.</em></h2>
          <p>{recommendation?.reasons[0] ?? featured?.summary ?? 'Выбери настроение — найдём, куда двигаться.'}</p>
          <div className="hero-card-meta">
            <span><CalendarDays size={15} />{formatDate(featured?.sessions[0]?.starts_at)}</span>
            <span><MapPin size={15} />{featured?.location || 'Место уточняется'}</span>
          </div>
          <div className="hero-actions">
            <button className="button button-ink" onClick={() => featured && onOpen(featured)}>
              Посмотреть <ArrowRight size={16} />
            </button>
            <button className={`button hero-save ${featured && planIds.has(featured.id) ? 'hero-save-active' : ''}`} onClick={() => featured && onTogglePlan(featured)}>
              {featured && planIds.has(featured.id) ? <Check size={15} /> : <Bookmark size={15} />}
              {featured && planIds.has(featured.id) ? 'В планах' : 'В планы'}
            </button>
            <button className="hero-another" onClick={onRandom}>Другой вариант <ArrowUpRight size={14} /></button>
          </div>
          <div className="hero-index">01 <span /> 03</div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="hero-art-sun" />
          <div className="hero-art-orbit hero-art-orbit-one" />
          <div className="hero-art-orbit hero-art-orbit-two" />
          <div className="hero-art-card art-card-one"><span>ITAM / 01</span><Sparkles size={16} /></div>
          <div className="hero-art-card art-card-two"><Flame size={19} /><span>GO!</span></div>
          <div className="hero-art-caption">START<br />SOMETHING<br /><b>NEW.</b></div>
          <div className="hero-art-star">✳</div>
        </div>
      </div>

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
        <div className="passport-strip-stats"><strong>{passport?.xp ?? 0}<small> XP</small></strong><span>{passport?.attendance_count ?? 0} посещения</span></div>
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
  const date = shortDate(activity.sessions[0]?.starts_at)
  const startsAt = activity.sessions[0]?.starts_at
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

function CatalogPage({
  activities,
  searchInput,
  kindFilter,
  participationFilter,
  plannedOnly,
  planIds,
  registrations,
  onSearch,
  onKind,
  onParticipation,
  onPlannedOnly,
  onOpen,
  onTogglePlan,
}: {
  activities: Activity[]
  searchInput: string
  kindFilter: KindFilter
  participationFilter: ParticipationFilter
  plannedOnly: boolean
  planIds: Set<number>
  registrations: Record<number, string>
  onSearch: (value: string) => void
  onKind: (value: KindFilter) => void
  onParticipation: (value: ParticipationFilter) => void
  onPlannedOnly: (value: boolean) => void
  onOpen: (activity: Activity) => void
  onTogglePlan: (activity: Activity) => void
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
          <kbd>⌘ K</kbd>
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
      </div>

      <div className="catalog-results-heading">
        <span>{searchInput ? `Результаты поиска` : kindFilter === 'all' ? 'Все активности' : kindLabels[kindFilter].toLowerCase() + 'ы'}</span>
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
        <div className="empty-state">
          <div className="empty-state-icon"><Search size={23} /></div>
          <h3>Пока ничего не нашлось</h3>
          <p>Попробуй изменить запрос или фильтры.</p>
        </div>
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
  const date = shortDate(activity.sessions[0]?.starts_at)
  const startsAt = activity.sessions[0]?.starts_at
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
        <div className="activity-card-tags"><span className={`participation-tag participation-${activity.participation}`}>{participationLabels[activity.participation]}</span>{registrationStatus && registrationStatus !== 'cancelled' && <span className="status-tag">{registrationStatus === 'confirmed' ? 'Записан' : 'На рассмотрении'}</span>}</div>
        <button className="activity-card-title" onClick={onOpen}>{activity.title}<ArrowUpRight size={17} /></button>
        <p>{activity.summary || activity.description}</p>
        <div className="activity-card-meta"><span><Clock3 size={14} />{time}</span><span>{activity.spots_remaining === null ? 'Мест без лимита' : activity.spots_remaining !== undefined ? `${activity.spots_remaining} мест` : 'Уточнить места'}</span></div>
      </div>
    </article>
  )
}

function PlansPage({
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
            const date = shortDate(activity.sessions[0]?.starts_at)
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
                  <span className="status-dot" />{registrationStatus === 'confirmed' ? 'Ты записан' : registrationStatus === 'pending' ? 'Заявка на рассмотрении' : registrationStatus === 'rejected' ? 'Заявка отклонена' : 'В планах'}
                </div>
                <button className="icon-button plan-row-arrow" aria-label="Подробнее" onClick={() => onOpen(activity)}><ArrowUpRight size={18} /></button>
                <button className="plan-remove" onClick={() => onTogglePlan(activity)}>Убрать</button>
              </article>
            )
          })}
        </div>
      ) : (
        <div className="empty-state">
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

function CommunityPage({
  tab,
  mentors,
  services,
  members,
  onTab,
  onNavigate,
  onRequest,
}: {
  tab: DirectoryTab
  mentors: Mentor[]
  services: ServiceCard[]
  members: Member[]
  onTab: (tab: DirectoryTab) => void
  onNavigate: (page: Page) => void
  onRequest: (mentor: Mentor | null) => void
}) {
  const tabs: { id: DirectoryTab; label: string }[] = [
    { id: 'mentors', label: 'Менторы' },
    { id: 'services', label: 'Сервисы' },
    { id: 'people', label: 'Люди' },
  ]
  return (
    <div className="community-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> СИЛА ВМЕСТЕ</div><h1>Комьюнити<span className="heading-period">.</span></h1><p>Люди, которые могут подсказать, поддержать или собрать команду.</p></div>
        <button className="community-back" onClick={() => onNavigate('home')}><ArrowLeft size={15} /> На главную</button>
      </div>
      <div className="community-tabs" role="tablist">
        {tabs.map(({ id, label }) => <button role="tab" aria-selected={tab === id} key={id} className={tab === id ? 'community-tab-active' : ''} onClick={() => onTab(id)}>{label}{id === 'mentors' && <span>{mentors.length || ''}</span>}</button>)}
      </div>

      {tab === 'mentors' && (
        <div className="directory-content">
          <div className="directory-intro directory-intro-mentor"><div><span className="directory-intro-kicker">MENTORSHIP / 01</span><h2>Не обязательно<br />разбираться <em>в одиночку.</em></h2><p>Можно задать вопрос конкретному ментору или попросить координатора подобрать человека.</p><button className="button button-ink" onClick={() => onRequest(null)}>Подобрать ментора <ArrowRight size={15} /></button></div><div className="mentor-illustration" aria-hidden="true"><div className="mentor-orbit" /><div className="mentor-person">✳</div><span>ASK<br />MORE.</span></div></div>
          <div className="directory-heading"><h2>Менторы направления</h2><span>{mentors.length} профиля</span></div>
          <div className="mentor-grid">
            {mentors.map((mentor, index) => (
              <article className="mentor-card" key={mentor.id}>
                <div className={`mentor-avatar mentor-avatar-${index % 3}`}><span>{mentor.display_name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span className={`mentor-presence ${mentor.available ? 'mentor-presence-on' : ''}`} /></div>
                <div className="mentor-card-content"><div className="mentor-card-top"><span>{mentor.specialization}</span>{mentor.synthetic && <span className="synthetic-tag">ДЕМО</span>}</div><h3>{mentor.display_name}</h3><p>{mentor.bio}</p><button className="mentor-request-link" disabled={!mentor.available} onClick={() => onRequest(mentor)}>{mentor.available ? 'Запросить ментора' : 'Сейчас недоступен'} <ArrowUpRight size={15} /></button></div>
              </article>
            ))}
          </div>
        </div>
      )}
      {tab === 'services' && (
        <div className="directory-content">
          <div className="directory-heading"><div><h2>Пространства для роста</h2><p>Сервисы и точки входа в ITAM-сообщество.</p></div><span>{services.length} сервиса</span></div>
          <div className="service-grid">
            {services.map((service, index) => (
              <article className={`service-card service-card-${index % 3}`} key={service.id}>
                <div className="service-card-top"><span className="service-number">0{index + 1}</span><ArrowUpRight size={18} /></div>
                <div className="service-card-icon">{index === 0 ? <Users size={21} /> : index === 1 ? <Compass size={21} /> : <GraduationCap size={21} />}</div>
                <h3>{service.title}</h3><p>{service.description}</p>
                <div className="service-card-bottom"><span>{service.synthetic ? 'ИНФОРМАЦИЯ · ДЕМО' : service.kind.toUpperCase()}</span>{service.url ? <a href={service.url} target="_blank" rel="noreferrer">Перейти <ExternalLink size={14} /></a> : <span className="service-no-link">Ссылка уточняется</span>}</div>
              </article>
            ))}
          </div>
        </div>
      )}
      {tab === 'people' && (
        <div className="directory-content">
          <div className="directory-heading"><div><h2>Открытые профили</h2><p>Участники, которые решили быть видимыми сообществу.</p></div><span>{members.length} участника</span></div>
          {members.length ? <div className="people-grid">{members.map((member, index) => <article className="person-card" key={member.id}><div className={`person-avatar person-avatar-${index % 4}`}>{member.first_name.slice(0, 1)}</div><div><h3>{member.first_name}</h3><span>{[member.faculty, member.university].filter(Boolean).join(' · ') || 'Участник ITAM'}</span><p>{member.bio || 'Открыт к новым знакомствам и идеям.'}</p></div><button className="icon-button" aria-label="Профиль участника"><ArrowUpRight size={17} /></button></article>)}</div> : <div className="empty-state"><div className="empty-state-icon"><Users size={23} /></div><h3>Пока открытых профилей нет</h3><p>Загляни позже — новые участники появляются постоянно.</p></div>}
          <p className="privacy-note"><span>i</span> Здесь видны только участники, которые включили публичный профиль. Контакты и Telegram username не показываются.</p>
        </div>
      )}
    </div>
  )
}

function ProfilePage({
  profile,
  passport,
  planCount,
  connection,
  onLogout,
  onCheckin,
}: {
  profile: Profile | null
  passport: AttendancePassport | null
  planCount: number
  connection: Connection
  onLogout: () => void
  onCheckin: () => void
}) {
  return (
    <div className="profile-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> ТВОЯ ИСТОРИЯ</div><h1>Профиль<span className="heading-period">.</span></h1><p>Маленькие шаги тоже складываются в большой путь.</p></div>
      </div>
      <section className="profile-cover">
        <div className="profile-cover-orbit profile-cover-orbit-one" /><div className="profile-cover-orbit profile-cover-orbit-two" />
        <div className="profile-identity"><div className="profile-avatar-large">{profile?.first_name?.slice(0, 1) ?? 'У'}</div><div><span className="profile-kicker">ITAM COMMUNITY MEMBER</span><h2>{profile?.first_name || 'Участник ITAM'}</h2><span>{[profile?.faculty, profile?.university].filter(Boolean).join(' · ') || 'Заполни профиль, чтобы рассказать о себе'}</span></div></div>
        <div className="profile-cover-badge"><Sparkles size={15} /> твоя история участия</div>
      </section>
      <div className="passport-grid">
        <article className="passport-card passport-xp"><span className="passport-label"><Flame size={16} /> XP УЧАСТИЯ</span><strong>{passport?.xp ?? 0}<small>xp</small></strong><span>За реальные чекины на событиях</span><div className="xp-decoration">+</div></article>
        <article className="passport-card passport-visits"><span className="passport-label"><CheckCircle2 size={16} /> ПОСЕЩЕНИЯ</span><strong>{passport?.attendance_count ?? 0}</strong><span>Встреч, на которых ты был</span><div className="visit-stamps">{Array.from({ length: Math.min(passport?.attendance_count ?? 0, 6) }).map((_, index) => <span key={index}><Check size={11} /></span>)}</div></article>
        <article className="passport-card passport-plans"><span className="passport-label"><CalendarDays size={16} /> В ПЛАНАХ</span><strong>{planCount}</strong><span>Историй, которые ещё впереди</span><div className="plans-decoration">→</div></article>
      </div>
      <div className="passport-note"><span className="note-star">✳</span><p><strong>Это паспорт участия, а не навыков.</strong> XP показывает, что ты был частью сообщества. Он не подтверждает компетенции и не заменяет оценку знаний.</p></div>
      <div className="profile-actions">
        <button className="profile-action-card" onClick={onCheckin}><span className="profile-action-icon"><TicketCheck size={18} /></span><span><strong>Отметить посещение</strong><small>Введи код или сканируй QR</small></span><ArrowUpRight size={17} /></button>
        {connection === 'telegram' && <button className="profile-action-card profile-logout" onClick={onLogout}><span className="profile-action-icon"><LogOut size={18} /></span><span><strong>Выйти из аккаунта</strong><small>Токен будет отозван</small></span><ArrowUpRight size={17} /></button>}
      </div>
    </div>
  )
}

function ActivityDialog({
  activity,
  planned,
  registrationStatus,
  onClose,
  onTogglePlan,
  onRegister,
  onCancel,
  busy,
}: {
  activity: Activity
  planned: boolean
  registrationStatus?: string | null
  onClose: () => void
  onTogglePlan: () => void
  onRegister: (answers: Record<string, string>) => void
  onCancel: () => void
  busy: boolean
}) {
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState('')
  const session = activity.sessions[0]
  const alreadyRegistered = registrationStatus === 'pending' || registrationStatus === 'confirmed'

  function submit() {
    const required = activity.questions.filter((question) => question.required)
    const missing = required.find((question) => !answers[question.key]?.trim())
    if (missing) {
      setFormError(`Заполни поле «${missing.label}»`)
      return
    }
    setFormError('')
    onRegister(answers)
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="dialog-card activity-dialog" role="dialog" aria-modal="true" aria-labelledby="activity-dialog-title">
        <button className="dialog-close" aria-label="Закрыть" onClick={onClose}><X size={19} /></button>
        <div className={`dialog-art activity-art-${activity.id % 4}`}>
          <span>{kindLabels[activity.kind].toUpperCase()}</span><span className="dialog-art-shape" /><span className="dialog-art-id">ITAM / {String(activity.id).padStart(2, '0')}</span>
        </div>
        <div className="dialog-body">
          <div className="tag-row"><span className="tag tag-dark">{participationLabels[activity.participation]}</span>{activity.tags.slice(0, 3).map((tag) => <span className="tag" key={tag}>#{tag}</span>)}</div>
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
          {activity.questions.length > 0 && !alreadyRegistered && activity.participation === 'application' && (
            <div className="application-form"><div className="form-section-heading">Заявка на участие <span>пара минут</span></div>{activity.questions.map((question) => <label className="field-label" key={question.key}>{question.label}{question.required && <em> *</em>}<textarea className="text-field" rows={3} maxLength={question.max_length} value={answers[question.key] ?? ''} onChange={(event) => setAnswers((state) => ({ ...state, [question.key]: event.target.value }))} placeholder="Расскажи немного о себе..." /></label>)}{formError && <p className="form-error">{formError}</p>}</div>
          )}
          {alreadyRegistered && <div className="registration-notice"><CheckCircle2 size={18} /><span><strong>{registrationStatus === 'confirmed' ? 'Ты записан' : 'Заявка отправлена'}</strong><small>{registrationStatus === 'confirmed' ? 'До встречи на событии!' : 'Организаторы скоро рассмотрят заявку.'}</small></span><button onClick={onCancel} disabled={busy}>Отменить</button></div>}
          <div className="dialog-actions dialog-actions-sticky">
            <button className={`button button-outline ${planned ? 'button-saved' : ''}`} onClick={onTogglePlan} disabled={busy}>{planned ? <Check size={15} /> : <Bookmark size={15} />}{planned ? 'В планах' : 'Добавить в планы'}</button>
            {activity.participation !== 'open' && !alreadyRegistered && <button className="button button-dark" onClick={submit} disabled={busy}>{busy ? 'Отправляем…' : activity.participation === 'application' ? 'Подать заявку' : 'Записаться'} <ArrowRight size={15} /></button>}
            {activity.participation === 'open' && <button className="button button-dark" onClick={onClose}>Понятно <Check size={15} /></button>}
          </div>
        </div>
      </section>
    </div>
  )
}

function CheckinDialog({
  token,
  busy,
  onTokenChange,
  onClose,
  onSubmit,
}: {
  token: string
  busy: boolean
  onTokenChange: (value: string) => void
  onClose: () => void
  onSubmit: (value?: string) => void
}) {
  function scanQr() {
    const telegram = window.Telegram?.WebApp
    if (!telegram?.showScanQrPopup) return
    telegram.showScanQrPopup({ text: 'Наведите камеру на QR-код чекина' }, (value) => {
      telegram.closeScanQrPopup?.()
      onTokenChange(value)
      onSubmit(value)
      return true
    })
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="dialog-card checkin-dialog" role="dialog" aria-modal="true" aria-labelledby="checkin-title">
        <button className="dialog-close" aria-label="Закрыть" onClick={onClose}><X size={19} /></button>
        <div className="checkin-graphic"><div className="checkin-qr-placeholder"><span /><span /><span /><i /><i /><i /></div><div className="checkin-spark checkin-spark-one">✳</div><div className="checkin-spark checkin-spark-two">✦</div></div>
        <div className="dialog-kicker">ТВОЁ ПРИСУТСТВИЕ ИМЕЕТ ЗНАЧЕНИЕ</div>
        <h2 id="checkin-title">Ты здесь —<br /><em>отметься.</em></h2>
        <p className="dialog-intro">Отсканируй QR-код организатора или введи код вручную.</p>
        <label className="field-label" htmlFor="checkin-code">Код чекина</label>
        <input id="checkin-code" className="text-field checkin-input" autoComplete="off" value={token} onChange={(event) => onTokenChange(event.target.value)} placeholder="Вставь код сюда" onKeyDown={(event) => { if (event.key === 'Enter') onSubmit() }} />
        <button className="button button-lime checkin-submit" disabled={!token.trim() || busy} onClick={() => onSubmit()}>{busy ? 'Проверяем…' : 'Подтвердить посещение'} <ArrowRight size={16} /></button>
        <button className="checkin-scan-link" onClick={scanQr} disabled={!window.Telegram?.WebApp?.showScanQrPopup}><span>▦</span> Сканировать QR-код</button>
        {!window.Telegram?.WebApp?.showScanQrPopup && <p className="checkin-hint">Сканирование доступно в приложении Telegram. На компьютере введи код вручную.</p>}
      </section>
    </div>
  )
}

export default App
