import type { Intent } from '../app-types'
import curiousCat from '../assets/mascot/01-kot-naklon 1.svg'
import calmCat from '../assets/mascot/02-kot-lezhit 1.svg'
import energeticCat from '../assets/mascot/03-kot-molniya 1.svg'
import happyCat from '../assets/mascot/04-kot-raduetsya 1.svg'
import pawCat from '../assets/mascot/05-kot-lapa 1.svg'
import checkinSuccess from '../assets/mascot/check-in-success.svg'
import emptyState from '../assets/mascot/empty-state.svg'
import errorState from '../assets/mascot/error-state.svg'

export type MascotVariant = Intent | 'check-in-success' | 'empty' | 'error'

const artwork: Record<MascotVariant, string> = {
  beginner: curiousCat,
  team: pawCat,
  social: calmCat,
  grow: happyCat,
  explore: energeticCat,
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
