import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity as ActivityIcon, ShieldAlert } from 'lucide-react'
import { EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDateTime } from '@/lib/utils'

export default function CaregiverActivity() {
  const { t, lang } = useI18n()
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const overviewQuery = useQuery({ queryKey: ['caregiver-overview'], queryFn: api.caregiverOverview })
  const claims = overviewQuery.data?.claims ?? []
  const active = claims.find((item) => item.claim.id === selectedId) ?? claims[0]

  const activityQuery = useQuery({
    queryKey: ['claim-activity', active?.claim.id],
    queryFn: () => api.activity(active!.claim.id),
    enabled: Boolean(active?.claim.id),
  })

  if (overviewQuery.isLoading) return <LoadingBlock label={t('common.loading')} />

  if (!active) {
    return (
      <EmptyState
        icon={<ShieldAlert className="h-6 w-6" />}
        title={t('cg.noAccess')}
        description={t('cg.noAccessDesc')}
      />
    )
  }

  const events = activityQuery.data?.events ?? []

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('activity.title')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('cg.subtitle')}</p>
      </header>

      {claims.length > 1 && (
        <div className="max-w-md">
          <label htmlFor="activity-claim" className="text-sm font-semibold text-ink">
            {t('nav.assistedClaims')}
          </label>
          <select
            id="activity-claim"
            value={active.claim.id}
            onChange={(event) => setSelectedId(event.target.value)}
            className="mt-1 w-full rounded-xl border border-line bg-white px-3 py-2 text-base"
          >
            {claims.map((item) => (
              <option key={item.claim.id} value={item.claim.id}>
                {item.claim.reference} — {item.senior_name}
              </option>
            ))}
          </select>
        </div>
      )}

      {activityQuery.isLoading ? (
        <LoadingBlock label={t('common.loading')} />
      ) : events.length === 0 ? (
        <EmptyState
          icon={<ActivityIcon className="h-6 w-6" />}
          title={t('activity.empty')}
          description={t('activity.subtitle')}
        />
      ) : (
        <ol className="space-y-2">
          {events.map((event) => (
            <li key={event.id} className="rounded-2xl border border-line bg-white px-4 py-3 shadow-soft">
              <p className="text-sm font-medium text-ink">{event.message}</p>
              <p className="mt-1 text-xs text-muted">
                {event.actor_name} ·{' '}
                {event.actor_type === 'caregiver'
                  ? t('activity.byCaregiver')
                  : event.actor_type === 'ai' || event.actor_type === 'system'
                    ? t('activity.byAi')
                    : t('activity.bySenior')}{' '}
                · {formatDateTime(event.created_at, lang)}
              </p>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
