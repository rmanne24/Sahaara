import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import CaregiverPermissions from '@/pages/CaregiverPermissions'
import { I18nProvider } from '@/lib/i18n'
import type { Caregiver, Claim } from '@/lib/api'

const scopes = [
  {
    key: 'view_progress',
    label: { en: 'View claim progress', te: 'క్లెయిమ్ పురోగతిని చూడటం', hi: 'दावे की प्रगति देखना' },
    description: {
      en: 'See how far the claim has progressed and what is pending.',
      te: 'క్లెయిమ్ ఎంత వరకు వచ్చిందో చూడటం.',
      hi: 'दावा कितना आगे बढ़ा यह देखना।',
    },
  },
  {
    key: 'view_documents',
    label: { en: 'View documents', te: 'పత్రాలను చూడటం', hi: 'दस्तावेज़ देखना' },
    description: {
      en: 'Open the medical and insurance documents attached to this claim.',
      te: 'పత్రాలను తెరవడం.',
      hi: 'दस्तावेज़ खोलना।',
    },
  },
  {
    key: 'update_claim_information',
    label: {
      en: 'Help update claim information',
      te: 'క్లెయిమ్ వివరాలను అప్‌డేట్ చేయడం',
      hi: 'दावे की जानकारी अपडेट करना',
    },
    description: {
      en: 'Correct hospital dates or bill details after checking with the senior.',
      te: 'తేదీలు సరిచేయడం.',
      hi: 'तारीखें ठीक करना।',
    },
  },
]

const link = {
  id: 'link-1',
  claim_id: 'claim-1',
  caregiver_id: 'cg-1',
  invited_name: 'Ananya Rao',
  invited_email: 'ananya.rao@example.com',
  relationship_label: 'daughter',
  status: 'active',
  permissions: ['view_progress', 'view_documents'],
  consent_given_at: '2026-12-05T09:00:00Z',
  created_at: '2026-12-05T09:00:00Z',
  updated_at: '2026-12-05T09:00:00Z',
} as Caregiver

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    api: {
      ...actual.api,
      caregiverOverview: vi.fn(async () => ({
        claims: [
          {
            claim: { id: 'claim-1', reference: 'SAH-2026-0042' } as Claim,
            permissions: ['view_progress', 'view_documents'],
            link,
            senior_name: 'Lakshmi Devi',
            pending_action: null,
          },
        ],
        pending_invitations: [],
        caregiver_name: 'Ananya Rao',
      })),
      permissionScopes: vi.fn(async () => ({
        scopes,
        all_scopes: scopes.map((scope) => scope.key),
      })),
    },
  }
})

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <I18nProvider>
        <MemoryRouter>
          <CaregiverPermissions />
        </MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>,
  )
}

describe('CaregiverPermissions', () => {
  it('shows the senior-granted scopes and hides the rest', async () => {
    renderPage()

    expect(await screen.findByText('View claim progress')).toBeInTheDocument()
    expect(screen.getByText('View documents')).toBeInTheDocument()
    expect(screen.getByText('Help update claim information')).toBeInTheDocument()

    const allowed = screen.getAllByText('Allowed')
    const denied = screen.getAllByText('Not allowed')
    expect(allowed).toHaveLength(2)
    expect(denied).toHaveLength(1)
  })

  it('states that the senior stays in control', async () => {
    renderPage()
    expect(await screen.findByText(/Lakshmi controls these/i)).toBeInTheDocument()
  })
})
