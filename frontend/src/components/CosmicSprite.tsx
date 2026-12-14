import spriteUrl from '../assets/mascot-sprite.svg'

export type CosmicSymbol = 'cosmic-planet' | 'cosmic-atom' | 'cosmic-star'

export function CosmicSprite({
  name,
  className,
}: {
  name: CosmicSymbol
  className?: string
}) {
  const viewBox = name === 'cosmic-planet' ? '0 0 220 170' : name === 'cosmic-atom' ? '0 0 180 140' : '0 0 120 120'

  return (
    <svg className={className} viewBox={viewBox} aria-hidden="true" focusable="false">
      <use href={`${spriteUrl}#${name}`} />
    </svg>
  )
}
