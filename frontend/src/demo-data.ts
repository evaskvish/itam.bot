/** Синтетические карточки для визуального preview без Telegram-сессии. */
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
    university: null,
    faculty: null,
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
  activity(1, 'Открытая встреча сообщества', 'Знакомимся, делимся идеями и находим людей по интересам.', 'event', 'open', ['community', 'beginner'], 1, 18, 'Коворкинг ITAM', null),
  activity(2, 'Мастерская Python', 'Собери своего первого Telegram-бота за один вечер.', 'event', 'one_click', ['python', 'beginner'], 2, 19, 'Аудитория 420', 8),
  activity(3, 'Ночь прототипов', 'Собери команду и преврати идею в первый кликабельный прототип.', 'event', 'application', ['team', 'design'], 4, 17, 'Коворкинг ITAM', 12),
  activity(4, 'Практикум по данным', 'Исследуем открытые данные и рассказываем историю через цифры.', 'course', 'application', ['data', 'analytics'], 6, 18, 'Онлайн', 16),
  activity(5, 'Клуб настольных игр', 'Неформальный вечер, новые знакомства и немного здоровой конкуренции.', 'club', 'one_click', ['social', 'community'], 3, 19, 'Коворкинг ITAM', 5),
  activity(6, 'Дизайн интерфейсов', 'Разберём, как из хорошей идеи получается понятный продукт.', 'course', 'one_click', ['design', 'product'], 8, 18, 'Аудитория 318', 20),
  activity(7, 'Frontend без паники', 'Встреча для тех, кто хочет разобраться в современном вебе.', 'club', 'open', ['frontend', 'beginner'], 5, 17, 'Онлайн', null),
]

export const demoServices: ServiceCard[] = [
  { id: 1, title: 'Студенческие клубы', description: 'Комьюнити по интересам, в которых идеи превращаются в проекты и знакомства.', url: null, kind: 'clubs', synthetic: true },
  { id: 2, title: 'Коворкинг', description: 'Пространство, где можно работать над проектом и встретить единомышленников.', url: null, kind: 'coworking', synthetic: true },
  { id: 3, title: 'База знаний', description: 'Подборка полезных материалов и ресурсов от участников ITAM.', url: null, kind: 'knowledge', synthetic: true },
]

export const demoMentors: Mentor[] = [
  { id: 1, display_name: 'Наставник по Python', bio: 'Помогу сделать первые шаги в backend-разработке и собрать портфолио.', specialization: 'python', available: true, synthetic: true },
  { id: 2, display_name: 'Наставник по дизайну', bio: 'Обсудим интерфейсы, продуктовый подход и путь в UX/UI.', specialization: 'design', available: true, synthetic: true },
  { id: 3, display_name: 'Наставник по данным', bio: 'Подскажу, как подступиться к анализу данных и первым проектам.', specialization: 'data', available: false, synthetic: true },
]

export const demoMembers: Member[] = [
  { id: 1, first_name: 'Аня', university: 'НИТУ МИСИС', faculty: 'ИТ', bio: 'Ищу команду для первого хакатона. Интересуюсь frontend и продуктом.' },
  { id: 2, first_name: 'Марк', university: 'НИТУ МИСИС', faculty: 'Информационные технологии', bio: 'Делаю проекты на Python, люблю делиться знаниями и знакомиться.' },
  { id: 3, first_name: 'Даша', university: 'НИТУ МИСИС', faculty: 'Цифровые кафедры', bio: 'Учусь дизайну интерфейсов, ищу вдохновение и единомышленников.' },
]
