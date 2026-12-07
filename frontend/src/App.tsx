import { Navigate, Route, Routes } from 'react-router-dom'
import Landing from '@/pages/Landing'
import Login from '@/pages/Login'
import DemoGuide from '@/pages/DemoGuide'
import Onboarding from '@/pages/Onboarding'
import SeniorHome from '@/pages/SeniorHome'
import ClaimOverview from '@/pages/ClaimOverview'
import ClaimCreate from '@/pages/ClaimCreate'
import Documents from '@/pages/Documents'
import DocumentReview from '@/pages/DocumentReview'
import Assistant from '@/pages/Assistant'
import Family from '@/pages/Family'
import Activity from '@/pages/Activity'
import ClaimPackPage from '@/pages/ClaimPack'
import CaregiverOverview from '@/pages/CaregiverOverview'
import CaregiverClaim from '@/pages/CaregiverClaim'
import CaregiverDocuments from '@/pages/CaregiverDocuments'
import CaregiverPermissions from '@/pages/CaregiverPermissions'
import CaregiverClaims from '@/pages/CaregiverClaims'
import CaregiverActivity from '@/pages/CaregiverActivity'
import NotFound from '@/pages/NotFound'
import { RequireAuth } from '@/components/RequireAuth'
import { CaregiverShell, SeniorShell } from '@/components/AppShell'

export default function App() {
  return (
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
  )
}
