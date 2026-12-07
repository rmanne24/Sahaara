import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { en } from '@/locales/en'
import { en2 } from '@/locales/en2'
import { te } from '@/locales/te'
import { te2 } from '@/locales/te2'
import { hi } from '@/locales/hi'
import { hi2 } from '@/locales/hi2'
import type { Lang } from '@/lib/api'

const EN: Record<string, string> = { ...en, ...en2 }
export const DICTIONARIES: Record<Lang, Record<string, string>> = {
  en: EN,
  te: { ...EN, ...te, ...te2 },
  hi: { ...EN, ...hi, ...hi2 },
}

const STORAGE_KEY = 'sahaara.lang'

function readLang(): Lang {
  const stored = localStorage.getItem(STORAGE_KEY)
  return stored === 'te' || stored === 'hi' || stored === 'en' ? stored : 'en'
}

export function translate(lang: Lang, key: string, vars?: Record<string, string | number>) {
  const template = DICTIONARIES[lang]?.[key] ?? EN[key] ?? key
  if (!vars) return template
  return Object.entries(vars).reduce(
    (text, [name, value]) => text.replaceAll(`{${name}}`, String(value)),
    template,
  )
}

type I18nValue = {
  lang: Lang
  setLang: (lang: Lang) => void
  t: (key: string, vars?: Record<string, string | number>) => string
  localized: (value: { en: string; te: string; hi: string } | null | undefined) => string
}

const I18nContext = createContext<I18nValue | null>(null)

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>(readLang)

  useEffect(() => {
    const root = document.documentElement
    root.lang = lang
    root.classList.toggle('font-telugu', lang === 'te')
    root.classList.toggle('font-hindi', lang === 'hi')
    localStorage.setItem(STORAGE_KEY, lang)
  }, [lang])

  const setLang = useCallback((next: Lang) => setLangState(next), [])

  const value = useMemo<I18nValue>(
    () => ({
      lang,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      localized: (text) => (text ? text[lang] || text.en : ''),
    }),
    [lang, setLang],
  )

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

export function useI18n() {
  const context = useContext(I18nContext)
  if (!context) throw new Error('useI18n must be used inside I18nProvider')
  return context
}
