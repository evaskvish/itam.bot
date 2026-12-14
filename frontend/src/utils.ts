import type { Activity, ActivitySession, MentorRequest } from './types'

export function filterActivitiesByVisibility<T extends { id: number }>(
  activities: T[],
  hiddenActivityIds: number[],
  showHidden: boolean,
) {
  const hiddenIds = new Set(hiddenActivityIds)
  return activities.filter((activity) => hiddenIds.has(activity.id) === showHidden)
}

export function parseHiddenActivityIds(value: string | null) {
  if (value === null) return []
  const parsed: unknown = JSON.parse(value)
  if (!Array.isArray(parsed) || !parsed.every((id) => Number.isSafeInteger(id) && id > 0)) {
    throw new Error('Invalid hidden activity list')
  }
  return [...new Set(parsed as number[])]
}

export function nextSession(
  activity: Pick<Activity, 'sessions'>,
  now = Date.now(),
): ActivitySession | undefined {
  return [...activity.sessions]
    .filter((session) => new Date(session.ends_at).getTime() > now)
    .sort((left, right) => new Date(left.starts_at).getTime() - new Date(right.starts_at).getTime())[0]
}

export function russianPlural(count: number, forms: [string, string, string]) {
  const mod100 = count % 100
  const mod10 = count % 10
  const form = mod100 >= 11 && mod100 <= 14
    ? forms[2]
    : mod10 === 1
      ? forms[0]
      : mod10 >= 2 && mod10 <= 4
        ? forms[1]
        : forms[2]
  return `${count} ${form}`
}

export function registrationLabel(status?: string | null) {
  if (status === 'confirmed') return 'Записан'
  if (status === 'pending') return 'На рассмотрении'
  if (status === 'rejected') return 'Заявка отклонена'
  if (status === 'cancelled') return 'Запись отменена'
  return ''
}

export function activityAudienceLabel(activity: Pick<Activity, 'faculty' | 'university'>) {
  if (!activity.faculty && !activity.university) return 'Открыто для всех'
  return `Только ${[activity.faculty, activity.university].filter(Boolean).join(' · ')}`
}

export function mentorRequestLabel(status: MentorRequest['status']) {
  const labels: Record<MentorRequest['status'], string> = {
    submitted: 'На рассмотрении',
    accepted: 'Принят',
    rejected: 'Отклонён',
    cancelled: 'Отменён',
  }
  return labels[status]
}
