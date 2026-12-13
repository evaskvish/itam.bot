/** HTTP-клиент для авторизации и работы с API ITAM.BOT. */
import type {
  Activity,
  ActivityFilters,
  Attendance,
  AttendancePassport,
  CheckinResult,
  MentorRequest,
  Member,
  Mentor,
  Page,
  PlanItem,
  Profile,
  Registration,
  Recommendation,
  ScheduleItem,
  ServiceCard,
} from './types'

const apiBase = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')
type LoginResponse = { access_token: string; token_type: 'bearer'; expires_at: string }
let cachedLogin: { initData: string; promise: Promise<LoginResponse> } | null = null

export class ApiError extends Error {
  readonly status: number
  readonly code?: string
  readonly fields?: { field: string; message: string }[]

  constructor(
    message: string,
    status: number,
    code?: string,
    fields?: { field: string; message: string }[],
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

async function getAllPages<T>(path: string, token: string, limit = 100): Promise<Page<T>> {
  const items: T[] = []
  let offset = 0
  let total = 0
  do {
    const separator = path.includes('?') ? '&' : '?'
    const page = await request<Page<T>>(
      `${path}${separator}limit=${limit}&offset=${offset}`,
      token,
    )
    items.push(...page.items)
    total = page.total
    if (page.items.length === 0) break
    offset += page.items.length
  } while (offset < total)
  return { items, total, limit, offset: 0 }
}

async function request<T>(
  path: string,
  token?: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers)
  if (options.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)

  let response: Response
  try {
    response = await fetch(`${apiBase}${path}`, { ...options, headers, cache: 'no-store' })
  } catch {
    throw new ApiError('Не удалось связаться с сервером. Проверь подключение.', 0, 'network_error')
  }

  if (response.status === 204) return undefined as T

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const envelope = payload as {
      error?: {
        code?: string
        message?: string
        fields?: { field: string; message: string }[]
      }
    } | null
    if (response.status === 401 && token) {
      window.dispatchEvent(new Event('itam:unauthorized'))
    }
    throw new ApiError(
      envelope?.error?.message || `Ошибка запроса (${response.status})`,
      response.status,
      envelope?.error?.code,
      envelope?.error?.fields,
    )
  }
  return payload as T
}

export function login(initData: string) {
  if (cachedLogin?.initData === initData) return cachedLogin.promise

  const promise = request<LoginResponse>('/auth/telegram', undefined, {
    method: 'POST',
    body: JSON.stringify({ init_data: initData }),
  })
  cachedLogin = { initData, promise }
  promise.catch(() => {
    if (cachedLogin?.promise === promise) cachedLogin = null
  })
  return promise
}

export function getMe(token: string) {
  return request<Profile>('/me', token)
}

export function updateProfile(token: string, changes: Partial<Omit<Profile, 'id' | 'photo_url' | 'telegram_id' | 'username'>>) {
  return request<Profile>('/me', token, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function getActivities(token: string, filters: ActivityFilters = {}) {
  const query = new URLSearchParams()
  query.set('sort', filters.sort ?? 'upcoming')
  if (filters.q) query.set('q', filters.q)
  if (filters.kind) query.set('kind', filters.kind)
  if (filters.participation) query.set('participation', filters.participation)
  if (filters.planned_only) query.set('planned_only', 'true')
  return getAllPages<Activity>(`/activities?${query.toString()}`, token, filters.limit ?? 100)
}

export function getPlans(token: string) {
  return getAllPages<PlanItem>('/me/plans', token)
}

export function getServices(token: string) {
  return getAllPages<ServiceCard>('/services', token)
}

export function getMentors(token: string) {
  return getAllPages<Mentor>('/mentors', token)
}

export function getMembers(token: string, filters: { q?: string; interest?: string; university?: string; faculty?: string } = {}) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value) query.set(key, value)
  }
  return getAllPages<Member>(`/members${query.size ? `?${query.toString()}` : ''}`, token)
}

export function getMember(token: string, memberId: number) {
  return request<Member>(`/members/${memberId}`, token)
}

export function getPassport(token: string) {
  return request<AttendancePassport>('/me/passport', token)
}

export function getRecommendations(
  token: string,
  intent: string,
  random: true,
): Promise<Recommendation | null>
export function getRecommendations(
  token: string,
  intent: string,
  random?: false,
): Promise<Page<Recommendation>>
export function getRecommendations(token: string, intent: string, random = false) {
  return random
    ? request<Recommendation | null>(
        `/recommendations/random?intent=${encodeURIComponent(intent)}`,
        token,
      )
    : getAllPages<Recommendation>(
        `/recommendations?intent=${encodeURIComponent(intent)}`,
        token,
      )
}

