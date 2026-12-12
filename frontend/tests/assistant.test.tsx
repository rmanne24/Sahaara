import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import Assistant from '@/pages/Assistant'
import { I18nProvider } from '@/lib/i18n'
import type { Claim, PolicyAnswer, PolicyCitation } from '@/lib/api'

const sampleClaim: Claim = {
  id: 'claim-1',
  reference: 'SAH-2026-0042',
  senior_id: 'senior-1',
  title: 'Hospital claim',
  status: 'in_progress',
  stage: 2,
  language: 'en',
  source: 'guided',
  claimant_name: 'Lakshmi Devi',
  policy_number: 'POL-123',
  insurer_name: 'Nirvaha Insurance',
  hospital_name: 'Sunrise Hospital',
  admission_date: '2026-12-04',
  discharge_date: '2026-12-08',
  bill_number: 'B-100',
  bill_amount: 50000,
  diagnosis: null,
  treatment_summary: null,
  intent_transcript: null,
  confirmed_at: null,
  document_count: 1,
  caregiver_count: 0,
  pack_count: 0,
  created_at: '2026-12-08T10:00:00Z',
  updated_at: '2026-12-08T10:00:00Z',
}

const mockApi = vi.hoisted(() => ({
  claims: vi.fn(),
  exchanges: vi.fn(),
  systemStatus: vi.fn(),
  ask: vi.fn(),
}))

vi.mock('@/lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/lib/api')>()
  return {
    ...actual,
    api: {
      ...actual.api,
      claims: mockApi.claims,
      exchanges: mockApi.exchanges,
      systemStatus: mockApi.systemStatus,
      ask: mockApi.ask,
    },
  }
})

function renderAssistant() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <MemoryRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Assistant />
        </MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>,
  )
}

describe('Assistant policy provenance and answer states', () => {
  beforeEach(() => {
    window.localStorage.setItem('sahaara_lang', 'en')
    Element.prototype.scrollIntoView = vi.fn()
    mockApi.claims.mockResolvedValue({ claims: [sampleClaim] })
    mockApi.systemStatus.mockResolvedValue({
      llm: { provider: 'demo_template', mode: 'demo', configured: false },
      sie: { configured: false, mode: 'demo', base_url: '', models: {}, capabilities: {} },
    })
  })

  it('renders grounded citations with document provenance, clause-type labels, and multi-document indicator', async () => {
    const citations: PolicyCitation[] = [
      {
        clause_id: 'cl-1',
        document_id: 'doc-a',
        document_name: 'base-policy.pdf',
        clause_type: 'limit',
        source: 'parsed_pdf',
        section: '3.1',
        heading: 'Room Rent Limit',
        page: 4,
        quote: 'Room rent is payable up to Rs. 5,000 per day.',
      },
      {
        clause_id: 'cl-2',
        document_id: 'doc-b',
        document_name: 'rider-policy.pdf',
        clause_type: 'waiting_period',
        source: 'parsed_pdf',
        section: '5.1',
        heading: 'Waiting Period',
        page: 2,
        quote: 'A waiting period of 24 months applies to cataract surgery.',
      },
    ]
    const historyItem: PolicyAnswer = {
      id: 'ex-1',
      question: 'What are the room rent and waiting period?',
      answer: 'Room rent is up to Rs. 5,000 per day and waiting period is 24 months.',
      language: 'en',
      grounded: true,
      refused_guarantee: false,
      citations,
      confidence: null,
      provider: 'openai',
      created_at: '2026-12-12T10:00:00Z',
    }
    mockApi.exchanges.mockResolvedValue({ exchanges: [historyItem] })

    renderAssistant()

    expect(await screen.findByText('base-policy.pdf')).toBeInTheDocument()
    expect(screen.getByText('rider-policy.pdf')).toBeInTheDocument()
    expect(screen.getByText('Limit')).toBeInTheDocument()
    expect(screen.getByText('Waiting period')).toBeInTheDocument()
    expect(screen.getByText('Multiple policy documents referenced (2)')).toBeInTheDocument()
    expect(screen.queryByText(/conflicting/i)).not.toBeInTheDocument()
  })

  it('renders mutually exclusive notices for guarantee refusals vs generic ungrounded responses', async () => {
    const refusal: PolicyAnswer = {
      id: 'ex-refusal',
      question: 'Can you guarantee my claim will be approved?',
      answer: 'I cannot promise that a claim will be approved.',
      language: 'en',
      grounded: false,
      refused_guarantee: true,
      citations: [],
      confidence: 0.0,
      provider: 'guardrail',
      created_at: '2026-12-12T10:01:00Z',
    }
    const notFound: PolicyAnswer = {
      id: 'ex-notfound',
      question: 'Is maternity covered?',
      answer: 'I could not find an answer to this in the policy document you uploaded.',
      language: 'en',
      grounded: false,
      refused_guarantee: false,
      citations: [],
      confidence: 0.0,
      provider: 'demo',
      created_at: '2026-12-12T10:02:00Z',
    }
    mockApi.exchanges.mockResolvedValue({ exchanges: [refusal, notFound] })

    renderAssistant()

    expect(
      await screen.findByText(
        'Sahaara cannot promise claim approval. Only the insurer decides after reviewing your documents.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByText('This is not in the policy you uploaded. I will not guess.'),
    ).toBeInTheDocument()
    // Exactly one of each notice
    expect(
      screen.getAllByText(
        'Sahaara cannot promise claim approval. Only the insurer decides after reviewing your documents.',
      ),
    ).toHaveLength(1)
    expect(
      screen.getAllByText('This is not in the policy you uploaded. I will not guess.'),
    ).toHaveLength(1)
  })

  it('falls back safely for missing historical provenance and handles history loading/error retry', async () => {
    const legacyExchange: PolicyAnswer = {
      id: 'ex-legacy',
      question: 'What is excluded?',
      answer: 'Cosmetic surgery is excluded.',
      language: 'en',
      grounded: true,
      citations: [
        {
          clause_id: 'cl-legacy',
          document_id: null,
          document_name: null,
          clause_type: null,
          section: '6.1',
          heading: 'Exclusions',
          page: 7,
          quote: 'Cosmetic surgery is excluded.',
        },
      ],
      confidence: null,
      provider: 'demo_template',
      created_at: '2026-12-12T10:03:00Z',
    }

    mockApi.exchanges.mockRejectedValueOnce(new Error('Network error'))
    mockApi.exchanges.mockResolvedValueOnce({ exchanges: [legacyExchange] })

    renderAssistant()

    expect(await screen.findByText('Could not load previous questions right now.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await screen.findByText('Uploaded policy')).toBeInTheDocument()
    expect(screen.getByText('General')).toBeInTheDocument()
    expect(screen.getAllByText(/Cosmetic surgery is excluded/)).toHaveLength(2)
  })
})
