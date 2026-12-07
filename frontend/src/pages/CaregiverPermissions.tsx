import { useQuery } from '@tanstack/react-query'
import { Check, ShieldAlert, X } from 'lucide-react'
import { EmptyState, LoadingBlock } from '@/components/ui/misc'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'

export default function CaregiverPermissions() {
  const { t, localized } = useI18n()
  const overviewQuery = useQuery({ queryKey: ['caregiver-overview'], queryFn: api.caregiverOverview })
  const scopesQuery = useQuery({ queryKey: ['permission-scopes'], queryFn: api.permissionScopes })

  if (overviewQuery.isLoading || scopesQuery.isLoading) {
    return <LoadingBlock label={t('common.loading')} />
  }

  const claims = overviewQuery.data?.claims ?? []
  const scopes = scopesQuery.data?.scopes ?? []

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('cg.permissionsTitle')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('cg.permissionsSub')}</p>
      </header>

      {claims.length === 0 ? (
        <EmptyState
          icon={<ShieldAlert className="h-6 w-6" />}
          title={t('cg.noAccess')}
          description={t('cg.noAccessDesc')}
        />
      ) : (
        claims.map(({ claim, permissions, senior_name }) => (
          <section
            key={claim.id}
            className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-lg font-bold text-ink">{claim.reference}</h2>
                <p className="text-sm text-muted">{senior_name}</p>
              </div>
              <p className="text-xs font-semibold text-muted">
                {permissions.length}/{scopes.length} {t('cg.scopeAllowed')}
              </p>
            </div>

            <ul className="mt-4 space-y-2">
              {scopes.map((scope) => {
                const allowed = permissions.includes(scope.key)
                return (
                  <li
                    key={scope.key}
                    className="flex items-start gap-3 rounded-2xl bg-canvas px-4 py-3"
                  >
                    <span
                      className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${
                        allowed ? 'bg-success text-white' : 'bg-[#EDE9E3] text-muted'
                      }`}
                    >
                      {allowed ? (
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                    </span>
                    <div>
                      <p className="text-sm font-semibold text-ink">{localized(scope.label)}</p>
                      <p className="text-xs text-muted">{localized(scope.description)}</p>
                      <p className="mt-0.5 text-[11px] font-semibold uppercase tracking-wide text-muted">
                        {allowed ? t('cg.scopeAllowed') : t('cg.scopeNotAllowed')}
                      </p>
                    </div>
                  </li>
                )
              })}
            </ul>
          </section>
        ))
      )}

      <section className="rounded-3xl border border-[#cfe5da] bg-mint/60 p-5 sm:p-6">
        <p className="flex items-start gap-2 text-sm leading-relaxed text-deep">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {t('cg.permissionsNote')}
        </p>
      </section>
    </div>
  )
}
