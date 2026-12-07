import { useEffect, useRef, useState } from 'react'
import { Check, Contrast, Languages, Settings2, X } from 'lucide-react'
import { useI18n } from '@/lib/i18n'
import { useAccessibility, type TextScale } from '@/lib/accessibility'
import { useAuth } from '@/lib/auth'
import { api } from '@/lib/api'
import { cn } from '@/lib/utils'

const LANGS = [
  { code: 'en', label: 'English', key: 'lang.en' },
  { code: 'te', label: 'తెలుగు', key: 'lang.te' },
  { code: 'hi', label: 'हिंदी', key: 'lang.hi' },
] as const

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { lang, setLang, t } = useI18n()
  const { user } = useAuth()

  const change = (code: 'en' | 'te' | 'hi') => {
    setLang(code)
    if (user) {
      void api.updateMe({ language: code }).catch(() => undefined)
    }
  }

  return (
    <div
      className="flex items-center gap-1 rounded-full border border-line bg-white p-1"
      role="group"
      aria-label={t('settings.language')}
    >
      {LANGS.map((option) => (
        <button
          key={option.code}
          type="button"
          onClick={() => change(option.code)}
          aria-pressed={lang === option.code}
          className={cn(
            'rounded-full px-3 py-1.5 text-sm font-semibold transition-colors',
            lang === option.code ? 'bg-primary text-white' : 'text-muted hover:text-deep',
          )}
        >
          {compact ? option.label : t(option.key)}
        </button>
      ))}
    </div>
  )
}

export function AccessibilityMenu() {
  const { t } = useI18n()
  const { scale, setScale, contrast, setContrast } = useAccessibility()
  const [open, setOpen] = useState(false)
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onClick = (event: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(event.target as Node)) setOpen(false)
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const scales: { key: TextScale; label: string }[] = [
    { key: 'normal', label: t('settings.textSizeNormal') },
    { key: 'large', label: t('settings.textSizeLarge') },
    { key: 'xl', label: t('settings.textSizeXl') },
  ]

  return (
    <div className="relative" ref={panelRef}>
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="dialog"
        className="inline-flex h-10 items-center gap-2 rounded-full border border-line bg-white px-3 text-sm font-semibold text-deep hover:bg-cream"
      >
        <Settings2 className="h-4 w-4" aria-hidden="true" />
        <span className="hidden sm:inline">{t('settings.open')}</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={t('settings.title')}
          className="absolute right-0 z-40 mt-2 w-72 rounded-3xl border border-line bg-white p-5 shadow-lift"
        >
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-ink">{t('settings.title')}</h2>
            <button type="button" onClick={() => setOpen(false)} aria-label={t('common.close')}>
              <X className="h-4 w-4 text-muted" aria-hidden="true" />
            </button>
          </div>

          <p className="mt-4 text-sm font-semibold text-ink">{t('settings.textSize')}</p>
          <div className="mt-2 grid grid-cols-3 gap-1.5" role="group" aria-label={t('settings.textSize')}>
            {scales.map((option) => (
              <button
                key={option.key}
                type="button"
                aria-pressed={scale === option.key}
                onClick={() => setScale(option.key)}
                className={cn(
                  'rounded-xl border px-2 py-2 text-xs font-semibold',
                  scale === option.key
                    ? 'border-primary bg-mint text-deep'
                    : 'border-line text-muted hover:bg-cream',
                )}
              >
                {option.label}
              </button>
            ))}
          </div>

          <div className="mt-5 flex items-center justify-between">
            <span className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Contrast className="h-4 w-4" aria-hidden="true" />
              {t('settings.contrast')}
            </span>
            <button
              type="button"
              role="switch"
              aria-checked={contrast}
              onClick={() => setContrast(!contrast)}
              className={cn(
                'relative h-7 w-12 rounded-full border transition-colors',
                contrast ? 'border-primary bg-primary' : 'border-line bg-cream',
              )}
            >
              <span
                className={cn(
                  'absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all',
                  contrast ? 'left-6' : 'left-0.5',
                )}
              />
            </button>
          </div>

          <div className="mt-5">
            <p className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Languages className="h-4 w-4" aria-hidden="true" />
              {t('settings.language')}
            </p>
            <div className="mt-2">
              <LanguageSwitcher compact />
            </div>
          </div>

          <p className="mt-4 text-xs text-muted">{t('settings.note')}</p>
        </div>
      )}
    </div>
  )
}

export function DemoBadge() {
  const { t } = useI18n()
  const [live, setLive] = useState<{ sie: boolean; llm: boolean } | null>(null)

  useEffect(() => {
    void api
      .systemStatus()
      .then((status) => setLive({ sie: status.sie.configured, llm: status.llm.mode === 'live' }))
      .catch(() => setLive(null))
  }, [])

  if (!live) return null
  if (live.sie && live.llm) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-[#cfe5da] bg-mint px-2.5 py-1 text-[11px] font-semibold text-success">
        <Check className="h-3 w-3" aria-hidden="true" /> Live AI
      </span>
    )
  }
  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-line bg-cream px-2.5 py-1 text-[11px] font-semibold text-muted"
      title={t('common.demo')}
    >
      {t('common.demo')}
    </span>
  )
}
