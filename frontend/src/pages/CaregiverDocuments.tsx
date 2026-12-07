import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { FileText, ShieldAlert } from 'lucide-react'
import { DocumentUploader } from '@/components/DocumentUploader'
import { DocumentStatusBadge } from '@/components/StatusBadge'
import { Badge, EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

export default function CaregiverDocuments() {
  const { t, lang } = useI18n()
  const queryClient = useQueryClient()
  const [selectedId, setSelectedId] = useState<string | null>(null)

  const overviewQuery = useQuery({ queryKey: ['caregiver-overview'], queryFn: api.caregiverOverview })
  const claims = overviewQuery.data?.claims ?? []
  const active = claims.find((item) => item.claim.id === selectedId) ?? claims[0]

  const claimQuery = useQuery({
    queryKey: ['claim', active?.claim.id],
    queryFn: () => api.claim(active!.claim.id),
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

  const permissions = active.permissions
  const canView = permissions.includes('view_documents')
  const canUpload = permissions.includes('upload_documents')
  const documents = claimQuery.data?.documents ?? []

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('cg.documentsTitle')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('cg.documentsSub')}</p>
      </header>

      {claims.length > 1 && (
        <div>
          <label htmlFor="claim-select" className="text-sm font-semibold text-ink">
            {t('nav.assistedClaims')}
          </label>
          <select
            id="claim-select"
            value={active.claim.id}
            onChange={(event) => setSelectedId(event.target.value)}
            className="mt-1 w-full max-w-md rounded-xl border border-line bg-white px-3 py-2 text-base"
          >
            {claims.map((item) => (
              <option key={item.claim.id} value={item.claim.id}>
                {item.claim.reference} — {item.senior_name}
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="neutral">{active.claim.reference}</Badge>
        <Badge tone="info">{active.senior_name}</Badge>
        {!canView && <Badge tone="danger">{t('cg.scopeNotAllowed')}</Badge>}
      </div>

      {!canView ? (
        <EmptyState
          icon={<ShieldAlert className="h-6 w-6" />}
          title={t('cg.scopeNotAllowed')}
          description={t('cg.noAccessDesc')}
        />
      ) : (
        <>
          {canUpload && (
            <DocumentUploader
              claimId={active.claim.id}
              defaultType="other"
              onUploaded={() => {
                void queryClient.invalidateQueries({ queryKey: ['claim', active.claim.id] })
                void queryClient.invalidateQueries({ queryKey: ['caregiver-overview'] })
              }}
            />
          )}

          <section>
            <h2 className="mb-3 text-lg font-bold text-ink">
              {t('nav.documents')} · {documents.length}
            </h2>
            {documents.length === 0 ? (
              <EmptyState
                icon={<FileText className="h-6 w-6" />}
                title={t('docs.empty')}
                description={t('docs.emptyDesc')}
              />
            ) : (
              <ul className="space-y-3">
                {documents.map((document) => (
                  <li key={document.id} className="hc-card rounded-3xl border border-line bg-white p-4 shadow-soft sm:p-5">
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
                          <p className="mt-1 text-xs text-muted">
                            {t('cg.uploadedBy')}:{' '}
                            {document.uploaded_by_role === 'caregiver'
                              ? t('activity.byCaregiver')
                              : t('activity.bySenior')}{' '}
                            · {formatDate(document.created_at, lang)}
                          </p>
                        </div>
                      </div>
                      <DocumentStatusBadge document={document} />
                    </div>
                    {document.quality !== 'good' && document.processing_message && (
                      <p className="mt-2 rounded-xl bg-[#FFFBF3] px-3 py-2 text-xs text-[#8A5A12]">
                        {document.processing_message}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}

      <p className="text-xs leading-relaxed text-muted">{t('cg.permissionsNote')}</p>
    </div>
  )
}
