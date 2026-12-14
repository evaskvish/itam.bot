import type { Intent } from '../app-types'
import mascotSprite from '../assets/mascot-sprite.svg'

export type MascotVariant = Intent | 'check-in-success' | 'empty' | 'error'

const spriteSymbol: Record<MascotVariant, string> = {
  beginner: 'mascot-beginner',
  team: 'mascot-team',
  social: 'mascot-social',
  grow: 'mascot-grow',
  explore: 'mascot-explore',
  'check-in-success': 'mascot-success',
  empty: 'mascot-empty',
  error: 'mascot-error',
}

export function Mascot({
  variant,
  className,
}: {
  variant: MascotVariant
  className?: string
}) {
  const isHomeMood = ['beginner', 'team', 'social', 'grow', 'explore'].includes(variant)
  const viewBox = isHomeMood
    ? '0 0 1024 1024'
    : '0 0 102 102'

  return (
    <svg className={className} viewBox={viewBox} aria-hidden="true" focusable="false">
      <use href={`${mascotSprite}#${spriteSymbol[variant]}`} />
    </svg>
  )
}
