import { Link } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, HeartHandshake, ShieldCheck, Sparkles } from 'lucide-react'
import { VoiceCard } from '@/components/VoiceCard'
import { ClaimProgress } from '@/components/ClaimProgress'
import { NextActionCard } from '@/components/NextActionCard'
import { QuickActions } from '@/components/QuickActions'
import { ClaimStatusBadge } from '@/components/StatusBadge'
import { Skeleton } from '@/components/ui/misc'
import { api, type Claim } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

export default function SeniorHome() {
  const { t, lang } = useI18n()
  const queryClient = useQueryClient()

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const claims = claimsQuery.data?.claims ?? []
  const latest = claims[0]

  const claimQuery = useQuery({
    queryKey: ['claim', latest?.id],
    queryFn: () => api.claim(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const claim: Claim | undefined = claimQuery.data
  const readiness = claim?.readiness
  const nextAction = claim?.next_action

  const refresh = (created?: Claim) => {
    void queryClient.invalidateQueries({ queryKey: ['claims'] })
    if (created) {
      void queryClient.invalidateQueries({ queryKey: ['claim', created.id] })
    } else if (latest) {
      void queryClient.invalidateQueries({ queryKey: ['claim', latest.id] })
    }
  }

  return (
    <div className="space-y-6">
      <header className="animate-rise">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-primary">
          {t('home.seniorModeNote')}
        </p>
        <h1 className="mt-2 text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
          {t('home.greeting')}
        </h1>
        <p className="mt-2 max-w-2xl text-lg leading-relaxed text-muted hc-muted">
          {t('home.subtitle')}
        </p>
        {claim && (
          <div className="mt-4 flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-line bg-white px-3 py-1 text-xs font-semibold text-muted">
              {t('home.claimRef', { ref: claim.reference })}
            </span>
            <ClaimStatusBadge status={claim.status} />
            {claim.hospital_name && (
              <span className="rounded-full border border-line bg-white px-3 py-1 text-xs font-semibold text-muted">
                {claim.hospital_name}
              </span>
            )}
          </div>
        )}
      </header>

      <VoiceCard
        onCreated={(created) => {
          refresh(created)
          window.scrollTo({ top: 0, behavior: 'smooth' })
        }}
      />

      {claimsQuery.isLoading && (
        <div className="space-y-4">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      )}

      {!claimsQuery.isLoading && !latest && (
        <section className="rounded-3xl border border-line bg-white p-6 text-center shadow-soft sm:p-8">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-mint text-primary">
            <Sparkles className="h-6 w-6" aria-hidden="true" />
          </span>
          <h2 className="mt-4 text-xl font-bold text-ink">{t('home.noClaimTitle')}</h2>
          <p className="mx-auto mt-2 max-w-lg text-base leading-relaxed text-muted hc-muted">
            {t('home.noClaimDesc')}
          </p>
          <Link
            to="/app/claim/create"
            className="mt-5 inline-flex min-h-12 items-center justify-center rounded-2xl bg-primary px-6 text-base font-semibold text-white hover:bg-deep"
          >
            {t('claim.title')}
          </Link>
        </section>
      )}

      {latest && claim && readiness && (
        <>
          <section
            aria-labelledby="progress-heading"
            className="hc-card rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 id="progress-heading" className="text-xl font-bold text-ink sm:text-2xl">
                  {t('home.progressTitle')}
                </h2>
                <p className="mt-1 text-base text-muted hc-muted">{t('home.progressSubtitle')}</p>
              </div>
              <Link
                to="/app/claim"
                className="inline-flex items-center gap-1 text-sm font-semibold text-primary hover:text-deep"
              >
                {t('home.viewClaim')}
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
            <div className="mt-6">
              <ClaimProgress stage={readiness.stage} stageLabel={readiness.stage_label} />
            </div>
            <div className="mt-6 grid gap-3 sm:grid-cols-3">
              <div className="rounded-2xl bg-canvas px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                  {t('docs.title')}
                </p>
                <p className="mt-1 text-lg font-bold text-deep">
                  {t('home.documentsCount', { count: claim.document_count })}
                </p>
              </div>
              <div className="rounded-2xl bg-canvas px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                  {t('claim.discharge')}
                </p>
                <p className="mt-1 text-lg font-bold text-deep">
                  {formatDate(claim.discharge_date, lang)}
                </p>
              </div>
              <div className="rounded-2xl bg-canvas px-4 py-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                  {t('family.title')}
                </p>
                <p className="mt-1 text-lg font-bold text-deep">
                  {claim.caregiver_count > 0
                    ? t('family.active')
                    : t('family.empty').split(' ')[0]}
                </p>
              </div>
            </div>
          </section>

          {nextAction && <NextActionCard action={nextAction} />}
        </>
      )}

      <section aria-labelledby="quick-heading">
        <h2 id="quick-heading" className="mb-3 text-sm font-bold uppercase tracking-[0.14em] text-muted">
          {t('home.quickDocuments')} · {t('home.quickAssistant')}
        </h2>
        <QuickActions />
      </section>

      <section className="rounded-3xl border border-[#cfe5da] bg-mint/70 p-6 sm:p-8">
        <div className="flex items-start gap-4">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-white text-primary">
            <HeartHandshake className="h-5 w-5" aria-hidden="true" />
          </span>
          <p className="text-base font-medium leading-relaxed text-deep sm:text-lg">
            {t('home.reassurance')}
          </p>
        </div>
      </section>

      <p className="flex items-start gap-2 pb-2 text-xs leading-relaxed text-muted">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
        {t('landing.disclaimer')}
      </p>

    </div>
  )
}
