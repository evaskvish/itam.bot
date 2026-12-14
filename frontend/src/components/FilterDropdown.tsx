import { useEffect, useRef, useState } from 'react'
import { ChevronDown } from 'lucide-react'

type Option = { value: string; label: string }

export function FilterDropdown({ label, value, options, onChange }: {
  label: string
  value: string
  options: Option[]
  onChange: (value: string) => void
}) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const activeIndex = Math.max(0, options.findIndex((option) => option.value === value))

  useEffect(() => {
    if (!open) return
    const closeOutside = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    const closeEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeEscape)
    }
  }, [open])

  const choose = (option: Option) => {
    onChange(option.value)
    setOpen(false)
  }

  return (
    <div className={`select-wrap filter-dropdown${open ? ' is-open' : ''}`} ref={rootRef}>
      <span>{label}</span>
      <button
        type="button"
        className="filter-dropdown-trigger"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
        onKeyDown={(event) => {
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            setOpen(true)
          }
          if (event.key === 'Enter' && open) {
            event.preventDefault()
            choose(options[activeIndex])
          }
        }}
      >
        <span className="filter-dropdown-value">{options.find((option) => option.value === value)?.label ?? options[0]?.label}</span>
        <ChevronDown size={16} aria-hidden="true" />
      </button>
      {open && (
        <div className="filter-dropdown-menu" role="listbox" aria-label={label}>
          {options.map((option) => (
            <button
              type="button"
              role="option"
              aria-selected={option.value === value}
              className={`filter-dropdown-option${option.value === value ? ' is-selected' : ''}`}
              key={option.value}
              onClick={() => choose(option)}
            >{option.label}</button>
          ))}
        </div>
      )}
    </div>
  )
}
