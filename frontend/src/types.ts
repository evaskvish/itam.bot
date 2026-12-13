/** Типы сущностей и ответов backend API, используемые экранами фронтенда. */
export interface ActivitySession {
  id: number
  activity_id: number
  starts_at: string
  ends_at: string
  checkin_opens_at: string
  checkin_closes_at: string
}

export interface ActivityQuestion {
  id: number
  key: string
  label: string
  required: boolean
  max_length: number
}

export interface Activity {
  id: number
  title: string
  summary: string
  description: string
  kind: 'event' | 'course' | 'club'
  participation: 'open' | 'one_click' | 'application'
  status: string
  capacity: number | null
  cover_url: string | null
  location: string
  online: boolean
  university: string | null
  faculty: string | null
  created_at: string
  tags: string[]
  sessions: ActivitySession[]
  questions: ActivityQuestion[]
  planned: boolean
  registration_status: string | null
  spots_remaining: number | null
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface PlanItem {
  activity: Activity
  planned: boolean
  registration_status: string | null
}

export interface Profile {
  id: number
  photo_url: string | null
  first_name: string
  university: string
  faculty: string
  bio: string
  telegram_id: number
  username: string | null
  study_group: string
  is_public: boolean
  notifications_enabled: boolean
  interests: string[]
}

export interface Member {
  id: number
  photo_url: string | null
  first_name: string
  university: string
  faculty: string
  bio: string
}

export interface ServiceCard {
  id: number
  title: string
  description: string
  url: string | null
  kind: string
  synthetic: boolean
}

export interface Mentor {
  id: number
  display_name: string
  bio: string
  specialization: string
  available: boolean
  synthetic: boolean
}

export interface Recommendation {
  activity: Activity
  score: number
  reasons: string[]
  cold_start: boolean
}

export interface AttendancePassport {
  xp: number
  attendance_count: number
  rule_version?: string
  meaning?: string
}

export interface CheckinResult {
  id: number
  user_id: number
  session_id: number
  created_at: string
  xp_awarded: number
}

export interface ActivityFilters {
  q?: string
  kind?: Activity['kind']
  participation?: Activity['participation']
  planned_only?: boolean
  limit?: number
  sort?: 'upcoming' | 'newest'
}

export interface Registration {
  id: number
  user_id: number
  activity_id: number
  status: string
  created_at: string
  answers: Record<string, string>
}

export interface MentorRequest {
  id: number
  mentor_id: number | null
  message: string
  status: 'submitted' | 'accepted' | 'rejected' | 'cancelled'
  created_at: string
  user_id?: number
}

export interface ScheduleItem {
  activity: Activity
  planned: boolean
  registration_status: string | null
  session_id: number
  starts_at: string
  ends_at: string
}

export interface Attendance {
  id: number
  user_id: number
  session_id: number
  created_at: string
  xp_awarded: number
}
