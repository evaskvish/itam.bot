import type { Activity } from './types'
function toLocalDateTime(date: Date) {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}

export const kindLabels: Record<Activity['kind'], string> = {
  event: 'Событие',
  course: 'Курс',
  club: 'Клуб',
}

export const participationLabels: Record<Activity['participation'], string> = {
  open: 'Без записи',
  one_click: 'Запись в один клик',
  application: 'По заявке',
}

export const organizerInitialTimes = (() => {
  const startsAt = new Date(Date.now() + 24 * 60 * 60 * 1000)
  startsAt.setMinutes(0, 0, 0)
  const endsAt = new Date(startsAt.getTime() + 60 * 60 * 1000)
  return {
    startsAt: toLocalDateTime(startsAt),
    endsAt: toLocalDateTime(endsAt),
    checkinOpensAt: toLocalDateTime(new Date(startsAt.getTime() - 15 * 60 * 1000)),
    checkinClosesAt: toLocalDateTime(new Date(endsAt.getTime() + 15 * 60 * 1000)),
  }
})()

export const todayLabel = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'long',
}).format(new Date())

export function formatDate(value?: string) {
  if (!value) return 'Дата уточняется'
  return new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export function shortDate(value?: string) {
  if (!value) return { day: '—', month: '' }
  const date = new Date(value)
  return {
    day: new Intl.DateTimeFormat('ru-RU', { day: '2-digit' }).format(date),
    month: new Intl.DateTimeFormat('ru-RU', { month: 'short' }).format(date).replace('.', ''),
  }
}

