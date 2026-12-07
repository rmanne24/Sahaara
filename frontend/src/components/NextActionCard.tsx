import { Link } from 'react-router-dom'
import { AlertCircle, ArrowRight, CheckCircle2, FileUp, HeartHandshake, Sparkles } from 'lucide-react'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import type { NextAction } from '@/lib/api'

const ICONS: Record<string, React.ElementType> = {
  upload: FileUp,
  alert: AlertCircle,
  check: CheckCircle2,
  family: HeartHandshake,
  document: Sparkles,
  hospital: Sparkles,
}

export function NextActionCard({ action }: { action: NextAction }) {
  const { t, localized } = useI18n()
  const Icon = ICONS[action.icon ?? 'check'] ?? Sparkles
  const tone =
    action.severity === 'blocking'
      ? 'border-[#F3DFC0] bg-[#FFFBF3]'
      : action.severity === 'success'
        ? 'border-[#cfe5da] bg-mint'
        : 'border-line bg-white'

  return (
    <section
      aria-labelledby="next-action-title"
      className={cn('hc-card rounded-3xl border p-6 shadow-soft sm:p-8', tone)}
    >
      <div className="flex items-start gap-4">
        <span
          className={cn(
            'flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl',
            action.severity === 'blocking'
              ? 'bg-[#FBEBD3] text-[#8A5A12]'
              : action.severity === 'success'
                ? 'bg-white text-success'
                : 'bg-mint text-primary',
          )}
        >
          <Icon className="h-6 w-6" aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 id="next-action-title" className="text-xl font-bold text-ink sm:text-2xl">
            {localized(action.title)}
          </h2>
          <p className="mt-2 text-base leading-relaxed text-muted hc-muted">{localized(action.message)}</p>
          <Link
            to={action.route}
            className="mt-5 inline-flex min-h-14 w-full items-center justify-center gap-2 rounded-2xl bg-primary px-6 text-lg font-semibold text-white shadow-soft transition-colors hover:bg-deep sm:w-auto"
          >
            {localized(action.action_label)}
            <ArrowRight className="h-5 w-5" aria-hidden="true" />
          </Link>
        </div>
      </div>
      <p className="sr-only">{t('home.nextTitle')}</p>
    </section>
  )
}
