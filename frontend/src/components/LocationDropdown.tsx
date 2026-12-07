import { useEffect, useRef, useState } from 'react'
import { Check, ChevronDown, MapPin } from 'lucide-react'

export type AreaOption = {
  id: number
  name: string
  district?: string
}

type LocationDropdownProps = {
  areas: AreaOption[]
  selectedArea: string
  loading: boolean
  error: string
  onSelect: (areaName: string) => void
  onRetry: () => void
}

export function LocationDropdown({
  areas,
  selectedArea,
  loading,
  error,
  onSelect,
  onRetry,
}: LocationDropdownProps) {
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!open) return

    function handleOutside(event: MouseEvent | TouchEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false)
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpen(false)
      }
    }

    document.addEventListener('mousedown', handleOutside)
    document.addEventListener('touchstart', handleOutside)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleOutside)
      document.removeEventListener('touchstart', handleOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  function choose(areaName: string) {
    onSelect(areaName)
    setOpen(false)
  }

  return (
    <div className="location-wrap" ref={containerRef}>
      <button
        type="button"
        className="location"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label="এলাকা নির্বাচন করুন"
        onClick={() => setOpen((prev) => !prev)}
      >
        <MapPin size={17} />
        <span className="location-label">{selectedArea || 'সব এলাকা'}</span>
        <ChevronDown size={15} className={`location-chevron${open ? ' open' : ''}`} />
      </button>

      {open && (
        <div className="location-menu" role="listbox" aria-label="এলাকার তালিকা">
          {loading && areas.length === 0 ? (
            <div className="location-state">এলাকা লোড হচ্ছে…</div>
          ) : error ? (
            <div className="location-state location-state-error">
              <span>{error}</span>
              <button type="button" className="text-link" onClick={onRetry}>
                আবার চেষ্টা করুন
              </button>
            </div>
          ) : areas.length === 0 ? (
            <div className="location-state">কোনো এলাকা পাওয়া যায়নি</div>
          ) : (
            <>
              <button
                type="button"
                role="option"
                aria-selected={selectedArea === ''}
                className={`location-option${selectedArea === '' ? ' selected' : ''}`}
                onClick={() => choose('')}
              >
                <span>সব এলাকা</span>
                {selectedArea === '' && <Check size={14} />}
              </button>
              {areas.map((item) => {
                const isSelected = selectedArea === item.name
                return (
                  <button
                    key={item.id}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={`location-option${isSelected ? ' selected' : ''}`}
                    onClick={() => choose(item.name)}
                  >
                    <span>
                      {item.name}
                      {item.district ? <small className="location-district"> · {item.district}</small> : null}
                    </span>
                    {isSelected && <Check size={14} />}
                  </button>
                )
              })}
            </>
          )}
        </div>
      )}
    </div>
  )
}

export default LocationDropdown
