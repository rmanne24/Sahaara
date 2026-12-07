import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Download, FileText, ShieldAlert } from 'lucide-react'
import { ClaimProgress } from '@/components/ClaimProgress'
import { ClaimStatusBadge } from '@/components/StatusBadge'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate, formatDateTime, formatMoney } from '@/lib/utils'

export default function CaregiverClaim() {
  const { id } = useParams<{ id: string }>()
  const { t, lang, localized } = useI18n()

  const claimQuery = useQuery({
    queryKey: ['claim', id],
    queryFn: () => api.claim(id!),
    enabled: Boolean(id),
    retry: false,
  })
  const activityQuery = useQuery({
    queryKey: ['claim-activity', id],
    queryFn: () => api.activity(id!),
    enabled: Boolean(id) && !claimQuery.isError,
    retry: false,
  })

  if (claimQuery.isLoading) return <LoadingBlock label={t('common.loading')} />

  if (claimQuery.isError) {
    return (
      <div className="space-y-4">
        <Link to="/caregiver/overview" className="inline-flex items-center gap-1 text-sm font-semibold text-primary">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          {t('nav.overview')}
        </Link>
        <EmptyState
          icon={<ShieldAlert className="h-6 w-6" />}
          title={t('cg.noAccess')}
          description={t('cg.noAccessDesc')}
        />
      </div>
    )
  }

  const claim = claimQuery.data!
  const permissions = claim.access?.permissions ?? []
  const canSeeDocuments = permissions.includes('view_documents')
  const documents = claim.documents ?? []
  const events = activityQuery.data?.events ?? []

  const openDocument = async (documentId: string) => {
    try {
      const blob = await api.fetchBlob(`/api/documents/${documentId}/file?inline=true`)
      const url = URL.createObjectURL(blob)
      window.open(url, '_blank', 'noopener,noreferrer')
      setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch {
      /* handled by the empty preview message */
    }
  }

  return (
    <div className="space-y-5">
      <Link
        to="/caregiver/overview"
        className="inline-flex items-center gap-1 text-sm font-semibold text-primary hover:text-deep"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        {t('nav.overview')}
      </Link>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-3xl font-extrabold tracking-tight text-deep">{claim.reference}</h1>
            <ClaimStatusBadge status={claim.status} />
          </div>
          <p className="mt-1 text-base text-muted hc-muted">
            {claim.senior_name} · {claim.hospital_name ?? '—'}
          </p>
        </div>
        <Link
          to="/caregiver/permissions"
          className="inline-flex min-h-10 items-center rounded-xl border border-line bg-white px-4 text-sm font-semibold text-deep hover:bg-cream"
        >
          {t('cg.yourPermissions')}
        </Link>
      </header>

      {!permissions.includes('update_claim_information') && (
        <p className="rounded-2xl border border-line bg-cream px-4 py-3 text-sm text-muted">
          {t('cg.permissionsNote')}
        </p>
      )}

      {!canSeeDocuments && (
        <ErrorNotice message={t('cg.noAccessDesc')} />
      )}

      <div className="grid gap-5 lg:grid-cols-[1.05fr_0.95fr]">
        <section className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
          <h2 className="text-lg font-bold text-ink">{t('cg.claimProgress')}</h2>
          {claim.readiness && (
            <>
              <div className="mt-3 flex items-end justify-between gap-3">
                <ClaimProgress stage={claim.readiness.stage} stageLabel={claim.readiness.stage_label} />
                <p className="text-2xl font-extrabold text-deep">{claim.readiness.score}</p>
              </div>
              <p className="mt-2 text-sm font-semibold text-primary">
                {t(`claim.scoreBand.${claim.readiness.band}`)}
              </p>
              <ul className="mt-4 space-y-2">
                {claim.readiness.checks.map((check) => (
                  <li key={check.id} className="flex items-center justify-between gap-3 rounded-2xl bg-canvas px-3.5 py-2.5">
                    <span className="text-sm text-ink">{localized(check.label)}</span>
                    <Badge tone={check.status === 'passed' ? 'success' : check.status === 'attention' ? 'warning' : 'danger'}>
                      {check.earned}/{check.weight}
                    </Badge>
                  </li>
                ))}
              </ul>
            </>
          )}

          {claim.next_action && (
            <div className="mt-4 rounded-2xl border border-[#cfe5da] bg-mint/60 p-4">
              <p className="text-xs font-bold uppercase tracking-wide text-primary">{t('cg.nextAction')}</p>
              <p className="mt-1 text-sm font-bold text-deep">{localized(claim.next_action.title)}</p>
              <p className="text-sm text-deep/80">{localized(claim.next_action.message)}</p>
              <p className="mt-1 text-xs text-deep/70">{localized(claim.next_action.action_label)}</p>
            </div>
          )}
        </section>

        <section className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
          <h2 className="text-lg font-bold text-ink">{t('claim.title')}</h2>
          <dl className="mt-3 space-y-2.5 text-sm">
            {[
              [t('claim.claimant'), claim.claimant_name],
              [t('claim.policy'), claim.policy_number],
              [t('claim.insurer'), claim.insurer_name],
              [t('claim.admission'), claim.admission_date ? formatDate(claim.admission_date, lang) : null],
              [t('claim.discharge'), claim.discharge_date ? formatDate(claim.discharge_date, lang) : null],
              [t('claim.billNumber'), claim.bill_number],
              [t('claim.billAmount'), claim.bill_amount !== null ? formatMoney(claim.bill_amount, lang) : null],
              [t('claim.diagnosis'), claim.diagnosis],
            ].map(([label, value]) => (
              <div key={label as string} className="flex items-start justify-between gap-4 border-b border-line/70 pb-2 last:border-0">
                <dt className="text-muted">{label}</dt>
                <dd className="text-right font-semibold text-ink">{value || t('common.notAvailable')}</dd>
              </div>
            ))}
          </dl>
        </section>
      </div>

      <section className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
        <h2 className="text-lg font-bold text-ink">{t('nav.documents')}</h2>
        {!canSeeDocuments ? (
          <p className="mt-3 rounded-2xl bg-canvas px-4 py-3 text-sm text-muted">{t('cg.noAccessDesc')}</p>
        ) : documents.length === 0 ? (
          <p className="mt-3 text-sm text-muted">{t('docs.empty')}</p>
        ) : (
          <ul className="mt-3 space-y-2">
            {documents.map((document) => (
              <li key={document.id} className="flex flex-wrap items-center justify-between gap-2 rounded-2xl bg-canvas px-4 py-3">
                <div className="flex min-w-0 items-center gap-3">
                  <FileText className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-ink">{document.original_filename}</p>
                    <p className="text-xs text-muted">
                      {t(`docs.type.${document.doc_type}`)} · {formatDate(document.created_at, lang)}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => openDocument(document.id)}
                  className="inline-flex min-h-9 items-center gap-1.5 rounded-xl border border-line bg-white px-3 text-xs font-semibold text-deep hover:bg-cream"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  {t('common.view')}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
        <h2 className="text-lg font-bold text-ink">{t('activity.title')}</h2>
        {events.length === 0 ? (
          <p className="mt-3 text-sm text-muted">{t('activity.empty')}</p>
        ) : (
          <ol className="mt-3 space-y-2">
            {events.slice(0, 8).map((event) => (
              <li key={event.id} className="rounded-2xl bg-canvas px-4 py-3">
                <p className="text-sm text-ink">{event.message}</p>
                <p className="mt-1 text-xs text-muted">
                  {event.actor_name} · {formatDateTime(event.created_at, lang)}
                </p>
              </li>
            ))}
          </ol>
        )}
      </section>

      {claim.treatment_summary && (
        <section className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
          <h2 className="text-lg font-bold text-ink">{t('claim.treatment')}</h2>
          <p className="mt-2 text-sm leading-relaxed text-muted">{claim.treatment_summary}</p>
        </section>
      )}

      <p className="text-xs text-muted">
        {localized({
          en: 'DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER',
          te: 'డ్రాఫ్ట్ — మానవ సమీక్ష కోసం — బీమా సంస్థకు సమర్పించబడలేదు',
          hi: 'ड्राफ़्ट — मानव समीक्षा के लिए — बीमाकर्ता को प्रस्तुत नहीं',
        })}
      </p>
    </div>
  )
}
