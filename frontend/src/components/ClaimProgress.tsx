import { Check } from 'lucide-react'
import { useI18n } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import type { LocalizedText } from '@/lib/api'

const STAGE_KEYS = ['home.stage1', 'home.stage2', 'home.stage3', 'home.stage4', 'home.stage5']

export function ClaimProgress({
  stage,
  stageLabel,
  compact = false,
}: {
  stage: number
  stageLabel?: LocalizedText
  compact?: boolean
}) {
  const { t, localized } = useI18n()
  const current = Math.min(Math.max(stage, 1), 5)

  return (
    <div>
      {!compact && (
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          <p className="text-sm font-semibold text-primary" aria-live="polite">
            {t('home.stepOf', {
              step: current,
              label: stageLabel ? localized(stageLabel) : t(STAGE_KEYS[current - 1]),
            })}
          </p>
          <span className="text-xs font-semibold text-muted">{current}/5</span>
        </div>
      )}

      <ol className="relative grid grid-cols-5 gap-1" aria-label={t('home.progressTitle')}>
        <span
          aria-hidden="true"
          className="absolute left-[10%] right-[10%] top-5 h-[3px] rounded-full bg-line"
        />
        <span
          aria-hidden="true"
          className="absolute left-[10%] top-5 h-[3px] rounded-full bg-primary transition-all duration-500"
          style={{ width: `calc((80% ) * ${(current - 1) / 4})` }}
        />
        {STAGE_KEYS.map((key, index) => {
          const number = index + 1
          const done = number < current
          const active = number === current
          return (
            <li key={key} className="relative flex flex-col items-center text-center">
              <span
                aria-current={active ? 'step' : undefined}
                className={cn(
                  'z-10 flex h-10 w-10 items-center justify-center rounded-full border-2 text-sm font-bold transition-colors',
                  done && 'border-primary bg-primary text-white',
                  active && 'border-primary bg-white text-primary ring-4 ring-mint',
                  !done && !active && 'border-line bg-white text-muted',
                )}
              >
                {done ? <Check className="h-5 w-5" aria-hidden="true" /> : number}
              </span>
              <span
                className={cn(
                  'mt-2 text-[11px] font-semibold leading-tight sm:text-xs',
                  active ? 'text-deep' : 'text-muted',
                )}
              >
                {t(key)}
              </span>
            </li>
          )
        })}
      </ol>
    </div>
  )
}
