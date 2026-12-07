import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { FileText, ScanText } from 'lucide-react'
import { BackLink } from '@/components/AppShell'
import { DocumentStatusBadge } from '@/components/StatusBadge'
import { Badge, EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { bytesToSize } from '@/lib/utils'

export default function DocumentReview() {
  const { id } = useParams<{ id: string }>()
  const { t } = useI18n()
  const [objectUrl, setObjectUrl] = useState<string | null>(null)

  const documentQuery = useQuery({
    queryKey: ['document', id],
    queryFn: () => api.document(id!),
    enabled: Boolean(id),
  })

  const blobQuery = useQuery({
    queryKey: ['document-blob', id],
    queryFn: () => api.fetchBlob(`/api/documents/${id}/file?inline=true`),
    enabled: Boolean(id),
    staleTime: Infinity,
  })

  useEffect(() => {
    if (!blobQuery.data) return
    const url = URL.createObjectURL(blobQuery.data)
    setObjectUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [blobQuery.data])

  if (documentQuery.isLoading) return <LoadingBlock label={t('common.loading')} />
  if (!documentQuery.data) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/documents">{t('doc.back')}</BackLink>
        <EmptyState title={t('common.errorTitle')} description={t('common.networkError')} />
      </div>
    )
  }

  const document = documentQuery.data
  const isImage = document.mime_type.startsWith('image/')

  return (
    <div className="space-y-5">
      <BackLink to="/app/documents">{t('doc.back')}</BackLink>

      <header>
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-3xl font-extrabold tracking-tight text-deep">
            {t(`docs.type.${document.doc_type}`)}
          </h1>
          <DocumentStatusBadge document={document} />
        </div>
        <p className="mt-1 text-base text-muted hc-muted">{t('doc.subtitle')}</p>
        <p className="mt-2 text-sm text-muted">
          {document.original_filename} · {bytesToSize(document.size_bytes)} · {document.page_count}{' '}
          {t('common.of')} {document.page_count}
        </p>
      </header>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
          <h2 className="text-base font-bold text-ink">{t('doc.preview')}</h2>
          <div className="mt-3 overflow-hidden rounded-2xl border border-line bg-canvas">
            {blobQuery.isLoading && (
              <div className="p-10 text-center text-sm text-muted">{t('common.loading')}</div>
            )}
            {objectUrl && isImage && (
              <img src={objectUrl} alt={document.original_filename} className="max-h-[560px] w-full object-contain" />
            )}
            {objectUrl && !isImage && document.mime_type === 'application/pdf' && (
              <iframe src={objectUrl} title={t('doc.preview')} className="h-[560px] w-full" />
            )}
            {objectUrl && !isImage && document.mime_type !== 'application/pdf' && (
              <p className="p-10 text-center text-sm text-muted">{t('doc.noPreview')}</p>
            )}
            {blobQuery.isError && (
              <p className="p-10 text-center text-sm text-muted">{t('doc.noPreview')}</p>
            )}
          </div>
        </section>

        <div className="space-y-5">
          <section className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
            <h2 className="flex items-center gap-2 text-base font-bold text-ink">
              <ScanText className="h-4 w-4 text-primary" aria-hidden="true" />
              {t('doc.fieldsTitle')}
            </h2>
            {document.fields && document.fields.length > 0 ? (
              <ul className="mt-3 space-y-2.5">
                {document.fields.map((field) => (
                  <li key={field.id} className="rounded-2xl bg-canvas px-3.5 py-3">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      {field.field_name.replaceAll('_', ' ')}
                    </p>
                    <p className="mt-0.5 text-base font-bold text-ink">{field.value}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <Badge tone={field.confidence >= 0.7 ? 'success' : 'warning'}>
                        {t('claim.fieldConfidence')} {Math.round(field.confidence * 100)}%
                      </Badge>
                      <span className="text-xs text-muted">
                        {t('assistant.page', { page: field.source_page })}
                      </span>
                    </div>
                    {field.source_quote && (
                      <blockquote className="mt-2 border-l-2 border-[#cfe5da] pl-3 text-xs italic text-muted">
                        “{field.source_quote}”
                      </blockquote>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-sm text-muted">{t('doc.noFields')}</p>
            )}
            <p className="mt-4 text-xs text-muted">{t('doc.confirmHint')}</p>
          </section>

          <section className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
            <h2 className="flex items-center gap-2 text-base font-bold text-ink">
              <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
              {t('doc.textTitle')}
            </h2>
            {document.text_preview ? (
              <pre className="mt-3 max-h-72 overflow-auto whitespace-pre-wrap rounded-2xl bg-canvas p-4 text-xs leading-relaxed text-muted">
                {document.text_preview}
              </pre>
            ) : (
              <p className="mt-3 text-sm text-muted">{t('doc.noText')}</p>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}
