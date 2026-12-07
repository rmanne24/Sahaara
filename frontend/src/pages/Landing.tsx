import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Check,
  FileSearch,
  Lock,
  Mic,
  ShieldCheck,
  Users,
} from 'lucide-react'
import { Brand } from '@/components/Brand'
import { LanguageSwitcher } from '@/components/Preferences'
import { useI18n } from '@/lib/i18n'
import { useAuth } from '@/lib/auth'

export default function Landing() {
  const { t } = useI18n()
  const { user } = useAuth()
  const homePath = user?.role === 'caregiver' ? '/caregiver/overview' : '/app/home'

  const steps = [
    { title: 'landing.how1Title', desc: 'landing.how1Desc', icon: Mic },
    { title: 'landing.how2Title', desc: 'landing.how2Desc', icon: FileSearch },
    { title: 'landing.how3Title', desc: 'landing.how3Desc', icon: Users },
  ]

  const reasons = [
    { title: 'landing.why1Title', desc: 'landing.why1Desc', icon: Mic },
    { title: 'landing.why2Title', desc: 'landing.why2Desc', icon: FileSearch },
    { title: 'landing.why3Title', desc: 'landing.why3Desc', icon: ShieldCheck },
    { title: 'landing.why4Title', desc: 'landing.why4Desc', icon: Users },
    { title: 'landing.why5Title', desc: 'landing.why5Desc', icon: Check },
  ]

  return (
    <div className="min-h-screen bg-cream text-ink">
      <header className="sticky top-0 z-30 border-b border-line/70 bg-cream/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Brand />
          <div className="flex items-center gap-2">
            <Link
              to="/demo"
              className="hidden min-h-10 items-center rounded-full border border-line bg-white px-4 text-sm font-semibold text-deep hover:bg-mint sm:inline-flex"
            >
              Guided demo
            </Link>
            <div className="hidden sm:block">
              <LanguageSwitcher />
            </div>
            <div className="sm:hidden">
              <LanguageSwitcher compact />
            </div>
            <Link
              to={user ? homePath : '/login'}
              className="inline-flex min-h-10 items-center rounded-full bg-primary px-4 text-sm font-semibold text-white hover:bg-deep"
            >
              {user ? t('nav.home') : t('landing.signIn')}
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-16 pt-10 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:gap-14 lg:pb-24 lg:pt-16">
          <div className="animate-rise">
            <p className="inline-flex items-center gap-2 rounded-full border border-[#cfe5da] bg-white px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-primary">
              <span className="h-1.5 w-1.5 rounded-full bg-primary" aria-hidden="true" />
              {t('landing.label')}
            </p>
            <h1 className="mt-5 text-4xl font-extrabold leading-[1.1] tracking-tight text-deep sm:text-5xl lg:text-[3.5rem]">
              {t('landing.title')}
            </h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-muted hc-muted sm:text-xl">
              {t('landing.desc')}
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link
                to={user ? homePath : '/login'}
                className="inline-flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-primary px-7 text-lg font-semibold text-white shadow-lift transition-colors hover:bg-deep"
              >
                {t('landing.ctaPrimary')}
                <ArrowRight className="h-5 w-5" aria-hidden="true" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex min-h-14 items-center justify-center gap-2 rounded-2xl border border-line bg-white px-7 text-lg font-semibold text-deep transition-colors hover:bg-mint"
              >
                {t('landing.ctaSecondary')}
              </a>
            </div>
            <ul className="mt-8 flex flex-wrap gap-x-6 gap-y-3 text-sm text-muted">
              {[t('landing.trust1'), t('landing.why4Title'), t('landing.why5Title')].map((item) => (
                <li key={item} className="flex items-center gap-2">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-mint text-primary">
                    <Check className="h-3 w-3" aria-hidden="true" />
                  </span>
                  {item}
                </li>
              ))}
            </ul>
          </div>

          <div className="relative animate-rise" style={{ animationDelay: '120ms' }}>
            <div className="absolute -inset-3 rounded-[2rem] bg-mint/70" aria-hidden="true" />
            <figure className="relative overflow-hidden rounded-[1.75rem] border border-line bg-white shadow-lift">
              <img
                src="/images/hero.jpg"
                alt="An elderly Indian woman with her daughter beside her, reviewing medical papers and a phone at their dining table."
                className="h-[320px] w-full object-cover sm:h-[420px]"
                loading="eager"
              />
            </figure>
            <div className="relative -mt-8 ml-4 w-[86%] rounded-2xl border border-line bg-white/95 p-4 shadow-lift backdrop-blur">
              <p className="text-[11px] font-bold uppercase tracking-[0.12em] text-primary">
                {t('home.stepOf', { step: 2, label: t('home.stage2') })}
              </p>
              <p className="mt-1 text-base font-semibold text-deep">{t('home.progressTitle')}</p>
              <div className="mt-3 flex gap-1.5" aria-hidden="true">
                {[1, 2, 3, 4, 5].map((step) => (
                  <span
                    key={step}
                    className={`h-1.5 flex-1 rounded-full ${step <= 2 ? 'bg-primary' : 'bg-line'}`}
                  />
                ))}
              </div>
              <p className="mt-2 text-xs text-muted">{t('home.speakIn')}</p>
            </div>
          </div>
        </section>

        <section id="how-it-works" className="border-y border-line bg-white py-16 sm:py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <div className="max-w-2xl">
              <p className="text-xs font-bold uppercase tracking-[0.16em] text-primary">
                {t('landing.howCta')}
              </p>
              <h2 className="mt-3 text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
                {t('landing.howTitle')}
              </h2>
            </div>
            <ol className="mt-10 grid gap-5 md:grid-cols-3">
              {steps.map((step, index) => (
                <li
                  key={step.title}
                  className="rounded-3xl border border-line bg-canvas p-6 transition-shadow hover:shadow-soft"
                >
                  <div className="flex items-center justify-between">
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-mint text-primary">
                      <step.icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="text-3xl font-extrabold text-line">0{index + 1}</span>
                  </div>
                  <h3 className="mt-5 text-xl font-bold text-ink">{t(step.title)}</h3>
                  <p className="mt-2 text-base leading-relaxed text-muted hc-muted">{t(step.desc)}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="py-16 sm:py-20">
          <div className="mx-auto max-w-6xl px-4 sm:px-6">
            <h2 className="text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
              {t('landing.whyTitle')}
            </h2>
            <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
              {reasons.map((reason) => (
                <article
                  key={reason.title}
                  className="rounded-3xl border border-line bg-white p-6 shadow-soft"
                >
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-mint text-primary">
                    <reason.icon className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <h3 className="mt-4 text-lg font-bold text-ink">{t(reason.title)}</h3>
                  <p className="mt-2 text-base leading-relaxed text-muted hc-muted">{t(reason.desc)}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 pb-16 sm:px-6 sm:pb-20">
          <div className="overflow-hidden rounded-[2rem] bg-deep text-white">
            <div className="grid gap-8 p-8 sm:p-12 lg:grid-cols-[1fr_1fr]">
              <div>
                <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold">
                  <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                  {t('landing.trustTitle')}
                </span>
                <h2 className="mt-4 text-3xl font-extrabold tracking-tight sm:text-4xl">
                  {t('landing.trustTitle')}
                </h2>
                <p className="mt-3 max-w-md text-base leading-relaxed text-white/80">
                  {t('landing.trustDesc')}
                </p>
                <Link
                  to={user ? homePath : '/login'}
                  className="mt-7 inline-flex min-h-12 items-center gap-2 rounded-2xl bg-white px-6 text-base font-semibold text-deep hover:bg-mint"
                >
                  {t('landing.ctaPrimary')}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
              <ul className="space-y-4">
                {[t('landing.trust1'), t('landing.trust2'), t('landing.trust3')].map((point) => (
                  <li key={point} className="flex items-start gap-3 rounded-2xl bg-white/10 p-4">
                    <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-deep">
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    <p className="text-base leading-relaxed text-white/90">{point}</p>
                  </li>
                ))}
              </ul>
            </div>
            <div className="border-t border-white/10 bg-[#0c3d31] px-8 py-5 sm:px-12">
              <p className="text-sm leading-relaxed text-white/75">{t('landing.disclaimer')}</p>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line bg-white py-10">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 sm:px-6 md:flex-row md:items-start md:justify-between">
          <div>
            <Brand />
            <p className="mt-3 max-w-md text-sm leading-relaxed text-muted">{t('landing.footer')}</p>
          </div>
          <div className="flex flex-col gap-2 text-sm text-muted">
            <a className="font-semibold text-primary hover:text-deep" href="/docs" target="_blank" rel="noreferrer">
              API documentation
            </a>
            <a className="font-semibold text-primary hover:text-deep" href="/docs#/default" target="_blank" rel="noreferrer">
              Swagger
            </a>
            <span>{t('landing.disclaimer').split('.')[0]}.</span>
          </div>
        </div>
      </footer>
    </div>
  )
}
