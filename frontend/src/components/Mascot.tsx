import type { Intent } from '../app-types'
import onboardingCat from '../assets/mascot-onboarding.svg'
import checkinSuccess from '../assets/check-in-success.svg'
import emptyState from '../assets/empty-state.svg'
import errorState from '../assets/error-state.svg'

export type MascotVariant = Intent | 'check-in-success' | 'empty' | 'error'

const artwork: Record<MascotVariant, string> = {
  beginner: onboardingCat,
  team: onboardingCat,
  social: onboardingCat,
  grow: onboardingCat,
  explore: onboardingCat,
  'check-in-success': checkinSuccess,
  empty: emptyState,
  error: errorState,
}

export function Mascot({
  variant,
  className,
}: {
  variant: MascotVariant
  className?: string
}) {
  return <img className={className} src={artwork[variant]} alt="" aria-hidden="true" />
}
