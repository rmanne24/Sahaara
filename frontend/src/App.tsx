import { Suspense, lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { RequireAuth } from '@/components/RequireAuth'
import { CaregiverShell, SeniorShell } from '@/components/AppShell'
import { LoadingBlock } from '@/components/ui/misc'
import { useI18n } from '@/lib/i18n'

const Landing = lazy(() => import('@/pages/Landing'))
const Login = lazy(() => import('@/pages/Login'))
const DemoGuide = lazy(() => import('@/pages/DemoGuide'))
const Onboarding = lazy(() => import('@/pages/Onboarding'))
const SeniorHome = lazy(() => import('@/pages/SeniorHome'))
const ClaimOverview = lazy(() => import('@/pages/ClaimOverview'))
const ClaimCreate = lazy(() => import('@/pages/ClaimCreate'))
const Documents = lazy(() => import('@/pages/Documents'))
const DocumentReview = lazy(() => import('@/pages/DocumentReview'))
const Assistant = lazy(() => import('@/pages/Assistant'))
const Family = lazy(() => import('@/pages/Family'))
const Activity = lazy(() => import('@/pages/Activity'))
const ClaimPackPage = lazy(() => import('@/pages/ClaimPack'))
const CaregiverOverview = lazy(() => import('@/pages/CaregiverOverview'))
const CaregiverClaim = lazy(() => import('@/pages/CaregiverClaim'))
const CaregiverDocuments = lazy(() => import('@/pages/CaregiverDocuments'))
const CaregiverPermissions = lazy(() => import('@/pages/CaregiverPermissions'))
const CaregiverClaims = lazy(() => import('@/pages/CaregiverClaims'))
const CaregiverActivity = lazy(() => import('@/pages/CaregiverActivity'))
const NotFound = lazy(() => import('@/pages/NotFound'))

function PageLoader() {
  const { t } = useI18n()
  return (
    <div className="mx-auto max-w-xl px-4 py-24">
      <LoadingBlock label={t('common.loading')} />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/demo" element={<DemoGuide />} />

      <Route
        path="/onboarding"
        element={
          <RequireAuth>
            <Onboarding />
          </RequireAuth>
        }
      />

      <Route
        path="/app"
        element={
          <RequireAuth role="senior">
            <SeniorShell />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/app/home" replace />} />
        <Route path="home" element={<SeniorHome />} />
        <Route path="claim" element={<ClaimOverview />} />
        <Route path="claim/create" element={<ClaimCreate />} />
        <Route path="documents" element={<Documents />} />
        <Route path="documents/:id" element={<DocumentReview />} />
        <Route path="assistant" element={<Assistant />} />
        <Route path="family" element={<Family />} />
        <Route path="activity" element={<Activity />} />
        <Route path="claim-pack" element={<ClaimPackPage />} />
      </Route>

      <Route
        path="/caregiver"
        element={
          <RequireAuth role="caregiver">
            <CaregiverShell />
          </RequireAuth>
        }
      >
        <Route index element={<Navigate to="/caregiver/overview" replace />} />
        <Route path="overview" element={<CaregiverOverview />} />
        <Route path="claims" element={<CaregiverClaims />} />
        <Route path="claims/:id" element={<CaregiverClaim />} />
        <Route path="activity" element={<CaregiverActivity />} />
        <Route path="documents" element={<CaregiverDocuments />} />
        <Route path="permissions" element={<CaregiverPermissions />} />
      </Route>

      <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}
