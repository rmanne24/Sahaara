import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  Check,
  FileText,
  Pencil,
  ShieldCheck,
  X,
} from 'lucide-react'
import { ClaimProgress } from '@/components/ClaimProgress'
import { ClaimStatusBadge } from '@/components/StatusBadge'
import { BackLink } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Input, Label } from '@/components/ui/input'
import { Badge, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api, type Claim } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { cn, formatDate, formatMoney } from '@/lib/utils'

export default function ClaimOverview() {
  const { t, lang, localized } = useI18n()
  const queryClient = useQueryClient()
  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]
  const claimQuery = useQuery({
    queryKey: ['claim', latest?.id],
    queryFn: () => api.claim(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const claim = claimQuery.data

  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    if (!claim) return
    setDraft({
      claimant_name: claim.claimant_name ?? '',
      hospital_name: claim.hospital_name ?? '',
      admission_date: claim.admission_date ?? '',
      discharge_date: claim.discharge_date ?? '',
      bill_number: claim.bill_number ?? '',
      bill_amount: claim.bill_amount !== null ? String(claim.bill_amount) : '',
      policy_number: claim.policy_number ?? '',
      insurer_name: claim.insurer_name ?? '',
      diagnosis: claim.diagnosis ?? '',
      treatment_summary: claim.treatment_summary ?? '',
    })
  }, [claim])

  const save = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {}
      const original = claim as Claim
      for (const [key, value] of Object.entries(draft)) {
        const current =
          key === 'bill_amount'
            ? original.bill_amount !== null
              ? String(original.bill_amount)
              : ''
            : String((original as unknown as Record<string, unknown>)[key] ?? '')
        if (value === current) continue
        if (key === 'bill_amount') {
          if (value === '') continue
          payload[key] = Number(value)
        } else if (value === '') {
          continue
        } else {
          payload[key] = value
        }
      }
      if (Object.keys(payload).length === 0) return Promise.resolve(claim)
      return api.updateClaim(claim!.id, payload)
    },
    onSuccess: () => {
      setEditing(false)
      setSaved(true)
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ['claim', claim?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
      void queryClient.invalidateQueries({ queryKey: ['claim-activity', claim?.id] })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const confirmField = useMutation({
    mutationFn: ({ fieldId, correct }: { fieldId: string; correct: boolean }) =>
      api.confirmField(claim!.id, fieldId, { confirm: correct }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['claim', claim?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  if (claimsQuery.isLoading || claimQuery.isLoading) {
    return <LoadingBlock label={t('common.loading')} />
  }

  if (!claim) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/home">{t('nav.home')}</BackLink>
        <div className="rounded-3xl border border-line bg-white p-8 text-center">
          <p className="text-base text-muted">{t('claim.loadError')}</p>
          <Link
            to="/app/claim/create"
            className="mt-4 inline-flex rounded-2xl bg-primary px-5 py-3 text-sm font-semibold text-white"
          >
            {t('claim.title')}
          </Link>
        </div>
      </div>
    )
  }

  const readiness = claim.readiness
  const requiredFields = [
    ['claim.claimant', claim.claimant_name],
    ['claim.hospital', claim.hospital_name],
    ['claim.admission', claim.admission_date ? formatDate(claim.admission_date, lang) : null],
    ['claim.discharge', claim.discharge_date ? formatDate(claim.discharge_date, lang) : null],
    ['claim.policy', claim.policy_number],
    ['claim.insurer', claim.insurer_name],
    ['claim.billNumber', claim.bill_number],
    ['claim.billAmount', claim.bill_amount !== null ? formatMoney(claim.bill_amount, lang) : null],
    ['claim.diagnosis', claim.diagnosis],
  ] as const

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('claim.title')}</h1>
            <ClaimStatusBadge status={claim.status} />
          </div>
          <p className="mt-1 text-base text-muted hc-muted">{t('claim.subtitle')}</p>
          <p className="mt-2 text-sm font-semibold text-primary">
            {t('claim.reference')}: {claim.reference}
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/app/documents"
            className="inline-flex min-h-11 items-center gap-2 rounded-2xl border border-line bg-white px-4 text-sm font-semibold text-deep hover:bg-cream"
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            {t('claim.uploadAction')}
          </Link>
          <Link
            to="/app/claim-pack"
            className="inline-flex min-h-11 items-center gap-2 rounded-2xl bg-primary px-4 text-sm font-semibold text-white hover:bg-deep"
          >
            {t('claim.packAction')}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
      </header>

      {error && <ErrorNotice message={error} />}
      {saved && (
        <p role="status" className="rounded-2xl bg-mint px-4 py-3 text-sm font-semibold text-success">
          {t('claim.saved')}
        </p>
      )}

      {readiness && (
        <section className="hc-card rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-bold text-ink">{t('claim.scoreTitle')}</h2>
              <p className="mt-1 max-w-xl text-sm leading-relaxed text-muted hc-muted">
                {t('claim.scoreDesc')}
              </p>
            </div>
            <div className="text-right">
              <p className="text-4xl font-extrabold text-deep">{readiness.score}</p>
              <p className="text-xs font-semibold uppercase tracking-wide text-muted">/ 100</p>
            </div>
          </div>

          <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-line" role="presentation">
            <div
              className={cn(
                'h-full rounded-full transition-all',
                readiness.score >= 90 ? 'bg-success' : readiness.score >= 60 ? 'bg-warning' : 'bg-primary',
              )}
              style={{ width: `${readiness.score}%` }}
            />
          </div>
          <p className="mt-2 text-sm font-semibold text-primary">
            {t(`claim.scoreBand.${readiness.band}`)}
          </p>

          <div className="mt-5">
            <ClaimProgress stage={readiness.stage} stageLabel={readiness.stage_label} />
          </div>

          <ul className="mt-6 grid gap-2 sm:grid-cols-2">
            {readiness.checks.map((check) => (
              <li
                key={check.id}
                className="flex items-start gap-2.5 rounded-2xl border border-line bg-canvas px-3.5 py-3"
              >
                <span
                  className={cn(
                    'mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-white',
                    check.status === 'passed' ? 'bg-success' : check.status === 'attention' ? 'bg-warning' : 'bg-danger',
                  )}
                >
                  {check.status === 'passed' ? (
                    <Check className="h-3 w-3" aria-hidden="true" />
                  ) : (
                    <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                  )}
                </span>
                <div>
                  <p className="text-sm font-semibold text-ink">{localized(check.label)}</p>
                  <p className="text-xs text-muted">{localized(check.detail)}</p>
                </div>
              </li>
            ))}
          </ul>
          {readiness.penalty > 0 && (
            <p className="mt-3 text-xs text-muted">
              {t('pack.blockedNote')} (−{readiness.penalty})
            </p>
          )}
        </section>
      )}

      <section className="hc-card rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-xl font-bold text-ink">{t('claim.title')}</h2>
          <Button variant="ghost" size="sm" onClick={() => setEditing((value) => !value)}>
            <Pencil className="h-4 w-4" aria-hidden="true" />
            {editing ? t('common.cancel') : t('claim.edit')}
          </Button>
        </div>

        {!editing ? (
          <dl className="mt-4 grid gap-4 sm:grid-cols-2">
            {requiredFields.map(([key, value]) => (
              <div key={key} className="rounded-2xl bg-canvas px-4 py-3">
                <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{t(key)}</dt>
                <dd className="mt-1 text-base font-semibold text-ink">{value || t('common.notAvailable')}</dd>
              </div>
            ))}
            <div className="rounded-2xl bg-canvas px-4 py-3 sm:col-span-2">
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{t('claim.treatment')}</dt>
              <dd className="mt-1 text-sm leading-relaxed text-ink">
                {claim.treatment_summary || t('common.notAvailable')}
              </dd>
            </div>
          </dl>
        ) : (
          <form
            className="mt-4 grid gap-4 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault()
              save.mutate()
            }}
          >
            {[
              ['claimant_name', 'claim.claimant', 'text'],
              ['hospital_name', 'claim.hospital', 'text'],
              ['admission_date', 'claim.admission', 'date'],
              ['discharge_date', 'claim.discharge', 'date'],
              ['bill_number', 'claim.billNumber', 'text'],
              ['bill_amount', 'claim.billAmount', 'number'],
              ['policy_number', 'claim.policy', 'text'],
              ['insurer_name', 'claim.insurer', 'text'],
              ['diagnosis', 'claim.diagnosis', 'text'],
            ].map(([field, label, type]) => (
              <div key={field}>
                <Label htmlFor={field}>{t(label)}</Label>
                <Input
                  id={field}
                  type={type}
                  value={draft[field] ?? ''}
                  onChange={(event) => setDraft((current) => ({ ...current, [field]: event.target.value }))}
                />
              </div>
            ))}
            <div className="sm:col-span-2">
              <Label htmlFor="treatment_summary">{t('claim.treatment')}</Label>
              <Input
                id="treatment_summary"
                value={draft.treatment_summary ?? ''}
                onChange={(event) =>
                  setDraft((current) => ({ ...current, treatment_summary: event.target.value }))
                }
              />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" loading={save.isPending} size="lg" className="w-full sm:w-auto">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                {t('claim.save')}
              </Button>
            </div>
          </form>
        )}
      </section>

      {readiness && readiness.conflicts.length > 0 && (
        <section className="rounded-3xl border border-[#F3DFC0] bg-[#FFFBF3] p-6 sm:p-8">
          <h2 className="flex items-center gap-2 text-xl font-bold text-ink">
            <AlertTriangle className="h-5 w-5 text-warning" aria-hidden="true" />
            {t('claim.conflictsTitle')}
          </h2>
          <p className="mt-1 text-sm text-muted hc-muted">{t('claim.confirmNote')}</p>
          <ul className="mt-4 space-y-3">
            {readiness.conflicts.map((conflict) => (
              <li key={conflict.field} className="rounded-2xl border border-[#F3DFC0] bg-white p-4">
                <p className="text-sm font-bold text-ink">
                  {t(`claim.${conflict.field === 'bill_amount' ? 'billAmount' : conflict.field === 'admission_date' ? 'admission' : 'discharge'}`)}
                </p>
                <ul className="mt-2 space-y-1 text-sm text-muted">
                  {conflict.sources.map((source) => (
                    <li key={`${source.document_id}-${source.value}`}>
                      <span className="font-semibold text-ink">{source.value}</span> — {source.document_name}
                    </li>
                  ))}
                </ul>
                <div className="mt-3 flex flex-wrap gap-2">
                  {[...new Set(conflict.sources.map((source) => source.value))].map((value) => (
                    <Button
                      key={value}
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        const payload: Record<string, unknown> =
                          conflict.field === 'bill_amount' ? { bill_amount: Number(value) } : { [conflict.field]: value }
                        api
                          .updateClaim(claim.id, payload)
                          .then(() => {
                            void queryClient.invalidateQueries({ queryKey: ['claim', claim.id] })
                            void queryClient.invalidateQueries({ queryKey: ['claims'] })
                          })
                          .catch((mutationError: Error) => setError(mutationError.message))
                      }}
                    >
                      <BadgeCheck className="h-4 w-4" aria-hidden="true" />
                      {value}
                    </Button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="hc-card rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
        <h2 className="text-xl font-bold text-ink">{t('claim.fieldsTitle')}</h2>
        {claim.fields && claim.fields.length > 0 ? (
          <ul className="mt-4 space-y-3">
            {claim.fields.map((field) => (
              <li key={field.id} className="rounded-2xl border border-line bg-canvas p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      {field.field_name.replaceAll('_', ' ')}
                    </p>
                    <p className="mt-0.5 truncate text-base font-bold text-ink">{field.value}</p>
                    <p className="mt-1 text-xs text-muted">
                      {t('claim.fieldSource', {
                        doc: field.document_name ?? '',
                        page: field.source_page,
                      })}{' '}
                      · {t('claim.fieldConfidence')} {Math.round(field.confidence * 100)}%
                    </p>
                  </div>
                  <Badge
                    tone={
                      field.status === 'confirmed'
                        ? 'success'
                        : field.status === 'needs_verification'
                          ? 'warning'
                          : 'neutral'
                    }
                  >
                    {field.status === 'confirmed' ? t('claim.confirmed') : t('claim.needsCheck')}
                  </Badge>
                </div>
                {field.status !== 'confirmed' && (
                  <div className="mt-3 flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => confirmField.mutate({ fieldId: field.id, correct: true })}
                    >
                      <Check className="h-4 w-4" aria-hidden="true" />
                      {t('claim.confirmField')}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => confirmField.mutate({ fieldId: field.id, correct: false })}
                    >
                      <X className="h-4 w-4" aria-hidden="true" />
                      {t('claim.rejectField')}
                    </Button>
                  </div>
                )}
                {field.source_quote && (
                  <blockquote className="mt-3 border-l-2 border-[#cfe5da] pl-3 text-xs italic text-muted">
                    “{field.source_quote}”
                  </blockquote>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-base text-muted">{t('claim.noFields')}</p>
        )}
      </section>
    </div>
  )
}
