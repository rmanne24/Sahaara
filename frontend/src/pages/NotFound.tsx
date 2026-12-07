import { Link } from 'react-router-dom'
import { HeartHandshake } from 'lucide-react'
import { Brand } from '@/components/Brand'
import { useI18n } from '@/lib/i18n'

export default function NotFound() {
  const { t } = useI18n()
  return (
    <div className="flex min-h-screen flex-col bg-cream">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-16 max-w-5xl items-center px-4 sm:px-6">
          <Brand />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-16">
        <div className="max-w-md text-center">
          <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-mint text-primary">
            <HeartHandshake className="h-8 w-8" aria-hidden="true" />
          </span>
          <h1 className="mt-5 text-3xl font-extrabold text-deep">{t('errors.notFound')}</h1>
          <p className="mt-2 text-base text-muted hc-muted">{t('errors.notFoundDesc')}</p>
          <div className="mt-6 flex flex-col justify-center gap-2 sm:flex-row">
            <Link
              to="/app/home"
              className="inline-flex min-h-12 items-center justify-center rounded-2xl bg-primary px-5 text-sm font-semibold text-white hover:bg-deep"
            >
              {t('errors.goHome')}
            </Link>
            <Link
              to="/"
              className="inline-flex min-h-12 items-center justify-center rounded-2xl border border-line bg-white px-5 text-sm font-semibold text-deep hover:bg-mint"
            >
              {t('common.back')}
            </Link>
          </div>
        </div>
      </main>
    </div>
  )
}
