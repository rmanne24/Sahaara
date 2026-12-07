import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, Check, FileText, Plus, Trash2 } from 'lucide-react'
import { DocumentUploader } from '@/components/DocumentUploader'
import { DocumentStatusBadge } from '@/components/StatusBadge'
import { BackLink } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Badge, Dialog, EmptyState, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

export default function Documents() {
  const { t, lang, localized } = useI18n()
  const [params, setParams] = useSearchParams()
  const queryClient = useQueryClient()
  const [deleting, setDeleting] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]
  const claimQuery = useQuery({
    queryKey: ['claim', latest?.id],
    queryFn: () => api.claim(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const claim = claimQuery.data

  const deleteDocument = useMutation({
    mutationFn: (id: string) => api.deleteDocument(id),
    onSuccess: () => {
      setDeleting(null)
      void queryClient.invalidateQueries({ queryKey: ['claim', claim?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
    },
    onError: (mutationError: Error) => {
      setDeleting(null)
      setError(mutationError.message)
    },
  })

  if (claimsQuery.isLoading || claimQuery.isLoading) {
    return <LoadingBlock label={t('common.loading')} />
  }

  if (!claim) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/home">{t('nav.home')}</BackLink>
        <EmptyState
          icon={<FileText className="h-6 w-6" aria-hidden="true" />}
          title={t('docs.empty')}
          description={t('docs.emptyDesc')}
          action={
            <Link
              to="/app/claim/create"
              className="inline-flex rounded-2xl bg-primary px-5 py-3 text-sm font-semibold text-white"
            >
              {t('claim.title')}
            </Link>
          }
        />
      </div>
    )
  }

  const uploadType = params.get('upload') ?? 'other'
  const replaceId = params.get('replace') ?? undefined
  const documents = claim.documents ?? []
  const required = claim.readiness?.required_documents ?? []
  const recommended = claim.readiness?.recommended_documents ?? []

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('docs.title')}</h1>
          <p className="mt-1 text-base text-muted hc-muted">{t('docs.subtitle')}</p>
        </div>
        <Badge tone="neutral">{claim.reference}</Badge>
      </header>

      {error && <ErrorNotice message={error} />}

      <section aria-labelledby="checklist" className="rounded-3xl border border-line bg-white p-5 sm:p-6">
        <h2 id="checklist" className="text-base font-bold text-ink">
          {t('docs.required')}
        </h2>
        <ul className="mt-3 grid gap-2 sm:grid-cols-2">
          {[...required, ...recommended].map((item) => (
            <li
              key={`${item.doc_type}-${item.received}`}
              className="flex items-center justify-between gap-2 rounded-2xl bg-canvas px-3 py-2.5"
            >
              <span className="flex items-center gap-2 text-sm font-medium text-ink">
                <span
                  className={`flex h-5 w-5 items-center justify-center rounded-full ${
                    item.received ? 'bg-success text-white' : 'border border-line bg-white text-muted'
                  }`}
                >
                  {item.received ? (
                    <Check className="h-3 w-3" aria-hidden="true" />
                  ) : (
                    <Plus className="h-3 w-3" aria-hidden="true" />
                  )}
                </span>
                {localized(item.label)}
              </span>
              <span className="text-xs font-semibold text-muted">
                {item.received ? t('common.done') : t('docs.needed')}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <DocumentUploader
        claimId={claim.id}
        defaultType={uploadType}
        replaceDocumentId={replaceId}
        onUploaded={() => {
          setParams({}, { replace: true })
          void queryClient.invalidateQueries({ queryKey: ['claim', claim.id] })
        }}
      />

      <section aria-labelledby="doc-list">
        <h2 id="doc-list" className="mb-3 text-base font-bold text-ink">
          {t('docs.title')} · {documents.length}
        </h2>

        {documents.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" aria-hidden="true" />}
            title={t('docs.empty')}
            description={t('docs.emptyDesc')}
          />
        ) : (
          <ul className="space-y-3">
            {documents.map((document) => (
              <li
                key={document.id}
                className="hc-card rounded-3xl border border-line bg-white p-4 shadow-soft sm:p-5"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 items-start gap-3">
                    <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-mint text-primary">
                      <FileText className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-base font-bold text-ink">
                        {t(`docs.type.${document.doc_type}`)}
                      </p>
                      <p className="truncate text-sm text-muted">{document.original_filename}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <DocumentStatusBadge document={document} />
                        {document.fields && document.fields.length > 0 && (
                          <span className="text-xs text-muted">
                            {t('docs.fieldCount', { count: document.fields.length })}
                          </span>
                        )}
                        <span className="text-xs text-muted">
                          {t('docs.addedBy', {
                            name:
                              document.uploaded_by_role === 'caregiver'
                                ? t('activity.byCaregiver')
                                : t('activity.bySenior'),
                          })}{' '}
                          · {formatDate(document.created_at, lang)}
                        </span>
                      </div>
                      {document.quality !== 'good' && document.processing_message && (
                        <p className="mt-2 flex items-start gap-1.5 rounded-xl bg-[#FFFBF3] px-3 py-2 text-xs text-[#8A5A12]">
                          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          {document.processing_message}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Link
                      to={`/app/documents/${document.id}`}
                      className="inline-flex min-h-9 items-center rounded-xl border border-line bg-white px-3 text-sm font-semibold text-deep hover:bg-cream"
                    >
                      {t('docs.open')}
                    </Link>
                    <Link
                      to={`/app/documents?upload=${document.doc_type}&replace=${document.id}`}
                      className="inline-flex min-h-9 items-center rounded-xl border border-line bg-white px-3 text-sm font-semibold text-deep hover:bg-cream"
                    >
                      {t('docs.replace')}
                    </Link>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setDeleting(document.id)}
                      aria-label={`${t('common.delete')} ${document.original_filename}`}
                    >
                      <Trash2 className="h-4 w-4 text-danger" aria-hidden="true" />
                    </Button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Dialog
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
        title={t('docs.deleteTitle')}
        description={t('docs.deleteDesc')}
      >
        <div className="flex flex-col gap-2 sm:flex-row sm:justify-end">
          <Button variant="outline" onClick={() => setDeleting(null)}>
            {t('common.cancel')}
          </Button>
          <Button
            variant="danger"
            loading={deleteDocument.isPending}
            onClick={() => deleting && deleteDocument.mutate(deleting)}
          >
            {t('common.delete')}
          </Button>
        </div>
      </Dialog>
    </div>
  )
}
