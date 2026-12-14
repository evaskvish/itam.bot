import { ArrowRight, ArrowUpRight, CalendarDays, CheckCircle2, ChevronDown, ChevronRight, Compass, GraduationCap, Home, Menu, Send, Sparkles, TicketCheck, X } from 'lucide-react'
import { HomePage, CatalogPage, PlansPage, CommunityPage, ProfilePage, OrganizerPage } from './components/pages'
import { ActivityDialog, CheckinDialog, MemberDialog } from './components/dialogs'
import { Mascot } from './components/Mascot'
import { useAppController } from './hooks/useAppController'
import type { Page } from './app-types'
import './App.css'
import './Pulse.css'
import './styles/mobile-community-dialog-fixes.css'
import './styles/home-discovery.css'

const navigation: { id: Page; label: string; icon: typeof Home }[] = [
  { id: 'home', label: 'Главная', icon: Home },
  { id: 'catalog', label: 'Каталог', icon: Compass },
  { id: 'plans', label: 'Мои планы', icon: CalendarDays },
  { id: 'profile', label: 'Профиль', icon: GraduationCap },
]

function App() {
  const {
    connection, connectionError, canRetryLogin, retryLogin,
    page, setPage, intent, plans, services, mentors, profile, passport, recommendation, previewRegistrations,
    directoryTab, setDirectoryTab, kindFilter, setKindFilter, participationFilter, setParticipationFilter,
    plannedOnly, setPlannedOnly, universityFilter, setUniversityFilter, facultyFilter, setFacultyFilter,
    activityError, checkinError, setCheckinError, mascotMessage, searchInput, setSearchInput, toast, toastMascot,
    mentorMessage, setMentorMessage, mentorTarget, setMentorTarget, checkinOpen, setCheckinOpen,
    checkinToken, setCheckinToken, checkinBusy, busyAction, mobileMenuOpen, setMobileMenuOpen,
    memberSearch, setMemberSearch, memberInterest, setMemberInterest, memberUniversity, setMemberUniversity,
    memberFaculty, setMemberFaculty, selectedMember, setSelectedMember, profileEdit, setProfileEdit,
    profileSaving, registrations, schedule, attendance, mentorRequests, myActivityLoaded,
    selectedActivity, setSelectedActivity, registrationAnswers,
    recommendationReaction, heroIndex, activityEditId, isOrganizer, setIsOrganizer, organizerRequests, organizerActivityList,
    organizerRegistrations, organizerToken, allActivities, planIds, filteredActivities, filteredMembers,
    hiddenActivityIds, hiddenActivityCount, showHiddenActivities, setShowHiddenActivities, toggleActivityHidden,
    upcoming, chooseIntent, togglePlan, submitRegistration, removeRegistration, openRandomActivity,
    saveProfile, loadMember, saveRegistrationAnswers, handleReaction, cancelMyMentorRequest,
    decideOrganizerRequest, manageOrganizerRegistrations, decideOrganizerRegistration, generateCheckinToken,
    createOrganizerSession, submitMentorRequest, submitCheckin, openActivity, openActivityById, handleLogout,
    createOrganizerActivity, updateOrganizerActivity,
  } = useAppController()

  if (connection === 'loading') {
    return (
      <div className="boot-screen">
        <div className="brand-mark">i.</div>
        <div className="boot-spinner" />
        <p>Открываем ITAM</p>
      </div>
    )
  }

  if (connection === 'error') {
    return (
      <div className="boot-screen error-screen">
        <div className="brand-mark">i.</div>
        <div className="error-illustration"><Mascot variant="error" /></div>
        <p className="error-title">Не получилось войти</p>
        <p className="error-copy">{connectionError}</p>
        {canRetryLogin && <button className="button button-dark" onClick={retryLogin}>
          Попробовать снова <ArrowRight size={16} />
        </button>}
      </div>
    )
  }

  const currentPageLabel = navigation.find((item) => item.id === page)?.label ?? (page === 'organizer' ? 'Организатор' : 'Сообщество')
  const universities = [...new Set(allActivities.map((item) => item.university).filter((value): value is string => Boolean(value)))].sort()
  const faculties = [...new Set(allActivities.map((item) => item.faculty).filter((value): value is string => Boolean(value)))].sort()

  return (
    <div className="app-shell theme-pulse">
      <aside className={`sidebar ${mobileMenuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark">i.</div>
          <span>itam<span className="brand-dot">.</span>bot</span>
          <button className="icon-button mobile-close" aria-label="Закрыть меню" onClick={() => setMobileMenuOpen(false)}>
            <X size={19} />
          </button>
        </div>

        <div className="sidebar-label">МЕНЮ</div>
        <nav className="side-nav" aria-label="Основная навигация">
          {navigation.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-item ${page === id ? 'nav-item-active' : ''}`}
              key={id}
              onClick={() => {
                setPage(id)
                setMobileMenuOpen(false)
              }}
            >
              <Icon size={19} strokeWidth={1.8} />
              <span>{label}</span>
              {id === 'plans' && planIds.size > 0 && <span className="nav-count">{planIds.size}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-promo">
          <div className="promo-spark"><Sparkles size={16} /></div>
          <p>Не знаешь, с чего начать?</p>
          <span>Пусть ITAM выберет за тебя</span>
          <button onClick={openRandomActivity}>Мне повезёт <ArrowUpRight size={14} /></button>
          <div className="promo-orbit orbit-one" />
          <div className="promo-orbit orbit-two" />
        </div>
        <button className="sidebar-profile" onClick={() => setPage('profile')}>
          <div className="avatar avatar-small">{profile?.first_name?.slice(0, 1) ?? 'У'}</div>
          <span className="profile-summary">
            <strong>{profile?.first_name || 'Участник'}</strong>
            <small>{connection === 'preview' ? 'Предпросмотр' : profile?.faculty || 'Участник ITAM'}</small>
          </span>
          <ChevronDown size={16} className="sidebar-profile-arrow" />
        </button>
      </aside>

      {mobileMenuOpen && <button className="mobile-backdrop" aria-label="Закрыть меню" onClick={() => setMobileMenuOpen(false)} />}

      <main className="main-area">
        <header className="topbar">
          <button className="icon-button mobile-menu-button" aria-label="Открыть меню" onClick={() => setMobileMenuOpen(true)}>
            <Menu size={21} />
          </button>
          <div className="breadcrumb"><span>ITAM.BOT</span><ChevronRight size={14} /><strong>{currentPageLabel}</strong></div>
          <div className="topbar-right">
            <button className="checkin-trigger" onClick={() => { setCheckinError(''); setCheckinOpen(true) }}>
              <TicketCheck size={17} /> <span>Отметить посещение</span>
            </button>
            <button className="avatar topbar-avatar" aria-label="Открыть профиль" onClick={() => setPage('profile')}>
              {profile?.first_name?.slice(0, 1) ?? 'У'}
            </button>
          </div>
        </header>

        {connection === 'preview' && (
          <div className="preview-notice">
            <span className="preview-pulse" />
            <span><strong>Режим предпросмотра</strong> · демо-данные, изменения не сохраняются</span>
            <span className="preview-notice-help">Открой Mini App в Telegram, чтобы войти</span>
          </div>
        )}

        <div className="page-content">
          {page === 'home' && (
            <HomePage
              profile={profile}
              passport={passport}
              planIds={planIds}
              upcoming={upcoming}
              recommendation={recommendation}
              intent={intent}
              onIntent={chooseIntent}
              onNavigate={setPage}
              onCommunity={(tab) => {
                setDirectoryTab(tab)
                setPage('services')
              }}
              onOpen={openActivity}
              onTogglePlan={togglePlan}
              onRandom={openRandomActivity}
              onReaction={handleReaction}
              onHide={toggleActivityHidden}
              reaction={recommendationReaction}
              heroIndex={heroIndex}
              mascotMessage={mascotMessage}
              searchInput={searchInput}
              onSearch={setSearchInput}
            />
          )}
          {page === 'catalog' && (
            <CatalogPage
              activities={filteredActivities}
              searchInput={searchInput}
              kindFilter={kindFilter}
              participationFilter={participationFilter}
              plannedOnly={plannedOnly}
              universityFilter={universityFilter}
              facultyFilter={facultyFilter}
              universities={universities}
              faculties={faculties}
              planIds={planIds}
              hiddenActivityIds={hiddenActivityIds}
              hiddenOnly={showHiddenActivities}
              hiddenCount={hiddenActivityCount}
              registrations={previewRegistrations}
              onSearch={setSearchInput}
              onKind={setKindFilter}
              onParticipation={setParticipationFilter}
              onPlannedOnly={setPlannedOnly}
              onUniversity={setUniversityFilter}
              onFaculty={setFacultyFilter}
              onOpen={openActivity}
              onTogglePlan={togglePlan}
              onToggleHidden={toggleActivityHidden}
              onHiddenOnly={setShowHiddenActivities}
              onClearFilters={() => {
                setSearchInput('')
                setKindFilter('all')
                setParticipationFilter('all')
                setPlannedOnly(false)
                setUniversityFilter('')
                setFacultyFilter('')
              }}
            />
          )}
          {page === 'plans' && (
            <PlansPage
              activities={connection === 'preview' ? allActivities.filter((item) => planIds.has(item.id)) : plans}
              registrations={previewRegistrations}
              onOpen={openActivity}
              onNavigate={setPage}
              onTogglePlan={togglePlan}
            />
          )}
          {page === 'services' && (
            <CommunityPage
              tab={directoryTab}
              mentors={mentors}
              services={services}
              members={filteredMembers}
              onTab={setDirectoryTab}
              onNavigate={setPage}
              onRequest={(mentor) => {
                setMentorTarget(mentor)
                setMentorMessage('')
              }}
              memberSearch={memberSearch}
              memberInterest={memberInterest}
              memberUniversity={memberUniversity}
              memberFaculty={memberFaculty}
              onMemberSearch={setMemberSearch}
              onMemberInterest={setMemberInterest}
              onMemberUniversity={setMemberUniversity}
              onMemberFaculty={setMemberFaculty}
              onClearMemberFilters={() => {
                setMemberSearch('')
                setMemberInterest('')
                setMemberUniversity('')
                setMemberFaculty('')
              }}
              onMemberOpen={loadMember}
              requests={mentorRequests}
              onCancelRequest={cancelMyMentorRequest}
            />
          )}
          {page === 'profile' && (
            <ProfilePage
              profile={profile}
              passport={passport}
              planCount={planIds.size}
              connection={connection}
              onLogout={handleLogout}
              onCheckin={() => { setCheckinError(''); setCheckinOpen(true) }}
              onSave={saveProfile}
              saving={profileSaving}
              onOpenOrganizer={() => {
                setIsOrganizer(null)
                setPage('organizer')
              }}
              editing={profileEdit}
              onEdit={() => setProfileEdit((value) => !value)}
              registrations={registrations}
              activities={allActivities}
              schedule={schedule}
              attendance={attendance}
              mentorRequests={mentorRequests}
              activityLoading={connection === 'telegram' && !myActivityLoaded}
              onCancelRequest={cancelMyMentorRequest}
              onOpenActivity={openActivityById}
            />
          )}
          {page === 'organizer' && (
            <OrganizerPage
              authorized={isOrganizer}
              activities={organizerActivityList}
              requests={organizerRequests}
              selectedActivityId={activityEditId}
              registrations={organizerRegistrations}
              token={organizerToken}
              onCreate={createOrganizerActivity}
              onUpdate={updateOrganizerActivity}
              onRequestDecision={decideOrganizerRequest}
              onLoadRegistrations={manageOrganizerRegistrations}
              onRegistrationDecision={decideOrganizerRegistration}
              onIssueToken={generateCheckinToken}
              onAddSession={createOrganizerSession}
            />
          )}
        </div>
      </main>

      <nav className="mobile-nav" aria-label="Навигация">
        {navigation.slice(0, 4).map(({ id, label, icon: Icon }) => (
          <button key={id} className={page === id ? 'mobile-nav-active' : ''} onClick={() => setPage(id)}>
            <Icon size={20} strokeWidth={1.8} /><span>{label}</span>
          </button>
        ))}
      </nav>

      {selectedActivity && (
        <ActivityDialog
          key={selectedActivity.id}
          activity={selectedActivity}
          planned={planIds.has(selectedActivity.id)}
          registrationStatus={
            connection === 'preview'
              ? previewRegistrations[selectedActivity.id] ?? selectedActivity.registration_status
              : selectedActivity.registration_status
          }
          error={activityError}
          onClose={() => setSelectedActivity(null)}
          onTogglePlan={() => togglePlan(selectedActivity)}
          onRegister={(answers) => submitRegistration(selectedActivity, answers)}
          registrationAnswers={registrationAnswers[selectedActivity.id] ?? {}}
          onEditRegistration={(answers) => saveRegistrationAnswers(selectedActivity, answers)}
          onBrowse={() => {
            setSelectedActivity(null)
            setPage('catalog')
          }}
          onCancel={() => removeRegistration(selectedActivity)}
          busy={busyAction}
        />
      )}

      {selectedMember && (
        <MemberDialog member={selectedMember} onClose={() => setSelectedMember(null)} />
      )}

      {mentorTarget !== undefined && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setMentorTarget(undefined)
        }}>
          <section className="dialog-card request-dialog" role="dialog" aria-modal="true" aria-labelledby="request-title">
            <button className="dialog-close" aria-label="Закрыть" onClick={() => setMentorTarget(undefined)}><X size={19} /></button>
            <div className="dialog-kicker">МЕНТОРСКАЯ ПРОГРАММА</div>
            <h2 id="request-title">{mentorTarget ? `Запрос к ${mentorTarget.display_name}` : 'Найти своего ментора'}</h2>
            <p className="dialog-intro">Расскажи, с чем нужна помощь. Координатор подберёт подходящий формат.</p>
            <label className="field-label" htmlFor="mentor-message">Твой запрос</label>
            <textarea
              id="mentor-message"
              className="text-field"
              rows={4}
              maxLength={2000}
              placeholder="Например, хочу подготовиться к первой стажировке во frontend..."
              value={mentorMessage}
              onChange={(event) => setMentorMessage(event.target.value)}
            />
            <div className="dialog-actions">
              <button className="button button-quiet" onClick={() => setMentorTarget(undefined)}>Не сейчас</button>
              <button className="button button-dark" disabled={!mentorMessage.trim() || busyAction} onClick={submitMentorRequest}>
                Отправить запрос <Send size={15} />
              </button>
            </div>
          </section>
        </div>
      )}

      {checkinOpen && (
        <CheckinDialog
          token={checkinToken}
          error={checkinError}
          busy={checkinBusy}
          onTokenChange={(value) => { setCheckinToken(value); setCheckinError('') }}
          onClose={() => setCheckinOpen(false)}
          onSubmit={submitCheckin}
        />
      )}

      {toast && <div className="toast-message" role="status">{toastMascot && <Mascot variant="check-in-success" className="toast-mascot" />}<CheckCircle2 size={17} />{toast}</div>}
    </div>
  )
}

export default App
