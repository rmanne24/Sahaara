import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, HeartHandshake, RefreshCw, ShieldCheck, User } from 'lucide-react'
import { Brand } from '@/components/Brand'
import { GoogleSignIn } from '@/components/GoogleSignIn'
import { LanguageSwitcher } from '@/components/Preferences'
import { Button } from '@/components/ui/button'
import { ErrorNotice } from '@/components/ui/misc'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { api } from '@/lib/api'

export default function Login() {
  const { t } = useI18n()
  const { login, user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const [chosen, setChosen] = useState<'senior' | 'caregiver' | null>(null)

  if (user) {
    return <Navigate to={user.role === 'caregiver' ? '/caregiver/overview' : '/app/home'} replace />
  }

  const signIn = useMutation({
    mutationFn: (role: 'senior' | 'caregiver') => login(role),
    onSuccess: (account) => {
      void queryClient.invalidateQueries()
      navigate(account.role === 'caregiver' ? '/caregiver/overview' : '/app/home', { replace: true })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const reset = useMutation({
    mutationFn: () => api.resetDemo(),
    onSuccess: () => {
      queryClient.clear()
      setError(null)
      signIn.mutate(chosen ?? 'senior')
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const choose = (role: 'senior' | 'caregiver') => {
    setError(null)
    setChosen(role)
    signIn.mutate(role)
  }

  const personas = [
    {
      role: 'senior' as const,
      title: t('auth.seniorTitle'),
      name: 'Lakshmi Devi',
      description: t('auth.seniorDesc'),
      cta: t('auth.continueSenior'),
      icon: User,
    },
    {
      role: 'caregiver' as const,
      title: t('auth.caregiverTitle'),
      name: 'Ananya Rao',
      description: t('auth.caregiverDesc'),
      cta: t('auth.continueCaregiver'),
      icon: HeartHandshake,
    },
  ]

  return (
    <div className="min-h-screen bg-canvas">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Brand />
          <div className="flex items-center gap-2">
            <Link to="/demo" className="text-sm font-semibold text-primary hover:text-deep">
              {t('auth.demoGuideLink')}
            </Link>
            <LanguageSwitcher compact />
            <Link to="/" className="text-sm font-semibold text-primary hover:text-deep">
              {t('common.back')}
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-10 sm:px-6 sm:py-16">
        <div className="mx-auto max-w-2xl text-center">
          <span className="inline-flex items-center gap-2 rounded-full border border-[#cfe5da] bg-mint px-3 py-1 text-xs font-bold uppercase tracking-wide text-primary">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Sahaara
          </span>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
            {t('auth.title')}
          </h1>
          <p className="mt-3 text-lg text-muted hc-muted">{t('auth.subtitle')}</p>
        </div>

        {error && (
          <div className="mx-auto mt-6 max-w-xl">
            <ErrorNotice message={error} />
          </div>
        )}

        <div className="mx-auto mt-8 max-w-xl rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
          <h2 className="text-center text-lg font-bold text-ink">{t('auth.googleTitle')}</h2>
          <div className="mt-4">
            <GoogleSignIn onError={setError} />
          </div>
        </div>

        <div className="mx-auto mt-8 flex max-w-xl items-center gap-3">
          <span className="h-px flex-1 bg-line" aria-hidden="true" />
          <span className="text-xs font-semibold uppercase tracking-wide text-muted">
            {t('auth.orDivider')}
          </span>
          <span className="h-px flex-1 bg-line" aria-hidden="true" />
        </div>

        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {personas.map((persona) => (
            <section
              key={persona.role}
              className="flex flex-col rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8"
            >
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-mint text-primary">
                <persona.icon className="h-6 w-6" aria-hidden="true" />
              </span>
              <h2 className="mt-4 text-xl font-bold text-ink">{persona.title}</h2>
              <p className="mt-1 text-sm font-semibold text-primary">{persona.name}</p>
              <p className="mt-2 flex-1 text-base leading-relaxed text-muted hc-muted">
                {persona.description}
              </p>
              <Button
                className="mt-6"
                size="lg"
                loading={signIn.isPending && chosen === persona.role}
                onClick={() => choose(persona.role)}
              >
                {persona.cta}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </section>
          ))}
        </div>

        <div className="mx-auto mt-8 max-w-xl rounded-2xl border border-line bg-cream px-5 py-4 text-center">
          <p className="text-sm leading-relaxed text-muted">{t('auth.demoNote')}</p>
          <Link
            to="/demo"
            className="mt-3 inline-flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2 text-sm font-semibold text-deep hover:bg-mint"
          >
            {t('auth.demoGuideLink')}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
          <div className="mt-3" />
          <button
            type="button"
            onClick={() => reset.mutate()}
            className="mt-3 inline-flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2 text-sm font-semibold text-deep hover:bg-mint"
          >
            <RefreshCw
              className={`h-4 w-4 ${reset.isPending ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
            {reset.isPending ? t('auth.resetting') : t('auth.reset')}
          </button>
        </div>

        <p className="mx-auto mt-8 max-w-2xl text-center text-xs leading-relaxed text-muted">
          {t('landing.disclaimer')}
        </p>
      </main>
    </div>
  )
}
