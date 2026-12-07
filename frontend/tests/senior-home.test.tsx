import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import SeniorHome from '@/pages/SeniorHome'
import { I18nProvider } from '@/lib/i18n'
import { AuthProvider } from '@/lib/auth'
import type { Claim, Readiness } from '@/lib/api'

const readiness: Readiness = {
  claim_id: 'claim-1',
  score: 60,
  base_score: 80,
  penalty: 20,
  band: 'in_progress',
  stage: 2,
  stage_label: { en: 'Checking documents', te: 'పత్రాలు చూస్తున్నాం', hi: 'दस्तावेज़ जाँच रहे हैं' },
  checks: [],
  issues: [
    {
      code: 'missing_bank_details',
      severity: 'blocking',
      title: { en: 'Bank details needed', te: 'బ్యాంక్ వివరాలు కావాలి', hi: 'बैंक विवरण चाहिए' },
      message: { en: 'Add bank details', te: 'బ్యాంక్ వివరాలు జోడించండి', hi: 'बैंक विवरण जोड़ें' },
      action_label: { en: 'Add', te: 'జోడించండి', hi: 'जोड़ें' },
      route: '/app/documents',
    },
  ],
  missing_documents: [],
  unreadable_documents: [],
  conflicts: [],
  unverified_fields: [],
  required_documents: [],
  recommended_documents: [],
  caregiver: { active: 1, pending: 0 },
  has_pack: false,
  documents_total: 7,
  evaluated_at: '2026-12-06T10:00:00Z',
}

const claim = {
  id: 'claim-1',
  reference: 'SAH-2026-0042',
  senior_id: 'senior-1',
  title: 'Hospital claim',
  status: 'in_progress',
  stage: 2,
  language: 'en',
  source: 'voice',
  claimant_name: 'Lakshmi Devi',
  policy_number: 'SUN-2024-887231',
  insurer_name: 'Sunrise Health Assurance',
  hospital_name: 'Sunrise Multispeciality Hospital',
  admission_date: '2026-12-04',
  discharge_date: '2026-12-08',
  bill_number: 'SB-2026-1187',
  bill_amount: 84500,
  diagnosis: 'Acute gastroenteritis with dehydration',
  treatment_summary: null,
  intent_transcript: null,
  created_at: '2026-12-04T10:00:00Z',
  updated_at: '2026-12-06T10:00:00Z',
  confirmed_at: null,
  document_count: 7,
  caregiver_count: 1,
  pack_count: 0,
  readiness,
  next_action: {
    code: 'missing_bank_details',
    title: { en: 'Add your bank details', te: 'బ్యాంక్ వివరాలు జోడించండి', hi: 'बैंक विवरण जोड़ें' },
    message: {
      en: 'The insurer needs an account for the refund.',
      te: 'బీమా సంస్థకు ఖాతా వివరాలు కావాలి.',
      hi: 'बीमाकर्ता को खाते की जानकारी चाहिए।',
    },
    action_label: { en: 'Add bank details', te: 'జోడించండి', hi: 'जोड़ें' },
    route: '/app/documents?upload=bank_details',
    severity: 'blocking',
  },
} as Claim

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    api: {
      ...actual.api,
      claims: vi.fn(async () => ({ claims: [claim] })),
      claim: vi.fn(async () => claim),
    },
  }
})

function renderHome() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <AuthProvider>
          <MemoryRouter>
            <SeniorHome />
          </MemoryRouter>
        </AuthProvider>
      </I18nProvider>
    </QueryClientProvider>,
  )
}

describe('SeniorHome', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('shows the warm greeting, one next action and a named microphone button', async () => {
    renderHome()

    expect(screen.getByRole('heading', { level: 1, name: 'Namaste, Amma!' })).toBeInTheDocument()
    expect(await screen.findByText('SAH-2026-0042', { exact: false })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: /Add your bank details/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Tap to speak/i })).toBeInTheDocument()
    expect(screen.getByText(/It does not submit claims to insurers/i)).toBeInTheDocument()
  })

  it('exposes a five step progress list', async () => {
    renderHome()
    expect(await screen.findByText(/Step 2 of 5/)).toBeInTheDocument()
    expect(screen.getByText('2/5')).toBeInTheDocument()
    expect(screen.getAllByRole('listitem').length).toBeGreaterThanOrEqual(5)
  })
})
