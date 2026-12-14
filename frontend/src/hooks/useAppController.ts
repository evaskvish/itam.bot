import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  addPlan,
  addActivitySession,
  ApiError,
  cancelRegistration,
  cancelMentorRequest,
  checkin,
  createActivity,
  createMentorRequest,
  decideMentorRequest,
  decideRegistration,
  getAttendance,
  getActivities,
  getMember,
  getMembers,
  getMentors,
  getMe,
  getMentorRequests,
  getOrganizerMentorRequests,
  getOrganizerRegistrations,
  getPlans,
  getPassport,
  getRecommendations,
  getRegistrations,
  getSchedule,
  getServices,
  issueCheckinToken,
  login,
  logout,
  reactToActivity,
  register,
  removeReaction,
  removePlan,
  updateProfile,
  updateRegistrationAnswers,
  updateActivity,
} from '../api'
import type { OrganizerActivityInput } from '../api'
import { demoActivities, demoMembers, demoMentors, demoServices } from '../demo-data'
import type { Activity, Attendance, AttendancePassport, Member, Mentor, MentorRequest, Profile, Recommendation, Registration, ScheduleItem, ServiceCard } from '../types'
import { filterActivitiesByVisibility, nextSession, parseHiddenActivityIds } from '../utils'
import type { Connection, DirectoryTab, Intent, KindFilter, Page, ParticipationFilter, ProfileChanges } from '../app-types'

