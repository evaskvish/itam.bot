import { ArrowRight, X } from 'lucide-react'
import { Mascot } from '../Mascot'

export function CheckinDialog({
  token,
  error,
  busy,
  onTokenChange,
  onClose,
  onSubmit,
}: {
  token: string
  error: string
  busy: boolean
  onTokenChange: (value: string) => void
  onClose: () => void
  onSubmit: (value?: string) => void
}) {
  function scanQr() {
    const telegram = window.Telegram?.WebApp
    if (!telegram?.showScanQrPopup) return
    telegram.showScanQrPopup({ text: 'Наведите камеру на QR-код чекина' }, (value) => {
      telegram.closeScanQrPopup?.()
      onTokenChange(value)
      onSubmit(value)
      return true
    })
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section className="dialog-card checkin-dialog" role="dialog" aria-modal="true" aria-labelledby="checkin-title">
        <button className="dialog-close" aria-label="Закрыть" onClick={onClose}><X size={19} /></button>
        <div className="checkin-graphic"><div className="checkin-qr-placeholder"><span /><span /><span /><i /><i /><i /></div><div className="checkin-spark checkin-spark-one">✳</div><div className="checkin-spark checkin-spark-two">✦</div></div>
        <div className="dialog-kicker">ТВОЁ ПРИСУТСТВИЕ ИМЕЕТ ЗНАЧЕНИЕ</div>
        <h2 id="checkin-title">Ты здесь —<br /><em>отметься.</em></h2>
        <p className="dialog-intro">Отсканируй QR-код организатора или введи код вручную.</p>
        <label className="field-label" htmlFor="checkin-code">Код чекина</label>
        <input id="checkin-code" className="text-field checkin-input" autoComplete="off" value={token} onChange={(event) => onTokenChange(event.target.value)} placeholder="Вставь код сюда" onKeyDown={(event) => { if (event.key === 'Enter') onSubmit() }} />
        {error && <div className="dialog-error-state" role="alert"><Mascot variant="error" className="dialog-error-mascot" /><div className="dialog-error-copy"><strong>{error}</strong><small>Попроси организатора выпустить новый токен и попробуй ещё раз.</small></div><button className="button button-lime dialog-error-action" onClick={scanQr} disabled={!window.Telegram?.WebApp?.showScanQrPopup}>Сканировать QR</button></div>}
        <button className="button button-lime checkin-submit" disabled={!token.trim() || busy} onClick={() => onSubmit()}>{busy ? 'Проверяем…' : 'Подтвердить посещение'} <ArrowRight size={16} /></button>
        {!error && <button className="checkin-scan-link" onClick={scanQr} disabled={!window.Telegram?.WebApp?.showScanQrPopup}><span>▦</span> Сканировать QR-код</button>}
        {!window.Telegram?.WebApp?.showScanQrPopup && <p className="checkin-hint">Сканирование доступно в приложении Telegram. На компьютере введи код вручную.</p>}
      </section>
    </div>
  )
}