export function reactToActivity(token: string, activityId: number, value: 'like' | 'dislike') {
  return request<{ activity_id: number; value: 'like' | 'dislike' }>(
    `/activities/${activityId}/reaction`,
    token,
    { method: 'PUT', body: JSON.stringify({ value }) },
  )
}

export function removeReaction(token: string, activityId: number) {
  return request<void>(`/activities/${activityId}/reaction`, token, { method: 'DELETE' })
}

export function createActivity(token: string, activity: OrganizerActivityInput) {
  return request<Activity>('/activities', token, {
    method: 'POST',
    body: JSON.stringify(activity),
  })
}

export function updateActivity(token: string, activityId: number, changes: { status?: 'draft' | 'published' | 'cancelled'; capacity?: number | null }) {
  return request<Activity>(`/activities/${activityId}`, token, {
    method: 'PATCH',
    body: JSON.stringify(changes),
  })
}

export function addActivitySession(token: string, activityId: number, session: OrganizerActivityInput['sessions'][number]) {
  return request<Activity['sessions'][number]>(`/activities/${activityId}/sessions`, token, {
    method: 'POST',
    body: JSON.stringify(session),
  })
}

export function getSchedule(token: string, from: string, to: string) {
  return getAllPages<ScheduleItem>(
    `/me/schedule?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`,
    token,
  )
}

export function getRegistrations(token: string) {
  return getAllPages<Registration>('/me/registrations', token)
}

export function updateRegistrationAnswers(token: string, activityId: number, answers: Record<string, string>) {
  return request<Registration>(`/activities/${activityId}/registration`, token, {
    method: 'PATCH',
    body: JSON.stringify({ answers }),
  })
}

export function getAttendance(token: string) {
  return getAllPages<Attendance>('/me/attendance', token)
}

export function getMentorRequests(token: string) {
  return getAllPages<MentorRequest>('/me/mentor-requests', token)
}

export function cancelMentorRequest(token: string, requestId: number) {
  return request<MentorRequest>(`/me/mentor-requests/${requestId}`, token, {
    method: 'PATCH',
    body: JSON.stringify({ status: 'cancelled' }),
  })
}

export function getOrganizerMentorRequests(token: string) {
  return getAllPages<MentorRequest>('/mentor-requests?status=submitted', token)
}

export function decideMentorRequest(token: string, requestId: number, status: 'accepted' | 'rejected') {
  return request<MentorRequest>(`/mentor-requests/${requestId}`, token, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function getOrganizerRegistrations(token: string, activityId: number) {
  return getAllPages<Registration>(`/activities/${activityId}/registrations`, token)
}

export function decideRegistration(token: string, registrationId: number, status: 'confirmed' | 'rejected') {
  return request<Registration>(`/registrations/${registrationId}`, token, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function issueCheckinToken(token: string, sessionId: number, ttlSeconds = 300) {
  return request<{ token: string; expires_at: string; session_id: number }>(
    `/sessions/${sessionId}/checkin-tokens`,
    token,
    { method: 'POST', body: JSON.stringify({ ttl_seconds: ttlSeconds }) },
  )
}

export function addPlan(token: string, activityId: number) {
  return request<{ ok: boolean }>(`/me/plans/${activityId}`, token, { method: 'PUT' })
}

export function removePlan(token: string, activityId: number) {
  return request<{ ok: boolean }>(`/me/plans/${activityId}`, token, { method: 'DELETE' })
}

export function register(token: string, activityId: number, answers: Record<string, string>) {
  return request(`/activities/${activityId}/registration`, token, {
    method: 'PUT',
    body: JSON.stringify({ answers }),
  })
}

export function cancelRegistration(token: string, activityId: number) {
  return request<{ ok: boolean }>(`/activities/${activityId}/registration`, token, {
    method: 'DELETE',
  })
}

export function createMentorRequest(token: string, mentorId: number | null, message: string) {
  return request('/me/mentor-requests', token, {
    method: 'POST',
    body: JSON.stringify({ mentor_id: mentorId, message }),
  })
}

export function checkin(token: string, value: string) {
  return request<CheckinResult>('/checkins', token, {
    method: 'POST',
    body: JSON.stringify({ token: value }),
  })
}

export function logout(token: string) {
  return request<void>('/auth/session', token, { method: 'DELETE' })
}

export interface OrganizerActivityInput {
  title: string
  summary: string
  description: string
  kind: Activity['kind']
  participation: Activity['participation']
  status: 'draft' | 'published'
  capacity: number | null
  cover_url: string | null
  location: string
  online: boolean
  university: string | null
  faculty: string | null
  tags: string[]
  questions: { key: string; label: string; required: boolean; max_length: number }[]
  sessions: {
    starts_at: string
    ends_at: string
    checkin_opens_at: string
    checkin_closes_at: string
  }[]
}