const previewProfile: Profile = {
  id: 0,
  photo_url: null,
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

function getErrorMessage(error: unknown) {
  if (error instanceof ApiError) {
    if (error.code === 'init_data_replayed') return 'Откройте Mini App заново, чтобы войти с новой Telegram-сессией.'
    if (error.status === 401) return 'Сессия истекла. Откройте Mini App заново.'
    if (error.code === 'activity_full') return 'Мест больше нет. Выбери другую активность.'
    if (error.code === 'expired_token') return 'QR-код истёк. Попроси организатора выпустить новый токен.'
    if (error.status === 409) return error.message || 'Действие конфликтует с текущим статусом.'
    if (error.status === 422) return error.message || 'Проверьте заполнение формы.'
    if (error.status === 429) return 'Слишком много попыток. Попробуйте чуть позже.'
    return error.message || 'Не удалось выполнить запрос.'
  }
  return error instanceof Error ? error.message : 'Что-то пошло не так.'
}

function loadHiddenActivityIds(owner: string) {
  try {
    return parseHiddenActivityIds(
      window.localStorage.getItem(`itam:hidden-activity-ids:v1:${owner}`),
    )
  } catch (error) {
    console.error('Unable to load hidden activities', error)
    return []
  }
}

export function useAppController() {
  const [telegramInitData] = useState(() => window.Telegram?.WebApp?.initData ?? '')
  const [connection, setConnection] = useState<Connection>(() =>
    telegramInitData ? 'loading' : 'preview',
  )
  const [accessToken, setAccessToken] = useState<string | null>(null)
  const [connectionError, setConnectionError] = useState('')
  const [canRetryLogin, setCanRetryLogin] = useState(true)
  const [page, setPage] = useState<Page>('home')
  const [intent, setIntent] = useState<Intent>('beginner')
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
  const [universityFilter, setUniversityFilter] = useState('')
  const [facultyFilter, setFacultyFilter] = useState('')
  const [activityError, setActivityError] = useState('')
  const [checkinError, setCheckinError] = useState('')
  const [mascotMessage, setMascotMessage] = useState('')
  const [search, setSearch] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [toast, setToast] = useState('')
  const [toastMascot, setToastMascot] = useState(false)
  const toastTimer = useRef<number | null>(null)
  const [mentorMessage, setMentorMessage] = useState('')
  const [mentorTarget, setMentorTarget] = useState<Mentor | null | undefined>(undefined)
  const [checkinOpen, setCheckinOpen] = useState(false)
  const [checkinToken, setCheckinToken] = useState('')
  const [checkinBusy, setCheckinBusy] = useState(false)
  const [busyAction, setBusyAction] = useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [memberSearch, setMemberSearch] = useState('')
  const [memberInterest, setMemberInterest] = useState('')
  const [memberUniversity, setMemberUniversity] = useState('')
  const [memberFaculty, setMemberFaculty] = useState('')
  const [selectedMember, setSelectedMember] = useState<Member | null>(null)
  const [profileEdit, setProfileEdit] = useState(false)
  const [profileSaving, setProfileSaving] = useState(false)
  const [registrations, setRegistrations] = useState<Registration[]>([])
  const [schedule, setSchedule] = useState<ScheduleItem[]>([])
  const [attendance, setAttendance] = useState<Attendance[]>([])
  const [mentorRequests, setMentorRequests] = useState<MentorRequest[]>([])
  const [myActivityLoaded, setMyActivityLoaded] = useState(false)
  const [registrationAnswers, setRegistrationAnswers] = useState<Record<number, Record<string, string>>>({})
  const [recommendationReaction, setRecommendationReaction] = useState<'like' | 'dislike' | null>(null)
  const [hiddenActivityIds, setHiddenActivityIds] = useState<number[]>(() =>
    profile ? loadHiddenActivityIds(`profile-${profile.id}`) : [],
  )
  const [showHiddenActivities, setShowHiddenActivities] = useState(false)
  const [heroIndex, setHeroIndex] = useState(1)
  const [activityEditId, setActivityEditId] = useState<number | null>(null)
  const [isOrganizer, setIsOrganizer] = useState<boolean | null>(null)
  const [organizerRequests, setOrganizerRequests] = useState<MentorRequest[]>([])
  const [organizerActivityList, setOrganizerActivityList] = useState<Activity[]>([])
  const [organizerRegistrations, setOrganizerRegistrations] = useState<Registration[]>([])
  const [organizerToken, setOrganizerToken] = useState('')

  const allActivities = useMemo(() => {
    const byId = new Map<number, Activity>()
    for (const activity of [...activities, ...plans]) byId.set(activity.id, activity)
    return [...byId.values()]
  }, [activities, plans])

  const planIds = useMemo(
    () => new Set(connection === 'preview' ? previewPlans : plans.map((item) => item.id)),
    [connection, plans, previewPlans],
  )

  function chooseIntent(nextIntent: Intent) {
    setIntent(nextIntent)
    setHeroIndex(1)
    setRecommendationReaction(null)
    setMascotMessage({
      beginner: 'Любопытство — отличный первый шаг.',
      team: 'Ищем людей, с которыми идеи становятся проектами.',
      social: 'Сегодня хороший день для новых знакомств.',
      grow: 'Маленький шаг — тоже движение вперёд.',
      explore: 'Давай посмотрим, что ещё есть в ITAM.',
    }[nextIntent])
    if (connection === 'preview') {
      const previewByIntent: Record<Intent, number> = { beginner: 1, team: 2, social: 4, grow: 5, explore: 0 }
      const preferredActivity = demoActivities[previewByIntent[nextIntent]]
      const activity = hiddenActivityIds.includes(preferredActivity.id)
        ? demoActivities.find((item) => !hiddenActivityIds.includes(item.id))
        : preferredActivity
      setRecommendation(activity ? {
        activity,
        score: 5,
        reasons: ['Подойдёт для выбранного настроения'],
        cold_start: true,
      } : null)
    }
  }

  const showToast = useCallback((message: string, withMascot = false) => {
    setToast(message)
    setToastMascot(withMascot)
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => {
      setToast('')
      setToastMascot(false)
      toastTimer.current = null
    }, 3400)
  }, [])

  const hiddenStorageOwner = profile ? `profile-${profile.id}` : connection === 'preview' ? 'preview' : null

  useEffect(() => () => {
    if (toastTimer.current !== null) window.clearTimeout(toastTimer.current)
  }, [])

  const loadData = useCallback(async (token: string) => {
    const [me, catalog, myPlans, servicePage, mentorPage, passportData, registrationPage] =
      await Promise.all([
        getMe(token),
        getActivities(token, { limit: 100, sort: 'upcoming' }),
        getPlans(token),
        getServices(token),
        getMentors(token),
        getPassport(token),
        getRegistrations(token),
      ])
    setProfile(me)
    setHiddenActivityIds(loadHiddenActivityIds(`profile-${me.id}`))
    setActivities(catalog.items)
    setPlans(myPlans.items.map((item) => item.activity))
    setServices(servicePage.items)
    setMentors(mentorPage.items)
    setPassport(passportData)
    setRegistrations(registrationPage.items)
    setRegistrationAnswers(Object.fromEntries(registrationPage.items.map((item) => [item.activity_id, item.answers])))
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
        if (active) {
          setRecommendation(response.items.find((item) => !hiddenActivityIds.includes(item.activity.id)) ?? null)
        }
      })
      .catch((error: unknown) => {
        if (active) showToast(getErrorMessage(error))
      })
    return () => {
      active = false
    }
  }, [accessToken, connection, hiddenActivityIds, intent, showToast])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken || directoryTab !== 'people') return
    getMembers(accessToken, {
      q: memberSearch.trim(),
      interest: memberInterest.trim(),
      university: memberUniversity.trim(),
      faculty: memberFaculty.trim(),
    })
      .then((response) => setMembers(response.items))
      .catch((error: unknown) => showToast(getErrorMessage(error)))
  }, [accessToken, connection, directoryTab, memberFaculty, memberInterest, memberSearch, memberUniversity, showToast])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken || page !== 'services' || directoryTab !== 'requests') return
    getMentorRequests(accessToken)
      .then((response) => setMentorRequests(response.items))
      .catch((error: unknown) => showToast(getErrorMessage(error)))
  }, [accessToken, connection, directoryTab, page, showToast])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken || page !== 'profile') return
    let active = true
    const now = new Date()
    const from = new Date(now.getFullYear(), now.getMonth() - 3, 1).toISOString()
    const to = new Date(now.getFullYear(), now.getMonth() + 6, 1).toISOString()
    Promise.all([
      getRegistrations(accessToken),
      getSchedule(accessToken, from, to),
      getAttendance(accessToken),
      getMentorRequests(accessToken),
    ])
      .then(([registrationPage, schedulePage, attendancePage, mentorRequestPage]) => {
        if (!active) return
        setRegistrations(registrationPage.items)
        setRegistrationAnswers(Object.fromEntries(registrationPage.items.map((item) => [item.activity_id, item.answers])))
        setSchedule(schedulePage.items)
        setAttendance(attendancePage.items)
        setMentorRequests(mentorRequestPage.items)
      })
      .catch((error: unknown) => {
        if (active) showToast(getErrorMessage(error))
      })
      .finally(() => {
        if (active) setMyActivityLoaded(true)
      })
    return () => { active = false }
  }, [accessToken, connection, page, showToast])

  useEffect(() => {
    if (connection !== 'telegram' || !accessToken || page !== 'organizer') return
    let active = true
    Promise.all([getOrganizerMentorRequests(accessToken), getActivities(accessToken, { limit: 100 })])
      .then(([requestPage, activityPage]) => {
        if (!active) return
        setIsOrganizer(true)
        setOrganizerRequests(requestPage.items)
        setOrganizerActivityList(activityPage.items)
      })
      .catch((error: unknown) => {
        if (!active) return
        if (error instanceof ApiError && error.status === 403) {
          setIsOrganizer(false)
          return
        }
        showToast(getErrorMessage(error))
      })
    return () => { active = false }
  }, [accessToken, connection, page, refreshVersion, showToast])

  useEffect(() => {
    const unauthorized = () => {
      setAccessToken(null)
      setConnectionError('Сессия истекла. Закройте и заново откройте Mini App в Telegram.')
      setCanRetryLogin(false)
      setConnection('error')
    }
    window.addEventListener('itam:unauthorized', unauthorized)
    return () => window.removeEventListener('itam:unauthorized', unauthorized)
  }, [])

  useEffect(() => {
    const timeout = window.setTimeout(() => setSearch(searchInput.trim()), 250)
    return () => window.clearTimeout(timeout)
  }, [searchInput])

  const filteredActivities = useMemo(() => {
    const needle = search.toLocaleLowerCase('ru')
    return filterActivitiesByVisibility(allActivities, hiddenActivityIds, showHiddenActivities).filter((activity) => {
      if (kindFilter !== 'all' && activity.kind !== kindFilter) return false
      if (participationFilter !== 'all' && activity.participation !== participationFilter)
        return false
      if (universityFilter && activity.university !== universityFilter) return false
      if (facultyFilter && activity.faculty !== facultyFilter) return false
      if (plannedOnly && !planIds.has(activity.id)) return false
      if (!needle) return true
      return [activity.title, activity.summary, activity.description, ...activity.tags]
        .join(' ')
        .toLocaleLowerCase('ru')
        .includes(needle)
    })
  }, [allActivities, facultyFilter, hiddenActivityIds, kindFilter, participationFilter, plannedOnly, planIds, search, showHiddenActivities, universityFilter])

  const filteredMembers = useMemo(() => {
    const source = connection === 'preview' ? demoMembers : members
    const query = memberSearch.trim().toLocaleLowerCase('ru')
    return source.filter((member) => {
      if (memberUniversity.trim() && member.university !== memberUniversity.trim()) return false
      if (memberFaculty.trim() && member.faculty !== memberFaculty.trim()) return false
      return !query || `${member.first_name} ${member.bio}`.toLocaleLowerCase('ru').includes(query)
    })
  }, [connection, memberFaculty, memberSearch, memberUniversity, members])

  const upcoming = useMemo(
    () => filterActivitiesByVisibility(allActivities, hiddenActivityIds, false)
      .filter((activity) => nextSession(activity))
      .sort((left, right) =>
        new Date(nextSession(left)?.starts_at ?? 0).getTime() -
        new Date(nextSession(right)?.starts_at ?? 0).getTime(),
      ),
    [allActivities, hiddenActivityIds],
  )

  useEffect(() => {
    function handleShortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setPage('catalog')
        window.setTimeout(() => document.querySelector<HTMLInputElement>('.search-box input')?.focus(), 0)
      }
      if (event.key === 'Escape') {
        if (selectedActivity) setSelectedActivity(null)
        else if (selectedMember) setSelectedMember(null)
        else if (checkinOpen) setCheckinOpen(false)
        else if (mentorTarget !== undefined) setMentorTarget(undefined)
        else if (mobileMenuOpen) setMobileMenuOpen(false)
      }
    }
    window.addEventListener('keydown', handleShortcut)
    return () => window.removeEventListener('keydown', handleShortcut)
  }, [checkinOpen, mentorTarget, mobileMenuOpen, selectedActivity, selectedMember])

  useEffect(() => {
    const hasModal = Boolean(selectedActivity || selectedMember || checkinOpen || mentorTarget !== undefined)
    if (!hasModal) return
    const root = document.documentElement
    const body = document.body
    const previousRootOverflow = root.style.overflow
    const previousBodyOverflow = body.style.overflow
    const previousBodyPaddingRight = body.style.paddingRight
    const scrollbarWidth = window.innerWidth - root.clientWidth
    root.style.overflow = 'hidden'
    body.style.overflow = 'hidden'
    if (scrollbarWidth > 0) body.style.paddingRight = `${scrollbarWidth}px`
    const dialog = document.querySelector<HTMLElement>('[role="dialog"]')
    if (!dialog) {
      root.style.overflow = previousRootOverflow
      body.style.overflow = previousBodyOverflow
      body.style.paddingRight = previousBodyPaddingRight
      return
    }
    const activeDialog = dialog
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const focusable = () => [...activeDialog.querySelectorAll<HTMLElement>(
      'button:not([disabled]), a[href], input:not([disabled]), textarea:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
    )]
    focusable()[0]?.focus()
    function trapFocus(event: KeyboardEvent) {
      if (event.key !== 'Tab') return
      const items = focusable()
      if (items.length === 0) {
        event.preventDefault()
        activeDialog.focus()
        return
      }
      if (event.shiftKey && document.activeElement === items[0]) {
        event.preventDefault()
        items[items.length - 1].focus()
      } else if (!event.shiftKey && document.activeElement === items[items.length - 1]) {
        event.preventDefault()
        items[0].focus()
      }
    }
    document.addEventListener('keydown', trapFocus)
    return () => {
      document.removeEventListener('keydown', trapFocus)
      root.style.overflow = previousRootOverflow
      body.style.overflow = previousBodyOverflow
      body.style.paddingRight = previousBodyPaddingRight
      previousFocus?.focus()
    }
  }, [checkinOpen, mentorTarget, selectedActivity, selectedMember])

  useEffect(() => {
    const telegram = window.Telegram?.WebApp
    const backButton = telegram?.isVersionAtLeast?.('6.1') ? telegram.BackButton : undefined
    if (!backButton) return
    const hasModal = selectedActivity || selectedMember || checkinOpen || mentorTarget !== undefined
    const canGoBack = hasModal || page !== 'home' || mobileMenuOpen
    const onBack = () => {
      if (selectedActivity) setSelectedActivity(null)
      else if (selectedMember) setSelectedMember(null)
      else if (checkinOpen) setCheckinOpen(false)
      else if (mentorTarget !== undefined) setMentorTarget(undefined)
      else if (mobileMenuOpen) setMobileMenuOpen(false)
      else setPage('home')
    }
    if (canGoBack) {
      backButton.show()
      backButton.onClick(onBack)
    } else {
      backButton.hide()
    }
    return () => backButton.offClick(onBack)
  }, [checkinOpen, mentorTarget, mobileMenuOpen, page, selectedActivity, selectedMember])

  useEffect(() => {
    const telegram = window.Telegram?.WebApp
    const updateViewport = () => {
      const height = telegram?.viewportStableHeight
      if (height) document.documentElement.style.setProperty('--tg-viewport-height', `${height}px`)
    }
    const updateTheme = () => {
      const params = telegram?.themeParams
      if (!params) return
      const root = document.documentElement
      if (params.bg_color) {
        root.style.setProperty('--tg-bg-color', params.bg_color)
        root.style.setProperty('--paper', params.bg_color)
        root.style.setProperty('--pulse-bg', params.bg_color)
        const hex = /^#?([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(params.bg_color)
        if (hex) {
          const channels = hex.slice(1).map((channel) => Number.parseInt(channel, 16) / 255)
          const luminance = channels
            .map((channel) => channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4)
            .reduce((total, channel, index) => total + channel * [0.2126, 0.7152, 0.0722][index], 0)
          root.style.setProperty('--pulse-color-scheme', luminance > 0.45 ? 'light' : 'dark')
        }
      }
      if (params.text_color) {
        root.style.setProperty('--tg-text-color', params.text_color)
        root.style.setProperty('--ink', params.text_color)
        root.style.setProperty('--pulse-text', params.text_color)
      }
      if (params.hint_color) {
        root.style.setProperty('--tg-hint-color', params.hint_color)
        root.style.setProperty('--muted', params.hint_color)
        root.style.setProperty('--pulse-muted', params.hint_color)
      }
      if (params.button_color) {
        root.style.setProperty('--tg-button-color', params.button_color)
        root.style.setProperty('--lime', params.button_color)
        root.style.setProperty('--purple', params.button_color)
        root.style.setProperty('--pulse-lavender', params.button_color)
      }
      if (params.button_text_color) root.style.setProperty('--pulse-button-text', params.button_text_color)
      if (params.link_color) root.style.setProperty('--pulse-warm', params.link_color)
      if (params.button_text_color) root.style.setProperty('--tg-button-text-color', params.button_text_color)
      if (params.secondary_bg_color) {
        root.style.setProperty('--tg-secondary-bg-color', params.secondary_bg_color)
        root.style.setProperty('--panel', params.secondary_bg_color)
        root.style.setProperty('--pulse-surface', params.secondary_bg_color)
        root.style.setProperty('--pulse-surface-raised', params.secondary_bg_color)
      }
      if (params.bg_color) {
        const hex = params.bg_color.replace('#', '')
        if (/^[0-9a-f]{6}$/i.test(hex)) {
          const brightness = (parseInt(hex.slice(0, 2), 16) * 299 + parseInt(hex.slice(2, 4), 16) * 587 + parseInt(hex.slice(4, 6), 16) * 114) / 1000
          root.style.colorScheme = brightness < 128 ? 'dark' : 'light'
        }
      }
    }
    updateTheme()
    updateViewport()
    telegram?.onEvent?.('viewportChanged', updateViewport)
    telegram?.onEvent?.('themeChanged', updateTheme)
    return () => {
      telegram?.offEvent?.('viewportChanged', updateViewport)
      telegram?.offEvent?.('themeChanged', updateTheme)
    }
  }, [])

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
      setRegistrationAnswers((state) => ({ ...state, [activity.id]: answers }))
      setActivityError(error instanceof ApiError && error.code === 'activity_full'
        ? 'Мест больше нет. Ответы сохранены — можно посмотреть другие активности.'
        : getErrorMessage(error))
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  async function removeRegistration(activity: Activity) {
    if (connection === 'preview') {
      setPreviewRegistrations((state) => ({ ...state, [activity.id]: 'cancelled' }))
      showToast('Заявка отменена · предпросмотр')
      setSelectedActivity(null)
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
    const visibleActivities = allActivities.filter((activity) => !hiddenActivityIds.includes(activity.id))
    if (connection === 'preview') {
      if (!visibleActivities.length) {
        showToast('В ленте пока нет доступных активностей.')
        return
      }
      setHeroIndex((value) => (value % 3) + 1)
      openActivity(visibleActivities[Math.floor(Math.random() * visibleActivities.length)])
      return
    }
    if (!accessToken) return
    try {
      const result = await getRecommendations(accessToken, intent, true)
      const visibleRecommendation = result && !hiddenActivityIds.includes(result.activity.id)
        ? result
        : null
      const fallbackActivity = visibleRecommendation?.activity
        ?? visibleActivities[Math.floor(Math.random() * visibleActivities.length)]
      if (fallbackActivity) {
        setRecommendation(visibleRecommendation ?? {
          activity: fallbackActivity,
          score: 0,
          reasons: [],
          cold_start: true,
        })
        setHeroIndex((value) => (value % 3) + 1)
        openActivity(fallbackActivity)
      } else {
        showToast('Пока нет подходящих активностей')
      }
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function saveProfile(changes: ProfileChanges) {
    if (!accessToken) return
    setProfileSaving(true)
    try {
      const updatedProfile = await updateProfile(accessToken, changes)
      setProfile(updatedProfile)
      setProfileEdit(false)
      showToast('Профиль обновлён')
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setProfileSaving(false)
    }
  }

  async function loadMember(memberId: number) {
    if (connection === 'preview') {
      setSelectedMember(demoMembers.find((item) => item.id === memberId) ?? null)
      return
    }
    if (!accessToken) return
    try {
      setSelectedMember(await getMember(accessToken, memberId))
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function saveRegistrationAnswers(activity: Activity, answers: Record<string, string>) {
    if (!accessToken) return
    setBusyAction(true)
    try {
      const result = await updateRegistrationAnswers(accessToken, activity.id, answers)
      setRegistrationAnswers((state) => ({ ...state, [activity.id]: result.answers }))
      showToast('Ответы обновлены')
      setSelectedActivity(null)
    } catch (error) {
      showToast(getErrorMessage(error))
    } finally {
      setBusyAction(false)
    }
  }

  function toggleActivityHidden(activity: Activity) {
    if (!hiddenStorageOwner) {
      showToast('Список скрытых активностей пока недоступен.')
      return
    }
    const hiding = !hiddenActivityIds.includes(activity.id)
    const nextIds = hiding
      ? [...hiddenActivityIds, activity.id]
      : hiddenActivityIds.filter((id) => id !== activity.id)
    try {
      window.localStorage.setItem(
        `itam:hidden-activity-ids:v1:${hiddenStorageOwner}`,
        JSON.stringify(nextIds),
      )
    } catch (error) {
      console.error('Unable to save hidden activities', error)
      showToast('Не удалось сохранить список скрытых активностей.')
      return
    }
    setHiddenActivityIds(nextIds)
    if (hiding && recommendation?.activity.id === activity.id) {
      setRecommendation(null)
      setRecommendationReaction(null)
    }
    showToast(hiding ? 'Активность скрыта из лент' : 'Активность возвращена в ленты')
  }

  async function handleReaction(activity: Activity, value: 'like') {
    const isCurrentRecommendation = recommendation?.activity.id === activity.id
    const currentReaction = isCurrentRecommendation ? recommendationReaction : null
    if (connection === 'preview') {
      if (isCurrentRecommendation) setRecommendationReaction(value)
      showToast('Оценка сохранена · предпросмотр')
      return
    }
    if (!accessToken) return
    try {
      if (currentReaction === value) {
        await removeReaction(accessToken, activity.id)
        if (isCurrentRecommendation) setRecommendationReaction(null)
      } else {
        await reactToActivity(accessToken, activity.id, value)
        if (isCurrentRecommendation) setRecommendationReaction(value)
      }
      if (window.Telegram?.WebApp?.isVersionAtLeast?.('6.1')) {
        window.Telegram.WebApp.HapticFeedback?.selectionChanged()
      }
      showToast('Спасибо за оценку')
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function cancelMyMentorRequest(requestId: number) {
    if (!accessToken) return
    try {
      await cancelMentorRequest(accessToken, requestId)
      setMentorRequests((items) => items.map((item) => item.id === requestId ? { ...item, status: 'cancelled' } : item))
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function decideOrganizerRequest(requestId: number, status: 'accepted' | 'rejected') {
    if (!accessToken) return
    try {
      const updated = await decideMentorRequest(accessToken, requestId, status)
      setOrganizerRequests((items) => items.filter((item) => item.id !== updated.id))
      showToast(status === 'accepted' ? 'Запрос принят' : 'Запрос отклонён')
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function manageOrganizerRegistrations(activityId: number) {
    if (!accessToken) return
    try {
      const page = await getOrganizerRegistrations(accessToken, activityId)
      setActivityEditId(activityId)
      setOrganizerRegistrations(page.items)
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function decideOrganizerRegistration(registrationId: number, status: 'confirmed' | 'rejected') {
    if (!accessToken) return
    try {
      await decideRegistration(accessToken, registrationId, status)
      setOrganizerRegistrations((items) => items.map((item) => item.id === registrationId ? { ...item, status } : item))
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function generateCheckinToken(sessionId: number) {
    if (!accessToken) return
    try {
      const result = await issueCheckinToken(accessToken, sessionId)
      setOrganizerToken(result.token)
      try {
        await navigator.clipboard.writeText(result.token)
        showToast('Токен чекина скопирован')
      } catch {
        showToast('Токен создан; скопируй его вручную')
      }
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function createOrganizerSession(activityId: number, session: OrganizerActivityInput['sessions'][number]) {
    if (!accessToken) return
    try {
      await addActivitySession(accessToken, activityId, session)
      const refreshed = await getActivities(accessToken, { limit: 100 })
      setOrganizerActivityList(refreshed.items)
      showToast('Занятие добавлено')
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

  const submitCheckin = useCallback(async (value = checkinToken) => {
    if (!value.trim()) return
    setCheckinError('')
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
      setMascotMessage(`Ура, ты был там! +${result.xp_awarded} XP в паспорт.`)
      if (window.Telegram?.WebApp?.isVersionAtLeast?.('6.1')) {
        window.Telegram.WebApp.HapticFeedback?.notificationOccurred('success')
      }
      showToast(`Ура! Чекин засчитан · +${result.xp_awarded} XP`, true)
      const updatedPassport = await getPassport(accessToken)
      setPassport(updatedPassport)
    } catch (error) {
      setCheckinError(error instanceof ApiError && error.status === 410
        ? 'QR-код уже истёк. Попроси организатора показать новый код или введи актуальный токен вручную.'
        : getErrorMessage(error))
      showToast(getErrorMessage(error))
    } finally {
      setCheckinBusy(false)
    }
  }, [accessToken, checkinToken, connection, showToast])

  useEffect(() => {
    const mainButton = window.Telegram?.WebApp?.MainButton
    if (!mainButton) return
    if (!checkinOpen) {
      mainButton.hide()
      return
    }
    const submit = () => submitCheckin()
    mainButton.setText(checkinBusy ? 'Проверяем…' : 'Подтвердить посещение')
    if (checkinToken.trim() && !checkinBusy) mainButton.enable()
    else mainButton.disable()
    mainButton.show()
    mainButton.onClick(submit)
    return () => {
      mainButton.offClick(submit)
      mainButton.hide()
    }
  }, [checkinBusy, checkinOpen, checkinToken, submitCheckin])

  function openActivity(activity: Activity) {
    setActivityError('')
    setSelectedActivity(activity)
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
  async function createOrganizerActivity(payload: OrganizerActivityInput) {
    if (!accessToken) return
    try {
      const created = await createActivity(accessToken, payload)
      setOrganizerActivityList((items) => [...items, created])
      setIsOrganizer(true)
      showToast('Активность создана')
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  async function updateOrganizerActivity(activityId: number, changes: { status?: 'draft' | 'published' | 'cancelled'; capacity?: number | null }) {
    if (!accessToken) return
    try {
      const updated = await updateActivity(accessToken, activityId, changes)
      setOrganizerActivityList((items) => items.map((item) => item.id === updated.id ? updated : item))
      showToast('Изменения сохранены')
    } catch (error) {
      showToast(getErrorMessage(error))
    }
  }

  function openActivityById(activityId: number) {
    const activity = allActivities.find((item) => item.id === activityId)
    if (activity) openActivity(activity)
    else showToast('Активность больше не доступна')
  }

  function retryLogin() {
    setConnection('loading')
    setRefreshVersion((value) => value + 1)
  }
  const visibleRecommendation = recommendation && !hiddenActivityIds.includes(recommendation.activity.id)
    ? recommendation
    : null
  return {
    connection, setConnection, connectionError, canRetryLogin, retryLogin,
    page, setPage, intent, activities, plans, services, mentors, members, profile, passport,
    recommendation: visibleRecommendation,
    previewRegistrations, directoryTab, setDirectoryTab, selectedActivity, setSelectedActivity,
    kindFilter, setKindFilter, participationFilter, setParticipationFilter,
    plannedOnly, setPlannedOnly, universityFilter, setUniversityFilter, facultyFilter, setFacultyFilter,
    activityError, checkinError, setCheckinError, mascotMessage, searchInput, setSearchInput, toast, toastMascot,
    mentorMessage, setMentorMessage, mentorTarget, setMentorTarget, checkinOpen, setCheckinOpen, checkinToken,
    setCheckinToken, checkinBusy, busyAction, mobileMenuOpen, setMobileMenuOpen,
    memberSearch, setMemberSearch, memberInterest, setMemberInterest, memberUniversity, setMemberUniversity,
    memberFaculty, setMemberFaculty, selectedMember, setSelectedMember, profileEdit, setProfileEdit,
    profileSaving, registrations, schedule, attendance, mentorRequests, myActivityLoaded, registrationAnswers,
    recommendationReaction, heroIndex, activityEditId, isOrganizer, setIsOrganizer, organizerRequests, organizerActivityList,
    organizerRegistrations, organizerToken, allActivities, planIds, filteredActivities, filteredMembers, upcoming,
    hiddenActivityIds: new Set(hiddenActivityIds), hiddenActivityCount: hiddenActivityIds.length,
    showHiddenActivities, setShowHiddenActivities,
    chooseIntent, togglePlan, submitRegistration, removeRegistration, openRandomActivity, saveProfile, loadMember,
    saveRegistrationAnswers, handleReaction, toggleActivityHidden, cancelMyMentorRequest, decideOrganizerRequest,
    manageOrganizerRegistrations, decideOrganizerRegistration, generateCheckinToken, createOrganizerSession,
    submitMentorRequest, submitCheckin, openActivity, openActivityById, handleLogout,
    createOrganizerActivity, updateOrganizerActivity,
  }
}
