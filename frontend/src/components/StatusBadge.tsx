import { Badge } from '@/components/ui/misc'
import { useI18n } from '@/lib/i18n'
import type { Claim, Doc } from '@/lib/api'

export function ClaimStatusBadge({ status }: { status: Claim['status'] }) {
  const { t } = useI18n()
  const map: Record<Claim['status'], 'neutral' | 'info' | 'success' | 'warning'> = {
    draft: 'neutral',
    in_progress: 'info',
    ready_for_review: 'warning',
    pack_generated: 'success',
  }
  return <Badge tone={map[status]}>{t(`status.${status}`)}</Badge>
}

export function DocumentStatusBadge({ document }: { document: Doc }) {
  const { t } = useI18n()
  if (document.status === 'failed' || document.quality === 'unreadable') {
    return <Badge tone="danger">{t('docs.status.failed')}</Badge>
  }
  if (document.status === 'processing') {
    return <Badge tone="info">{t('docs.status.processing')}</Badge>
  }
  if (document.status === 'uploaded') {
    return <Badge tone="neutral">{t('docs.status.uploaded')}</Badge>
  }
  if (document.quality === 'low') {
    return <Badge tone="warning">{t('docs.quality.low')}</Badge>
  }
  return <Badge tone="success">{t('docs.status.processed')}</Badge>
}
