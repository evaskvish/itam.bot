import type { Activity, ActivitySession } from './types'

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
