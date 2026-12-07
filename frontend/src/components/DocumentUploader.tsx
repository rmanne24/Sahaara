import { useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { FileUp, Loader2, Upload } from 'lucide-react'
import { api, type Readiness } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/input'
import { ErrorNotice } from '@/components/ui/misc'
import { cn } from '@/lib/utils'

const DOC_TYPES = [
  'policy',
  'discharge_summary',
  'hospital_bill',
  'prescription',
  'investigation_report',
  'bank_details',
  'other',
]

export function DocumentUploader({
  claimId,
  defaultType = 'other',
  replaceDocumentId,
  onUploaded,
  allowSample = true,
}: {
  claimId: string
  defaultType?: string
  replaceDocumentId?: string
  onUploaded?: (readiness?: Readiness) => void
  allowSample?: boolean
}) {
  const { t } = useI18n()
  const queryClient = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [docType, setDocType] = useState(defaultType)
  const [file, setFile] = useState<File | null>(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ['claim', claimId] })
    void queryClient.invalidateQueries({ queryKey: ['claim-activity', claimId] })
    void queryClient.invalidateQueries({ queryKey: ['claims'] })
  }

  const upload = useMutation({
    mutationFn: () => {
      if (!file) throw new Error(t('docs.choose'))
      return api.uploadDocument(claimId, file, docType, replaceDocumentId)
    },
    onSuccess: (result) => {
      setSuccess(t('docs.uploadSuccess', { name: result.document.original_filename }))
      setFile(null)
      if (inputRef.current) inputRef.current.value = ''
      refresh()
      onUploaded?.(result.readiness)
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const sample = useMutation({
    mutationFn: () => api.uploadSample(claimId, docType === 'other' ? 'bank_details' : docType),
    onSuccess: (result) => {
      setSuccess(t('docs.uploadSuccess', { name: result.document.original_filename }))
      refresh()
      onUploaded?.(result.readiness)
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const choose = (selected: File | null) => {
    setError(null)
    setSuccess(null)
    if (!selected) return
    const allowed = /\.(pdf|png|jpe?g)$/i.test(selected.name)
    if (!allowed) {
      setError(t('docs.fileType'))
      return
    }
    setFile(selected)
  }

  return (
    <div className="rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
      <h2 className="text-lg font-bold text-ink">{t('docs.uploadTitle')}</h2>
      <p className="mt-1 text-sm leading-relaxed text-muted hc-muted">{t('docs.uploadHint')}</p>

      <div className="mt-4">
        <Label htmlFor="doc-type">{t('docs.docType')}</Label>
        <select
          id="doc-type"
          value={docType}
          onChange={(event) => setDocType(event.target.value)}
          className="min-h-12 w-full rounded-2xl border border-line bg-white px-4 text-base text-ink focus:border-primary focus-visible:outline-none"
        >
          {DOC_TYPES.map((type) => (
            <option key={type} value={type}>
              {t(`docs.type.${type}`)}
            </option>
          ))}
        </select>
      </div>

      <div
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          choose(event.dataTransfer.files?.[0] ?? null)
        }}
        className={cn(
          'mt-4 flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition-colors',
          dragging ? 'border-primary bg-mint' : 'border-line bg-canvas',
        )}
      >
        <FileUp className="h-8 w-8 text-primary" aria-hidden="true" />
        <p className="text-sm font-semibold text-ink">
          {dragging ? t('docs.dropHint') : t('docs.uploadHint').split('.')[0]}
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          className="sr-only"
          id="document-file"
          onChange={(event) => choose(event.target.files?.[0] ?? null)}
        />
        <Button variant="secondary" onClick={() => inputRef.current?.click()} type="button">
          <Upload className="h-4 w-4" aria-hidden="true" />
          {t('docs.choose')}
        </Button>
        {file && <p className="max-w-full truncate text-xs text-muted">{file.name}</p>}
      </div>

      {error && (
        <div className="mt-3">
          <ErrorNotice message={error} />
        </div>
      )}
      {success && (
        <p role="status" className="mt-3 rounded-xl bg-mint px-3 py-2 text-sm font-medium text-success">
          {success}
        </p>
      )}

      <div className="mt-4 flex flex-col gap-2 sm:flex-row">
        <Button
          onClick={() => {
            setError(null)
            upload.mutate()
          }}
          loading={upload.isPending}
          disabled={!file}
          className="sm:flex-1"
        >
          {upload.isPending ? t('docs.uploading') : t('common.upload')}
        </Button>
        {allowSample && (
          <Button
            variant="warm"
            onClick={() => {
              setError(null)
              sample.mutate()
            }}
            disabled={sample.isPending}
          >
            {sample.isPending ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
            {t('docs.demoSample')}
          </Button>
        )}
      </div>
      {allowSample && <p className="mt-2 text-xs leading-relaxed text-muted">{t('docs.demoSampleNote')}</p>}
    </div>
  )
}
