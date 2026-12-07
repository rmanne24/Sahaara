import { createContext, useContext, useEffect, useMemo, useState } from 'react'

export type TextScale = 'normal' | 'large' | 'xl'

type Prefs = {
  scale: TextScale
  contrast: boolean
  setScale: (scale: TextScale) => void
  setContrast: (value: boolean) => void
}

const SCALES: Record<TextScale, number> = {
  normal: 1,
  large: 1.125,
  xl: 1.25,
}

const STORAGE_KEY = 'sahaara.accessibility'

const AccessibilityContext = createContext<Prefs | null>(null)

function readPrefs(): { scale: TextScale; contrast: boolean } {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw) as { scale?: TextScale; contrast?: boolean }
      return {
        scale: parsed.scale && parsed.scale in SCALES ? parsed.scale : 'normal',
        contrast: Boolean(parsed.contrast),
      }
    }
  } catch {
    /* fall through to defaults */
  }
  return { scale: 'normal', contrast: false }
}

export function AccessibilityProvider({ children }: { children: React.ReactNode }) {
  const initial = useMemo(readPrefs, [])
  const [scale, setScale] = useState<TextScale>(initial.scale)
  const [contrast, setContrast] = useState(initial.contrast)

  useEffect(() => {
    document.documentElement.style.setProperty('--font-scale', String(SCALES[scale]))
    document.documentElement.classList.toggle('high-contrast', contrast)
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ scale, contrast }))
  }, [scale, contrast])

  const value = useMemo<Prefs>(
    () => ({ scale, contrast, setScale, setContrast }),
    [scale, contrast],
  )

  return (
    <AccessibilityContext.Provider value={value}>{children}</AccessibilityContext.Provider>
  )
}

export function useAccessibility() {
  const context = useContext(AccessibilityContext)
  if (!context) throw new Error('useAccessibility must be used inside AccessibilityProvider')
  return context
}
