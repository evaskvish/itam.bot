/** HTTP-клиент для авторизации и работы с API ITAM.BOT. */
import type {
  Activity,
  ActivityFilters,
  AttendancePassport,
  CheckinResult,
  Member,
  Mentor,
  Page,
  PlanItem,
  Profile,
  Recommendation,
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

export function getActivities(token: string, filters: ActivityFilters = {}) {
  const query = new URLSearchParams()
  query.set('limit', String(filters.limit ?? 20))
  query.set('sort', filters.sort ?? 'upcoming')
  if (filters.q) query.set('q', filters.q)
  if (filters.kind) query.set('kind', filters.kind)
  if (filters.participation) query.set('participation', filters.participation)
  if (filters.planned_only) query.set('planned_only', 'true')
  return request<Page<Activity>>(`/activities?${query.toString()}`, token)
}

export function getPlans(token: string) {
  return request<Page<PlanItem>>('/me/plans?limit=100&offset=0', token)
}

export function getServices(token: string) {
  return request<Page<ServiceCard>>('/services?limit=100&offset=0', token)
}

export function getMentors(token: string) {
  return request<Page<Mentor>>('/mentors?limit=100&offset=0', token)
}

export function getMembers(token: string) {
  return request<Page<Member>>('/members?limit=100&offset=0', token)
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
    : request<Page<Recommendation>>(
        `/recommendations?intent=${encodeURIComponent(intent)}&limit=10&offset=0`,
        token,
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
