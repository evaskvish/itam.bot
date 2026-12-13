/** Подготовленные данные с реальными названиями/ссылками ITAM для preview без Telegram-сессии. */
import type { Activity, Member, Mentor, ServiceCard } from './types'

function futureDate(days: number, hour: number) {
  const date = new Date()
  date.setDate(date.getDate() + days)
  date.setHours(hour, 0, 0, 0)
  return date
}

function session(activityId: number, days: number, hour: number) {
  const starts = futureDate(days, hour)
  const ends = new Date(starts.getTime() + 2 * 60 * 60 * 1000)
  const opens = new Date(starts.getTime() - 15 * 60 * 1000)
  return {
    id: activityId * 10,
    activity_id: activityId,
    starts_at: starts.toISOString(),
    ends_at: ends.toISOString(),
    checkin_opens_at: opens.toISOString(),
    checkin_closes_at: ends.toISOString(),
  }
}

function activity(
  id: number,
  title: string,
  summary: string,
  kind: Activity['kind'],
  participation: Activity['participation'],
  tags: string[],
  days: number,
  hour: number,
  location: string,
  spots: number | null,
): Activity {
  const faculties = ['ИКН', 'ИКН', 'ИИТ', 'Цифровые кафедры', 'ИИТ', 'ИКН', 'ИКН']
  return {
    id,
    title,
    summary,
    description: `${summary} Познакомься с участниками сообщества, попробуй новое направление и забери с собой идею для следующего шага.`,
    kind,
    participation,
    status: 'published',
    capacity: spots,
    cover_url: null,
    location,
    online: location === 'Онлайн',
    university: 'НИТУ МИСИС',
    faculty: faculties[(id - 1) % faculties.length],
    created_at: new Date().toISOString(),
    tags,
    sessions: [session(id, days, hour)],
    questions:
      participation === 'application'
        ? [{ id: id * 100, key: 'motivation', label: 'Почему тебе интересно участвовать?', required: true, max_length: 1000 }]
        : [],
    planned: false,
    registration_status: null,
    spots_remaining: spots,
  }
}

export const demoActivities: Activity[] = [
  activity(1, 'Клубные дни ITAM (Открытая встреча)', 'Знакомимся с клубами IT at MISIS, делимся идеями и находим команду по интересам.', 'event', 'open', ['community', 'beginner'], 1, 18, 'Коворкинг ITAM', null),
  activity(2, 'Встреча Хакатон-клуба', 'Разбор кейсов от IT-компаний, подготовка к хакатонам и сбор команд.', 'event', 'one_click', ['python', 'beginner'], 2, 19, 'Аудитория Б-420', 8),
  activity(3, 'Вайбатон ITAM', 'Внутренний хакатон сообщества: собери команду и преврати идею в рабочий прототип.', 'event', 'application', ['team', 'design'], 4, 17, 'Коворкинг ITAM', 12),
  activity(4, 'Курс AI Knowledge Club: ML & DL', 'Практический курс от студентов для студентов по машинному и глубокому обучению.', 'course', 'application', ['data', 'analytics'], 6, 18, 'Онлайн', 16),
  activity(5, 'GameDev клуб ITAM', 'Встреча разработчиков игр и участников геймджемов: питчи, движки и арт.', 'club', 'one_click', ['social', 'community'], 3, 19, 'Коворкинг ITAM', 5),
  activity(6, 'Курс по продуктовому дизайну', 'Разбираем реальные продуктовые кейсы, UX-исследования и интерфейсы с Дизайн-клубом.', 'course', 'one_click', ['design', 'product'], 8, 18, 'Аудитория Б-318', 20),
  activity(7, 'ACM клуб: алгоритмы и задачи', 'Спортивное программирование, разбор алгоритмов и подготовка к техсобеседованиям.', 'club', 'open', ['frontend', 'beginner'], 5, 17, 'Онлайн', null),
]

export const demoServices: ServiceCard[] = [
  { id: 1, title: 'Клубы и направления ITAM', description: 'Хакатон-клуб, Дизайн-клуб, AI Knowledge Club, GameDev, ACM, CTF и РобоЛаба на itatmisis.ru.', url: 'https://itatmisis.ru', kind: 'clubs', synthetic: false },
  { id: 2, title: 'Telegram-канал ITAM MISIS', description: 'Анонсы мероприятий, запуски курсов и новости сообщества (@itatmisis).', url: 'https://t.me/itatmisis', kind: 'coworking', synthetic: false },
  { id: 3, title: 'Портал и база знаний ITAM', description: 'Полезные материалы, гайды и программа менторства ITAM.Alumni (info.itatmisis.ru).', url: 'https://info.itatmisis.ru', kind: 'knowledge', synthetic: false },
]

export const demoMentors: Mentor[] = [
  { id: 1, display_name: 'Наставник ITAM.Alumni (Python)', bio: 'Выпускник МИСИС: помогу с backend-разработкой, пет-проектами и подготовкой к собеседованию.', specialization: 'python', available: true, synthetic: true },
  { id: 2, display_name: 'Наставник ITAM.Alumni (Дизайн)', bio: 'Обсудим продуктовый дизайн, портфолио и развитие в UX/UI.', specialization: 'design', available: true, synthetic: true },
  { id: 3, display_name: 'Наставник ITAM.Alumni (ML / Data)', bio: 'Подскажу по карьерному треку в ML, mock-interview и выбору курсов AI Knowledge Club.', specialization: 'data', available: false, synthetic: true },
]

export const demoMembers: Member[] = [
  { id: 1, photo_url: null, first_name: 'Аня', university: 'НИТУ МИСИС', faculty: 'ИКН', bio: 'Ищу команду на Вайбатон в Хакатон-клубе. Интересуюсь frontend и продуктом.' },
  { id: 2, photo_url: null, first_name: 'Марк', university: 'НИТУ МИСИС', faculty: 'ИКН', bio: 'Участвую в ACM и AI Knowledge Club, пишу на Python и люблю делиться опытом.' },
  { id: 3, photo_url: null, first_name: 'Даша', university: 'НИТУ МИСИС', faculty: 'Цифровые кафедры', bio: 'Занимаюсь в Дизайн-клубе ITAM, ищу единомышленников для пет-проектов.' },
]
