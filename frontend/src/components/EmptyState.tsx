import { Mascot } from './Mascot'

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
}: {
  title: string
  description: string
  actionLabel: string
  onAction: () => void
}) {
  return (
    <section className="mascot-empty-state" aria-live="polite">
      <div className="mascot-empty-card">
        <span className="mascot-empty-accent" aria-hidden="true" />
        <h3>{title}</h3>
        <p>{description}</p>
        <button className="button button-lime mascot-empty-action" onClick={onAction}>
          {actionLabel}
        </button>
      </div>
      <Mascot variant="empty" className="empty-mascot" />
    </section>
  )
}
