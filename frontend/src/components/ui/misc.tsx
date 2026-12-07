import { AlertTriangle, Loader2, X } from 'lucide-react'
import { useEffect } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'

export function Badge({
  tone = 'neutral',
  className,
  children,
}: {
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info'
  className?: string
  children: React.ReactNode
}) {
  const tones = {
    neutral: 'bg-cream text-muted border-line',
    success: 'bg-mint text-success border-[#cfe5da]',
    warning: 'bg-[#FDF3E2] text-[#8A5A12] border-[#F3DFC0]',
    danger: 'bg-[#FBEAEA] text-danger border-[#F1D2D2]',
    info: 'bg-[#EDF3FB] text-[#2C5C8F] border-[#D8E5F3]',
  }
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold',
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div className={cn('relative overflow-hidden rounded-2xl bg-[#EDF1ED]', className)}>
      <div className="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/60 to-transparent" />
    </div>
  )
}

export function LoadingBlock({ label }: { label: string }) {
  return (
    <div
      className="flex flex-col items-center justify-center gap-3 rounded-3xl border border-line bg-white px-6 py-14 text-muted"
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-6 w-6 animate-spin text-primary" aria-hidden="true" />
      <p className="text-base">{label}</p>
    </div>
  )
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode
  title: string
  description?: string
  action?: React.ReactNode
}) {
  return (
    <div className="rounded-3xl border border-dashed border-line bg-cream/60 px-6 py-12 text-center">
      {icon && <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-mint text-primary">{icon}</div>}
      <h3 className="text-lg font-bold text-ink">{title}</h3>
      {description && <p className="mx-auto mt-2 max-w-md text-base leading-relaxed text-muted hc-muted">{description}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}

export function ErrorNotice({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-2xl border border-[#F1D2D2] bg-[#FBEAEA] px-4 py-3 text-sm text-danger"
    >
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <p>{message}</p>
    </div>
  )
}

export function Dialog({
  open,
  onClose,
  title,
  description,
  children,
  labelledBy = 'dialog-title',
}: {
  open: boolean
  onClose: () => void
  title: string
  description?: string
  children: React.ReactNode
  labelledBy?: string
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-deep/40 p-0 sm:items-center sm:p-6">
      <div className="absolute inset-0" onClick={onClose} aria-hidden="true" />
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={labelledBy}
        className="relative z-10 max-h-[90vh] w-full overflow-y-auto rounded-t-3xl bg-white p-6 shadow-lift sm:max-w-lg sm:rounded-3xl sm:p-8"
      >
        <div className="mb-3 flex items-start justify-between gap-4">
          <h2 id={labelledBy} className="text-xl font-bold text-ink">
            {title}
          </h2>
          <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close dialog">
            <X className="h-5 w-5" aria-hidden="true" />
          </Button>
        </div>
        {description && <p className="mb-4 text-base leading-relaxed text-muted hc-muted">{description}</p>}
        {children}
      </div>
    </div>
  )
}
