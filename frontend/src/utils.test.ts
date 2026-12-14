import { describe, expect, it } from 'vitest'
import type { ActivitySession } from './types'
import { activityAudienceLabel, filterActivitiesByVisibility, mentorRequestLabel, nextSession, parseHiddenActivityIds, registrationLabel, russianPlural } from './utils'

function session(id: number, startsAt: string, endsAt: string): ActivitySession {
  return {
    id,
    activity_id: 1,
    starts_at: startsAt,
    ends_at: endsAt,
    checkin_opens_at: startsAt,
    checkin_closes_at: endsAt,
  }
}

describe('nextSession', () => {
  it('selects the nearest upcoming session when the first session has passed', () => {
    const now = Date.parse('2026-12-13T12:00:00Z')
    const activity = {
      sessions: [
        session(1, '2026-12-10T12:00:00Z', '2026-12-10T14:00:00Z'),
        session(3, '2026-12-20T12:00:00Z', '2026-12-20T14:00:00Z'),
        session(2, '2026-12-15T12:00:00Z', '2026-12-15T14:00:00Z'),
      ],
    }

    expect(nextSession(activity, now)?.id).toBe(2)
  })

  describe('hidden activities', () => {
    const activities = [{ id: 1, title: 'Activity 1' }, { id: 2, title: 'Activity 2' }]

    it('shows only hidden or visible activities based on the selected view', () => {
      expect(filterActivitiesByVisibility(activities, [2], false).map(({ id }) => id)).toEqual([1])
      expect(filterActivitiesByVisibility(activities, [2], true).map(({ id }) => id)).toEqual([2])
    })

    it('validates and deduplicates persisted IDs', () => {
      expect(parseHiddenActivityIds('[2,2,4]')).toEqual([2, 4])
      expect(parseHiddenActivityIds(null)).toEqual([])
      expect(() => parseHiddenActivityIds('{"id":2}')).toThrow('Invalid hidden activity list')
    })
  })

  it('keeps a session that is currently in progress and returns undefined when all ended', () => {
    const now = Date.parse('2026-12-13T12:00:00Z')
    expect(nextSession({
      sessions: [session(1, '2026-12-13T11:00:00Z', '2026-12-13T13:00:00Z')],
    }, now)?.id).toBe(1)
    expect(nextSession({
      sessions: [session(1, '2026-12-10T11:00:00Z', '2026-12-10T13:00:00Z')],
    }, now)).toBeUndefined()
  })
})

describe('Russian labels', () => {
  it.each([
    [1, '1 посещение'],
    [2, '2 посещения'],
    [5, '5 посещений'],
    [11, '11 посещений'],
    [21, '21 посещение'],
  ])('pluralizes %i correctly', (count, expected) => {
    expect(russianPlural(count, ['посещение', 'посещения', 'посещений'])).toBe(expected)
  })

  it('shows rejected and cancelled registration states explicitly', () => {
    expect(registrationLabel('rejected')).toBe('Заявка отклонена')
    expect(registrationLabel('cancelled')).toBe('Запись отменена')
  })

  it('describes unrestricted and institution-limited activity access', () => {
    expect(activityAudienceLabel({ faculty: null, university: null })).toBe('Открыто для всех')
    expect(activityAudienceLabel({ faculty: 'ИКН', university: 'НИТУ МИСИС' })).toBe('Только ИКН · НИТУ МИСИС')
  })

  it.each([
    ['submitted', 'На рассмотрении'],
    ['accepted', 'Принят'],
    ['rejected', 'Отклонён'],
    ['cancelled', 'Отменён'],
  ] as const)('translates mentor request status %s', (status, expected) => {
    expect(mentorRequestLabel(status)).toBe(expected)
  })
})
