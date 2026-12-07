import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowRight, ShieldCheck } from 'lucide-react'
import { ClaimProgress } from '@/components/ClaimProgress'
import { ClaimStatusBadge } from '@/components/StatusBadge'
import { Badge, EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

export default function CaregiverOverview() {
  const { t, lang, localized } = useI18n()
  const { user } = useAuth()
  const overviewQuery = useQuery({ queryKey: ['caregiver-overview'], queryFn: api.caregiverOverview })

  if (overviewQuery.isLoading) return <LoadingBlock label={t('common.loading')} />

  if (overviewQuery.isError) {
    return (
      <EmptyState
        icon={<ShieldCheck className="h-6 w-6" />}
        title={t('cg.noAccess')}
        description={t('cg.noAccessDesc')}
      />
    )
  }

  const data = overviewQuery.data
  const claims = data?.claims ?? []
  const pending = data?.pending_invitations ?? []
  const documents = claims.reduce((total, item) => total + item.claim.document_count, 0)

  return (
    <div className="space-y-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-primary">
          {t('nav.caregiverMode')}
        </p>
        <h1 className="mt-2 text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
          {t('cg.title')}
        </h1>
        <p className="mt-2 max-w-2xl text-base text-muted hc-muted">{t('cg.subtitle')}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Badge tone="info">{user?.full_name}</Badge>
          <Badge tone="neutral">{t('cg.helper')}</Badge>
        </div>
      </header>

      <div className="grid gap-3 sm:grid-cols-3">
        {[
          { label: t('cg.assistedClaims'), value: claims.length },
          { label: t('cg.documentsShared'), value: documents },
          { label: t('cg.awaiting'), value: pending.length },
        ].map((stat) => (
          <div key={stat.label} className="rounded-2xl border border-line bg-white px-5 py-4 shadow-soft">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">{stat.label}</p>
            <p className="mt-1 text-3xl font-extrabold text-deep">{stat.value}</p>
          </div>
        ))}
      </div>

      {claims.length === 0 ? (
        <EmptyState
          icon={<ShieldCheck className="h-6 w-6" />}
          title={t('cg.noAccess')}
          description={t('cg.noAccessDesc')}
        />
      ) : (
        <section aria-labelledby="assisted-claims" className="space-y-3">
          <h2 id="assisted-claims" className="text-lg font-bold text-ink">
            {t('cg.assistedClaims')}
          </h2>
          {claims.map(({ claim, permissions, senior_name }) => (
            <article
              key={claim.id}
              className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    {t('cg.claimProgress')}
                  </p>
                  <h3 className="mt-1 text-xl font-bold text-ink">{claim.reference}</h3>
                  <p className="text-sm text-muted">
                    {senior_name} · {claim.hospital_name ?? '—'}
                  </p>
                </div>
                <ClaimStatusBadge status={claim.status} />
              </div>

              {claim.readiness && (
                <>
                  <div className="mt-4">
                    <ClaimProgress
                      stage={claim.readiness.stage}
                      stageLabel={claim.readiness.stage_label}
                      compact
                    />
                  </div>
                  <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
                    <span className="font-bold text-deep">{claim.readiness.score}/100</span>
                    <span className="text-muted">
                      {t('claim.discharge')}: {formatDate(claim.discharge_date, lang)}
                    </span>
                    <span className="text-muted">
                      {t('pack.documents')}: {claim.document_count}
                    </span>
                  </div>
                  {claim.next_action && (
                    <div className="mt-4 rounded-2xl bg-canvas px-4 py-3">
                      <p className="text-xs font-bold uppercase tracking-wide text-primary">
                        {t('cg.nextAction')}
                      </p>
                      <p className="mt-1 text-sm font-semibold text-ink">
                        {localized(claim.next_action.title)}
                      </p>
                      <p className="text-xs text-muted">{localized(claim.next_action.message)}</p>
                    </div>
                  )}
                </>
              )}

              <div className="mt-4 flex flex-wrap gap-2">
                <Link
                  to={`/caregiver/claims/${claim.id}`}
                  className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-deep"
                >
                  {t('cg.openClaim')}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                {permissions.includes('view_documents') && (
                  <Link
                    to="/caregiver/documents"
                    className="inline-flex min-h-10 items-center rounded-xl border border-line bg-white px-4 text-sm font-semibold text-deep hover:bg-cream"
                  >
                    {t('nav.documents')}
                  </Link>
                )}
                <Link
                  to="/caregiver/permissions"
                  className="inline-flex min-h-10 items-center rounded-xl border border-line bg-white px-4 text-sm font-semibold text-deep hover:bg-cream"
                >
                  {t('cg.yourPermissions')}
                </Link>
              </div>
            </article>
          ))}
        </section>
      )}

      {pending.length > 0 && (
        <section className="rounded-3xl border border-[#F3DFC0] bg-[#FFFBF3] p-5 sm:p-6">
          <h2 className="text-lg font-bold text-ink">{t('cg.awaiting')}</h2>
          <ul className="mt-3 space-y-2">
            {pending.map((invite) => (
              <li key={invite.id} className="rounded-2xl bg-white px-4 py-3 text-sm">
                <p className="font-semibold text-ink">{invite.invited_name}</p>
                <p className="text-xs text-muted">{invite.invited_email} · {t('family.pending')}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="rounded-3xl border border-[#cfe5da] bg-mint/60 p-5 sm:p-6">
        <p className="flex items-start gap-2 text-sm leading-relaxed text-deep">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {t('cg.permissionsNote')}
        </p>
      </section>
    </div>
  )
}
