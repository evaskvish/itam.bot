import { ArrowLeft, ArrowRight, ArrowUpRight, Compass, ExternalLink, GraduationCap, Users } from 'lucide-react'
import { russianPlural } from '../../utils'
import { formatDate } from '../../ui-formatters'
import type { Mentor, MentorRequest, Member, ServiceCard } from '../../types'
import type { DirectoryTab, Page } from '../../app-types'

export function CommunityPage({
  tab,
  mentors,
  services,
  members,
  onTab,
  onNavigate,
  onRequest,
  memberSearch,
  memberInterest,
  memberUniversity,
  memberFaculty,
  onMemberSearch,
  onMemberInterest,
  onMemberUniversity,
  onMemberFaculty,
  onMemberOpen,
  requests,
  onCancelRequest,
}: {
  tab: DirectoryTab
  mentors: Mentor[]
  services: ServiceCard[]
  members: Member[]
  onTab: (tab: DirectoryTab) => void
  onNavigate: (page: Page) => void
  onRequest: (mentor: Mentor | null) => void
  memberSearch: string
  memberInterest: string
  memberUniversity: string
  memberFaculty: string
  onMemberSearch: (value: string) => void
  onMemberInterest: (value: string) => void
  onMemberUniversity: (value: string) => void
  onMemberFaculty: (value: string) => void
  onMemberOpen: (memberId: number) => void
  requests: MentorRequest[]
  onCancelRequest: (requestId: number) => void
}) {
  const tabs: { id: DirectoryTab; label: string }[] = [
    { id: 'mentors', label: 'Менторы' },
    { id: 'services', label: 'Сервисы' },
    { id: 'people', label: 'Люди' },
    { id: 'requests', label: 'Мои запросы' },
  ]
  return (
    <div className="community-page">
      <div className="page-heading-row">
        <div><div className="eyebrow"><span className="eyebrow-dot" /> СИЛА ВМЕСТЕ</div><h1>Комьюнити<span className="heading-period">.</span></h1><p>Люди, которые могут подсказать, поддержать или собрать команду.</p></div>
        <button className="community-back" onClick={() => onNavigate('home')}><ArrowLeft size={15} /> На главную</button>
      </div>
      <div className="community-tabs" role="tablist">
        {tabs.map(({ id, label }) => <button role="tab" aria-selected={tab === id} key={id} className={tab === id ? 'community-tab-active' : ''} onClick={() => onTab(id)}>{label}{id === 'mentors' && <span>{mentors.length || ''}</span>}</button>)}
      </div>

      {tab === 'mentors' && (
        <div className="directory-content">
          <div className="directory-intro directory-intro-mentor"><div><span className="directory-intro-kicker">MENTORSHIP / 01</span><h2>Не обязательно<br />разбираться <em>в одиночку.</em></h2><p>Можно задать вопрос конкретному ментору или попросить координатора подобрать человека.</p><button className="button button-ink" onClick={() => onRequest(null)}>Подобрать ментора <ArrowRight size={15} /></button></div><div className="mentor-illustration" aria-hidden="true"><div className="mentor-orbit" /><div className="mentor-person">✳</div><span>ASK<br />MORE.</span></div></div>
          <div className="directory-heading"><h2>Менторы направления</h2><span>{russianPlural(mentors.length, ['профиль', 'профиля', 'профилей'])}</span></div>
          <div className="mentor-grid">
            {mentors.map((mentor, index) => (
              <article className="mentor-card" key={mentor.id}>
                <div className={`mentor-avatar mentor-avatar-${index % 3}`}><span>{mentor.display_name.split(' ').map((part) => part[0]).slice(0, 2).join('')}</span><span className={`mentor-presence ${mentor.available ? 'mentor-presence-on' : ''}`} /></div>
                <div className="mentor-card-content"><div className="mentor-card-top"><span>{mentor.specialization}</span>{mentor.synthetic && <span className="synthetic-tag">ДЕМО</span>}</div><h3>{mentor.display_name}</h3><p>{mentor.bio}</p><button className="mentor-request-link" disabled={!mentor.available} onClick={() => onRequest(mentor)}>{mentor.available ? 'Запросить ментора' : 'Сейчас недоступен'} <ArrowUpRight size={15} /></button></div>
              </article>
            ))}
          </div>
        </div>
      )}
      {tab === 'services' && (
        <div className="directory-content">
          <div className="directory-heading"><div><h2>Пространства для роста</h2><p>Сервисы и точки входа в ITAM-сообщество.</p></div><span>{russianPlural(services.length, ['сервис', 'сервиса', 'сервисов'])}</span></div>
          <div className="service-quick-grid">
            <button onClick={() => onNavigate('catalog')}><strong>Курсы и события</strong><span>Открыть каталог ITAM</span><ArrowUpRight size={16} /></button>
            <a href="https://itatmisis.ru" target="_blank" rel="noreferrer"><strong>Клубы и направления</strong><span>Сайт ITAM MISIS</span><ExternalLink size={16} /></a>
            <button onClick={() => onTab('mentors')}><strong>Менторская программа</strong><span>Найти наставника</span><ArrowUpRight size={16} /></button>
            <button onClick={() => onTab('people')}><strong>Люди ITAM</strong><span>Открытые профили участников</span><ArrowUpRight size={16} /></button>
            <a href="https://info.itatmisis.ru" target="_blank" rel="noreferrer"><strong>Коворкинг и база знаний</strong><span>Портал ITAM</span><ExternalLink size={16} /></a>
            <button onClick={() => onNavigate('profile')}><strong>Достижения и участие</strong><span>Паспорт посещений · XP не подтверждает навыки</span><ArrowUpRight size={16} /></button>
            <a href="https://t.me/itatmisis_bot" target="_blank" rel="noreferrer"><strong>Обратная связь</strong><span>Связаться через официальный бот</span><ExternalLink size={16} /></a>
            <div className="service-quick-note"><strong>Перезачёт</strong><span>Автоматический перезачёт не поддерживается. Условия уточняются в университете.</span></div>
          </div>
          <div className="service-grid">
            {services.map((service, index) => (
              <article className={`service-card service-card-${index % 3}`} key={service.id}>
                <div className="service-card-top"><span className="service-number">0{index + 1}</span><ArrowUpRight size={18} /></div>
                <div className="service-card-icon">{index === 0 ? <Users size={21} /> : index === 1 ? <Compass size={21} /> : <GraduationCap size={21} />}</div>
                <h3>{service.title}</h3><p>{service.description}</p>
                <div className="service-card-bottom"><span>{service.synthetic ? 'ИНФОРМАЦИЯ · ДЕМО' : ({ clubs: 'КЛУБЫ', coworking: 'КАНАЛ ITAM', knowledge: 'ПОРТАЛ ITAM' }[service.kind] ?? service.kind.toUpperCase())}</span>{service.url ? <a href={service.url} target="_blank" rel="noreferrer">Перейти <ExternalLink size={14} /></a> : <span className="service-no-link">Ссылка уточняется</span>}</div>
              </article>
            ))}
          </div>
        </div>
      )}
      {tab === 'people' && (
        <div className="directory-content">
          <div className="directory-heading"><div><h2>Открытые профили</h2><p>Участники, которые решили быть видимыми сообществу.</p></div><span>{russianPlural(members.length, ['участник', 'участника', 'участников'])}</span></div>
          <div className="member-filters">
            <input aria-label="Поиск по участникам" placeholder="Имя или описание" value={memberSearch} onChange={(event) => onMemberSearch(event.target.value)} />
            <input aria-label="Фильтр по интересам" placeholder="Интерес" value={memberInterest} onChange={(event) => onMemberInterest(event.target.value)} />
            <input aria-label="Фильтр по вузу" placeholder="Вуз" value={memberUniversity} onChange={(event) => onMemberUniversity(event.target.value)} />
            <input aria-label="Фильтр по факультету" placeholder="Факультет" value={memberFaculty} onChange={(event) => onMemberFaculty(event.target.value)} />
          </div>
          {members.length ? <div className="people-grid">{members.map((member, index) => <article className="person-card" key={member.id}><div className={`person-avatar person-avatar-${index % 4}`}>{member.photo_url ? <img src={member.photo_url} alt="" /> : member.first_name.slice(0, 1)}</div><div><h3>{member.first_name}</h3><span>{[member.faculty, member.university].filter(Boolean).join(' · ') || 'Участник ITAM'}</span><p>{member.bio || 'Открыт к новым знакомствам и идеям.'}</p></div><button className="icon-button" aria-label={`Профиль участника ${member.first_name}`} onClick={() => onMemberOpen(member.id)}><ArrowUpRight size={17} /></button></article>)}</div> : <div className="empty-state"><img className="empty-mascot" src="/mascot.svg" alt="" /><div className="empty-state-icon"><Users size={23} /></div><h3>Пока открытых профилей нет</h3><p>Попробуй изменить фильтры или загляни позже.</p></div>}
          <p className="privacy-note"><span>i</span> Здесь видны только участники, которые включили публичный профиль. Контакты и Telegram username не показываются.</p>
        </div>
      )}
      {tab === 'requests' && (
        <div className="directory-content">
          <div className="directory-heading"><div><h2>Мои запросы менторам</h2><p>Проверяй статус и отменяй ещё не рассмотренные обращения.</p></div></div>
          {requests.length ? requests.map((request) => (
            <article className="plan-row" key={request.id}>
              <div className="plan-row-main"><strong>{request.message}</strong><span>{formatDate(request.created_at)}</span></div>
              <div className="plan-status"><span className="status-dot" />{request.status === 'submitted' ? 'На рассмотрении' : request.status === 'accepted' ? 'Принят' : request.status === 'rejected' ? 'Отклонён' : 'Отменён'}</div>
              {request.status === 'submitted' && <button className="plan-remove" onClick={() => onCancelRequest(request.id)}>Отменить</button>}
            </article>
          )) : <div className="empty-state"><h3>Запросов пока нет</h3><p>Отправленный запрос появится здесь.</p></div>}
        </div>
      )}
    </div>
  )
}
