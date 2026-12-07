import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { ArrowRight, CheckCircle2, FileText, Languages, Mic } from 'lucide-react'
import { Brand } from '@/components/Brand'
import { Button } from '@/components/ui/button'
import { Input, Label } from '@/components/ui/input'
import { ErrorNotice } from '@/components/ui/misc'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'

const schema = z.object({
  full_name: z.string().min(2, 'onboarding.nameTitle').max(120),
})

type FormValues = z.infer<typeof schema>

const LANGUAGES = [
  { code: 'en', label: 'English', sub: 'English' },
  { code: 'te', label: 'తెలుగు', sub: 'Telugu' },
  { code: 'hi', label: 'हिंदी', sub: 'Hindi' },
] as const

export default function Onboarding() {
  const { t, lang, setLang } = useI18n()
  const { user, updateProfile } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { full_name: user?.full_name ?? '' },
  })

  const submit = async (values: FormValues) => {
    setSaving(true)
    setError(null)
    try {
      await updateProfile({ full_name: values.full_name, language: lang })
      navigate('/app/home', { replace: true })
    } catch (submitError) {
      setError((submitError as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="min-h-screen bg-cream">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-4xl items-center justify-between px-4 sm:px-6">
          <Brand />
          <button
            type="button"
            onClick={() => navigate('/app/home')}
            className="text-sm font-semibold text-muted hover:text-deep"
          >
            {t('onboarding.skip')}
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6 sm:py-14">
        <h1 className="text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
          {t('onboarding.title')}
        </h1>
        <p className="mt-2 text-lg text-muted hc-muted">{t('onboarding.subtitle')}</p>

        {error && (
          <div className="mt-6">
            <ErrorNotice message={error} />
          </div>
        )}

        <section className="mt-8 rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
          <h2 className="flex items-center gap-2 text-xl font-bold text-ink">
            <Languages className="h-5 w-5 text-primary" aria-hidden="true" />
            {t('onboarding.languageTitle')}
          </h2>
          <p className="mt-1 text-sm text-muted hc-muted">{t('onboarding.languageNote')}</p>

          <div className="mt-4 grid gap-3 sm:grid-cols-3" role="group" aria-label={t('common.language')}>
            {LANGUAGES.map((option) => (
              <button
                key={option.code}
                type="button"
                onClick={() => setLang(option.code)}
                aria-pressed={lang === option.code}
                className={cn(
                  'flex min-h-[92px] flex-col items-start justify-center rounded-2xl border-2 px-4 py-4 text-left transition-colors',
                  lang === option.code
                    ? 'border-primary bg-mint'
                    : 'border-line bg-white hover:border-[#cfe5da] hover:bg-cream',
                )}
              >
                <span className="text-2xl font-bold text-deep">{option.label}</span>
                <span className="mt-1 text-xs font-semibold uppercase tracking-wide text-muted">
                  {option.sub}
                </span>
              </button>
            ))}
          </div>
        </section>

        <form
          onSubmit={form.handleSubmit(submit)}
          className="mt-5 rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8"
        >
          <h2 className="text-xl font-bold text-ink">{t('onboarding.nameTitle')}</h2>
          <div className="mt-4 max-w-md">
            <Label htmlFor="full_name">{t('onboarding.nameLabel')}</Label>
            <Input
              id="full_name"
              autoComplete="name"
              placeholder={t('onboarding.namePlaceholder')}
              {...form.register('full_name')}
              aria-invalid={Boolean(form.formState.errors.full_name)}
            />
            {form.formState.errors.full_name && (
              <p role="alert" className="mt-2 text-sm text-danger">
                {t('onboarding.nameLabel')}
              </p>
            )}
          </div>

          <div className="mt-8 rounded-2xl bg-canvas p-5">
            <h3 className="text-base font-bold text-ink">{t('onboarding.aboutTitle')}</h3>
            <ul className="mt-3 space-y-3">
              {[
                { key: 'onboarding.about1', icon: Mic },
                { key: 'onboarding.about2', icon: FileText },
                { key: 'onboarding.about3', icon: CheckCircle2 },
              ].map((item) => (
                <li key={item.key} className="flex items-start gap-3 text-base text-muted hc-muted">
                  <item.icon className="mt-0.5 h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
                  {t(item.key)}
                </li>
              ))}
            </ul>
          </div>

          <Button type="submit" size="lg" loading={saving} className="mt-6 w-full sm:w-auto">
            {saving ? t('onboarding.saving') : t('onboarding.start')}
            <ArrowRight className="h-5 w-5" aria-hidden="true" />
          </Button>
        </form>
      </main>
    </div>
  )
}
