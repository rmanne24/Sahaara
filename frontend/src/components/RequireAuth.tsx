import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { LoadingBlock } from '@/components/ui/misc'

export function RequireAuth({
  children,
  role,
}: {
  children: React.ReactNode
  role?: 'senior' | 'caregiver'
}) {
  const { user, token, loading } = useAuth()
  const { t } = useI18n()
  const location = useLocation()

  if (loading) {
    return (
      <div className="mx-auto max-w-xl px-4 py-24">
        <LoadingBlock label={t('common.loading')} />
      </div>
    )
  }

  if (!token || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  if (role && user.role !== role) {
    return <Navigate to={user.role === 'caregiver' ? '/caregiver/overview' : '/app/home'} replace />
  }

  return <>{children}</>
}
