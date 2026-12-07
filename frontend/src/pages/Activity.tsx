import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Bot,
  FileText,
  HeartHandshake,
  MessageCircleQuestion,
  Package,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react'
import { BackLink } from '@/components/AppShell'
import { EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api, type ActivityEvent } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { cn, formatDateTime } from '@/lib/utils'

const ICONS: Record<string, typeof FileText> = {
  claim_created: Sparkles,
  voice_intake: User,
  document_uploaded: FileText,
  document_replaced: RefreshCw,
  document_deleted: FileText,
  document_processed: FileText,
  document_unreadable: ShieldCheck,
  fields_extracted: FileText,
  field_confirmed: ShieldCheck,
  claim_updated: FileText,
  policy_question: MessageCircleQuestion,
  readiness_updated: RefreshCw,
  claim_pack_generated: Package,
  caregiver_invited: HeartHandshake,
  caregiver_approved: HeartHandshake,
  permissions_updated: ShieldCheck,
  access_revoked: ShieldCheck,
  system: Bot,
}

const FILTERS = ['all', 'senior', 'caregiver', 'ai'] as const

export default function Activity() {
  const { t, lang } = useI18n()
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>('all')

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]
  const activityQuery = useQuery({
    queryKey: ['claim-activity', latest?.id],
    queryFn: () => api.activity(latest!.id),
    enabled: Boolean(latest?.id),
  })

  if (claimsQuery.isLoading || activityQuery.isLoading) {
    return <LoadingBlock label={t('common.loading')} />
  }

  const events = activityQuery.data?.events ?? []
  const visible =
    filter === 'all'
      ? events
      : filter === 'ai'
        ? events.filter((event) => event.actor_type === 'ai' || event.actor_type === 'system')
        : events.filter((event) => event.actor_type === filter)

  const labelFor = (event: ActivityEvent) => {
    if (event.message_key) {
      const translated = t(event.message_key)
      if (translated !== event.message_key && !translated.includes('{')) return translated
    }
    return event.message
  }

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('activity.title')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('activity.subtitle')}</p>
      </header>

      <div className="flex flex-wrap gap-2" role="group" aria-label={t('activity.title')}>
        {FILTERS.map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setFilter(value)}
            aria-pressed={filter === value}
            className={cn(
              'rounded-full border px-3.5 py-1.5 text-sm font-semibold transition-colors',
              filter === value
                ? 'border-primary bg-primary text-white'
                : 'border-line bg-white text-deep hover:bg-mint',
            )}
          >
            {value === 'all'
              ? t('common.view')
              : value === 'senior'
                ? t('activity.bySenior')
                : value === 'caregiver'
                  ? t('activity.byCaregiver')
                  : t('activity.byAi')}
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <EmptyState
          icon={<RefreshCw className="h-6 w-6" aria-hidden="true" />}
          title={t('activity.empty')}
          description={t('activity.subtitle')}
        />
      ) : (
        <ol className="relative space-y-3 border-l border-line pl-5">
          {visible.map((event) => {
            const Icon = ICONS[event.event_type] ?? FileText
            return (
              <li key={event.id} className="relative">
                <span className="absolute -left-[33px] flex h-6 w-6 items-center justify-center rounded-full border border-line bg-white text-primary">
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                <div className="rounded-2xl border border-line bg-white px-4 py-3 shadow-soft">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="text-sm font-semibold text-ink">{labelFor(event)}</p>
                    <time className="text-xs text-muted" dateTime={event.created_at}>
                      {formatDateTime(event.created_at, lang)}
                    </time>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {event.actor_name} ·{' '}
                    {event.actor_type === 'caregiver'
                      ? t('activity.byCaregiver')
                      : event.actor_type === 'ai' || event.actor_type === 'system'
                        ? t('activity.byAi')
                        : t('activity.bySenior')}
                  </p>
                </div>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}
