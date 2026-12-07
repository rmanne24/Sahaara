import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, Download, FileCheck2, Loader2, ShieldAlert } from 'lucide-react'
import { BackLink } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api, type ClaimPack as Pack } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

export default function ClaimPack() {
  const { t, lang, localized } = useI18n()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const [acknowledged, setAcknowledged] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]
  const claimQuery = useQuery({
    queryKey: ['claim', latest?.id],
    queryFn: () => api.claim(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const claim = claimQuery.data
  const packsQuery = useQuery({
    queryKey: ['packs', latest?.id],
    queryFn: () => api.packs(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const packs = packsQuery.data?.packs ?? []
  const activePack: Pack | undefined =
    packs.find((pack) => pack.id === selected) ?? packs[0]

  const previewBlob = useQuery({
    queryKey: ['pack-preview', activePack?.id],
    queryFn: () => api.fetchBlob(`${activePack!.preview_url}`),
    enabled: Boolean(activePack?.id),
    staleTime: Infinity,
  })

  useEffect(() => {
    if (!previewBlob.data) return
    const url = URL.createObjectURL(previewBlob.data)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [previewBlob.data])

  const generate = useMutation({
    mutationFn: () => api.createPack(claim!.id),
    onSuccess: (result) => {
      setSelected(result.pack.id)
      setAcknowledged(false)
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ['packs', claim?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claim', claim?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
      void queryClient.invalidateQueries({ queryKey: ['claim-activity', claim?.id] })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const download = async () => {
    if (!activePack) return
    try {
      const blob = await api.fetchBlob(activePack.download_url)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `Sahaara-${claim?.reference ?? 'claim'}-v${activePack.version}.pdf`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (downloadError) {
      setError((downloadError as Error).message)
    }
  }

  if (claimsQuery.isLoading || claimQuery.isLoading || packsQuery.isLoading) {
    return <LoadingBlock label={t('common.loading')} />
  }

  if (!claim) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/home">{t('nav.home')}</BackLink>
        <EmptyState icon={<FileCheck2 className="h-6 w-6" />} title={t('pack.noPack')} description={t('pack.subtitle')} />
      </div>
    )
  }

  const readiness = claim.readiness
  const blocking = readiness?.issues.filter((issue) => issue.severity === 'blocking') ?? []
  const canGenerate = blocking.length === 0 && acknowledged

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('pack.title')}</h1>
          <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('pack.subtitle')}</p>
        </div>
        <Badge tone="neutral">{claim.reference}</Badge>
      </header>

      <div className="flex items-start gap-3 rounded-2xl border border-[#F3DFC0] bg-[#FFFBF3] p-4">
        <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#8A5A12]" aria-hidden="true" />
        <div>
          <p className="text-sm font-bold text-[#8A5A12]">{t('pack.reviewTitle')}</p>
          <p className="mt-1 text-sm leading-relaxed text-[#8A5A12]/90">{t('pack.reviewNote')}</p>
        </div>
      </div>

      {error && <ErrorNotice message={error} />}

      {blocking.length > 0 ? (
        <section className="rounded-3xl border border-[#F3DFC0] bg-white p-6 shadow-soft">
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
            <AlertTriangle className="h-5 w-5 text-warning" aria-hidden="true" />
            {t('pack.blockedTitle')}
          </h2>
          <p className="mt-1 text-sm text-muted">{t('pack.blockedNote')}</p>
          <ul className="mt-3 space-y-2">
            {blocking.map((issue) => (
              <li key={issue.code} className="rounded-2xl bg-canvas px-4 py-3 text-sm">
                <p className="font-semibold text-ink">{localized(issue.message)}</p>
              </li>
            ))}
          </ul>
        </section>
      ) : (
        <section className="hc-card rounded-3xl border border-line bg-white p-6 shadow-soft">
          <h2 className="text-lg font-bold text-ink">{t('pack.reviewTitle')}</h2>
          <dl className="mt-3 grid gap-3 sm:grid-cols-3">
            <div className="rounded-2xl bg-canvas px-4 py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{t('pack.score')}</dt>
              <dd className="mt-1 text-2xl font-extrabold text-deep">{readiness?.score ?? 0}/100</dd>
            </div>
            <div className="rounded-2xl bg-canvas px-4 py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{t('pack.documents')}</dt>
              <dd className="mt-1 text-2xl font-extrabold text-deep">{claim.document_count}</dd>
            </div>
            <div className="rounded-2xl bg-canvas px-4 py-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-muted">{t('pack.conflicts')}</dt>
              <dd className="mt-1 text-2xl font-extrabold text-deep">
                {readiness?.conflicts.length ?? 0}
              </dd>
            </div>
          </dl>
          <label className="mt-4 flex items-start gap-3 rounded-2xl bg-mint/60 p-3">
            <input
              type="checkbox"
              checked={acknowledged}
              onChange={(event) => setAcknowledged(event.target.checked)}
              className="mt-0.5 h-4 w-4 accent-[#0F6B52]"
            />
            <span className="text-sm leading-relaxed text-deep">{t('pack.confirmCheck')}</span>
          </label>
          <Button
            className="mt-4 w-full sm:w-auto"
            size="lg"
            disabled={!canGenerate}
            loading={generate.isPending}
            onClick={() => generate.mutate()}
          >
            {generate.isPending ? t('pack.generating') : t('pack.generate')}
          </Button>
        </section>
      )}

      {activePack ? (
        <div className="grid gap-5 lg:grid-cols-[0.9fr_1.1fr]">
          <section className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-ink">
                {t('pack.version', { version: activePack.version })}
              </h2>
              <Badge tone="warning">{t('pack.draft')}</Badge>
            </div>
            <p className="mt-1 text-sm text-muted">
              {t('pack.generatedOn')} {formatDate(activePack.created_at, lang)}
            </p>

            <p className="mt-4 rounded-xl border border-[#F3DFC0] bg-[#FFFBF3] px-3 py-2 text-center text-[11px] font-extrabold uppercase tracking-wide text-[#8A5A12]">
              {t('pack.notSubmitted')}
            </p>

            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-muted">{t('pack.score')}</dt>
                <dd className="font-bold text-ink">{activePack.readiness_score}/100</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">{t('pack.documents')}</dt>
                <dd className="font-bold text-ink">{claim.document_count}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-muted">{t('pack.conflicts')}</dt>
                <dd className="font-bold text-ink">
                  {readiness?.conflicts.length ?? 0}
                </dd>
              </div>
            </dl>

            <Button className="mt-5 w-full" onClick={download}>
              <Download className="h-4 w-4" aria-hidden="true" />
              {t('pack.download')}
            </Button>
            <p className="mt-2 text-center text-xs text-muted">{t('pack.disclaimerNote')}</p>
          </section>

          <section className="rounded-3xl border border-line bg-white p-3 shadow-soft sm:p-4">
            <div className="flex items-center justify-between px-2 pb-2">
              <h2 className="text-lg font-bold text-ink">{t('pack.open')}</h2>
              {previewBlob.isLoading && <Loader2 className="h-4 w-4 animate-spin text-primary" />}
            </div>
            {previewUrl ? (
              <iframe src={previewUrl} title={t('pack.title')} className="h-[620px] w-full rounded-2xl border border-line" />
            ) : (
              <div className="flex h-[620px] items-center justify-center rounded-2xl bg-canvas text-sm text-muted">
                {previewBlob.isError ? t('doc.noPreview') : t('common.loading')}
              </div>
            )}
          </section>
        </div>
      ) : (
        <EmptyState
          icon={<FileCheck2 className="h-6 w-6" aria-hidden="true" />}
          title={t('pack.noPack')}
          description={t('pack.subtitle')}
        />
      )}

      {packs.length > 1 && (
        <section>
          <h2 className="mb-3 text-lg font-bold text-ink">{t('pack.history')}</h2>
          <ul className="space-y-2">
            {packs.map((pack) => (
              <li key={pack.id}>
                <button
                  type="button"
                  onClick={() => setSelected(pack.id)}
                  className={`flex w-full flex-wrap items-center justify-between gap-2 rounded-2xl border px-4 py-3 text-left ${
                    activePack?.id === pack.id ? 'border-primary bg-mint' : 'border-line bg-white hover:bg-cream'
                  }`}
                >
                  <span className="text-sm font-semibold text-ink">
                    {t('pack.version', { version: pack.version })}
                  </span>
                  <span className="text-xs text-muted">
                    {formatDate(pack.created_at, lang)} · {pack.readiness_score}/100
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
