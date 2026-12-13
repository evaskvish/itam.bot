import type { Profile } from './types'

export type Page = 'home' | 'catalog' | 'plans' | 'services' | 'profile' | 'organizer'
export type Intent = 'beginner' | 'team' | 'social' | 'grow' | 'explore'
export type Connection = 'loading' | 'telegram' | 'preview' | 'error'
export type DirectoryTab = 'mentors' | 'services' | 'people' | 'requests'
export type KindFilter = 'all' | 'event' | 'course' | 'club'
export type ParticipationFilter = 'all' | 'open' | 'one_click' | 'application'
export type ProfileChanges = Pick<Profile, 'first_name' | 'university' | 'faculty' | 'study_group' | 'bio' | 'is_public' | 'notifications_enabled' | 'interests'>

