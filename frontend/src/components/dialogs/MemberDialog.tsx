import { X } from 'lucide-react'
import type { Member } from '../../types'

export function MemberDialog({ member, onClose }: { member: Member; onClose: () => void }) {
  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <section className="dialog-card member-dialog" role="dialog" aria-modal="true" aria-labelledby="member-dialog-title">
        <button className="dialog-close" aria-label="Закрыть" onClick={onClose}><X size={19} /></button>
        <div className="profile-identity">
          <div className="profile-avatar-large">{member.photo_url ? <img src={member.photo_url} alt="" /> : member.first_name.slice(0, 1)}</div>
          <div><span className="profile-kicker">УЧАСТНИК ITAM</span><h2 id="member-dialog-title">{member.first_name}</h2><span>{[member.faculty, member.university].filter(Boolean).join(' · ')}</span></div>
        </div>
        <p>{member.bio || 'Пока нет описания профиля.'}</p>
        <p className="privacy-note">Контакты и Telegram username не показываются.</p>
      </section>
    </div>
  )
}
