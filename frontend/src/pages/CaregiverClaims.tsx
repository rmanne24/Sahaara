import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, ClipboardList, ShieldCheck } from 'lucide-react'
import { ClaimStatusBadge } from '@/components/StatusBadge'
import { Badge, EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

const STATUS_TONE = {
  draft: 'neutral',
  in_progress: 'info',
  ready_for_review: 'success',
  pack_generated: 'warning',
} as const

export default function CaregiverClaims() {
  const { t, lang, localized } = useI18n()
  const overviewQuery = useQuery({ queryKey: ['caregiver-overview'], queryFn: api.caregiverOverview })

  if (overviewQuery.isLoading) return <LoadingBlock label={t('common.loading')} />
  const claims = overviewQuery.data?.claims ?? []

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('nav.assistedClaims')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('cg.subtitle')}</p>
      </header>

      {claims.length === 0 ? (
        <EmptyState
          icon={<ClipboardList className="h-6 w-6" />}
          title={t('cg.noAccess')}
          description={t('cg.noAccessDesc')}
        />
      ) : (
        <ul className="space-y-3">
          {claims.map(({ claim, senior_name, permissions }) => (
            <li key={claim.id} className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold text-ink">{claim.reference}</h2>
                  <p className="text-sm text-muted">
                    {senior_name} · {claim.hospital_name ?? '—'} · {claim.insurer_name ?? '—'}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {t('claim.admission')} {formatDate(claim.admission_date, lang)} · {t('claim.discharge')}{' '}
                    {formatDate(claim.discharge_date, lang)}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-2">
                  <ClaimStatusBadge status={claim.status} />
                  <Badge tone={STATUS_TONE[claim.status]}>
                    {claim.readiness ? `${claim.readiness.score}/100` : '—'}
                  </Badge>
                </div>
              </div>

              {claim.next_action && (
                <div className="mt-3 rounded-2xl bg-canvas px-4 py-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-primary">{t('cg.nextAction')}</p>
                  <p className="mt-1 text-sm font-semibold text-ink">{localized(claim.next_action.title)}</p>
                </div>
              )}

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs text-muted">
                  {permissions.length} {t('cg.yourPermissions')}
                </p>
                <Link
                  to={`/caregiver/claims/${claim.id}`}
                  className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-deep"
                >
                  {t('cg.openClaim')}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </li>
          ))}
        </ul>
      )}

      <p className="flex items-start gap-2 text-xs leading-relaxed text-muted">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
        {t('cg.permissionsNote')}
      </p>
    </div>
  )
}
