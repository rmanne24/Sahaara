import { Link } from 'react-router-dom'
import { cn } from '@/lib/utils'

export function Brand({ to = '/', compact = false }: { to?: string; compact?: boolean }) {
  return (
    <Link to={to} className="group inline-flex items-center gap-2.5" aria-label="Sahaara home">
      <span className="relative flex h-10 w-10 items-center justify-center rounded-2xl bg-primary text-white shadow-soft">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
          <path
            d="M12 4.5c-2.4 0-4.2 1.8-4.2 4.2v3.1c0 2.4 1.8 4.2 4.2 4.2s4.2-1.8 4.2-4.2V8.7c0-2.4-1.8-4.2-4.2-4.2Z"
            stroke="currentColor"
            strokeWidth="1.7"
          />
          <path d="M12 16v4M8.6 20h6.8" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
        </svg>
      </span>
      {!compact && (
        <span className="flex flex-col leading-none">
          <span className="text-lg font-extrabold tracking-tight text-deep">Sahaara</span>
          <span className={cn('mt-1 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted')}>
            Claim companion
          </span>
        </span>
      )}
    </Link>
  )
}
