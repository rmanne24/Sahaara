import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import App from '@/App'
import { resolveApiBase } from '@/lib/api'
import { AccessibilityProvider } from '@/lib/accessibility'
import { I18nProvider } from '@/lib/i18n'

let mockAuthState: {
  user: {
    id: string
    full_name: string
    email: string
    role: 'senior' | 'caregiver'
    language: 'en' | 'te' | 'hi'
    is_demo: boolean
  } | null
  token: string | null
  loading: boolean
} = {
  user: null,
  token: null,
  loading: false,
}

vi.mock('@/lib/auth', () => ({
  useAuth: () => ({
    ...mockAuthState,
    login: vi.fn(),
    loginWithGoogle: vi.fn(),
    logout: vi.fn(),
    refresh: vi.fn(),
    updateProfile: vi.fn(),
  }),
}))

function renderAt(path: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <AccessibilityProvider>
          <MemoryRouter
            initialEntries={[path]}
            future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
          >
            <App />
          </MemoryRouter>
        </AccessibilityProvider>
      </I18nProvider>
    </QueryClientProvider>,
  )
}

describe('API base URL normalisation', () => {
  it('returns empty string for dev proxy and strips trailing slashes in production', () => {
    expect(resolveApiBase(undefined)).toBe('')
    expect(resolveApiBase('')).toBe('')
    expect(resolveApiBase('  https://sahaara-api.onrender.com///  ')).toBe(
      'https://sahaara-api.onrender.com',
    )
  })
})

describe('App lazy routes and auth guards', () => {
  it('renders public landing route via Suspense', async () => {
    mockAuthState = { user: null, token: null, loading: false }
    renderAt('/')
    expect(
      await screen.findByText(/Health insurance claims, made simpler/i),
    ).toBeInTheDocument()
  })

  it('redirects unauthenticated senior route to login', async () => {
    mockAuthState = { user: null, token: null, loading: false }
    renderAt('/app/home')
    expect(await screen.findByText(/Welcome to Sahaara/i)).toBeInTheDocument()
  })

  it('redirects caregiver away from senior-only route to caregiver overview', async () => {
    mockAuthState = {
      user: {
        id: 'cg-1',
        full_name: 'Ananya Rao',
        email: 'ananya.rao@example.com',
        role: 'caregiver',
        language: 'en',
        is_demo: true,
      },
      token: 'tok-cg',
      loading: false,
    }
    renderAt('/app/home')
    expect((await screen.findAllByLabelText(/Caregiver Mode/i)).length).toBeGreaterThan(0)
  })

  it('renders NotFound for unknown routes', async () => {
    mockAuthState = { user: null, token: null, loading: false }
    renderAt('/does-not-exist')
    expect(await screen.findByText(/We could not find that page/i)).toBeInTheDocument()
  })
})
