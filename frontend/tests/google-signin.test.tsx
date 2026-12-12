import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { GoogleSignIn } from '@/components/GoogleSignIn'
import { I18nProvider } from '@/lib/i18n'

const mockAuthProviders = vi.fn()
const mockLoginWithGoogle = vi.fn()
const mockNavigate = vi.fn()

vi.mock('react-router-dom', async () => {
  const actual = await vi.importActual<typeof import('react-router-dom')>('react-router-dom')
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    api: {
      ...actual.api,
      authProviders: () => mockAuthProviders(),
    },
  }
})

vi.mock('@/lib/auth', () => ({
  useAuth: () => ({
    loginWithGoogle: mockLoginWithGoogle,
  }),
}))

function renderGoogleSignIn(onError?: (msg: string) => void) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <MemoryRouter>
          <GoogleSignIn onError={onError} />
        </MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>,
  )
}

describe('GoogleSignIn', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    delete window.google
  })

  it('shows unavailable notice when Google client_id is not configured', async () => {
    mockAuthProviders.mockResolvedValue({
      google: { enabled: false, client_id: null },
      demo: { enabled: true },
    })

    renderGoogleSignIn()

    expect(
      await screen.findByText(/Google sign-in is not switched on for this server/i),
    ).toBeInTheDocument()
  })

  it('initializes Google Identity Services and signs in on valid credential callback', async () => {
    mockAuthProviders.mockResolvedValue({
      google: { enabled: true, client_id: 'client-123.apps.googleusercontent.com' },
      demo: { enabled: true },
    })
    mockLoginWithGoogle.mockResolvedValue({
      access_token: 'tok',
      token_type: 'bearer',
      expires_at: 9999999999,
      user: {
        id: 'u-1',
        full_name: 'Meera Iyer',
        email: 'meera@example.com',
        role: 'senior',
        language: 'en',
        is_demo: false,
      },
    })

    let capturedCallback: ((resp: { credential?: string }) => Promise<void>) | undefined
    const renderButton = vi.fn()
    window.google = {
      accounts: {
        id: {
          initialize: vi.fn((opts: Record<string, unknown>) => {
            capturedCallback = opts.callback as typeof capturedCallback
          }),
          renderButton,
        },
      },
    }

    const onError = vi.fn()
    renderGoogleSignIn(onError)

    await waitFor(() => {
      expect(renderButton).toHaveBeenCalledTimes(1)
    })

    await capturedCallback?.({ credential: 'valid-google-jwt-credential' })

    expect(mockLoginWithGoogle).toHaveBeenCalledWith('valid-google-jwt-credential')
    expect(mockNavigate).toHaveBeenCalledWith('/app/home', { replace: true })
    expect(onError).not.toHaveBeenCalled()
  })

  it('reports error when Google returns empty credential', async () => {
    mockAuthProviders.mockResolvedValue({
      google: { enabled: true, client_id: 'client-123.apps.googleusercontent.com' },
      demo: { enabled: true },
    })

    let capturedCallback: ((resp: { credential?: string }) => Promise<void>) | undefined
    window.google = {
      accounts: {
        id: {
          initialize: vi.fn((opts: Record<string, unknown>) => {
            capturedCallback = opts.callback as typeof capturedCallback
          }),
          renderButton: vi.fn(),
        },
      },
    }

    const onError = vi.fn()
    renderGoogleSignIn(onError)

    await waitFor(() => {
      expect(capturedCallback).toBeDefined()
    })

    await capturedCallback?.({})

    expect(mockLoginWithGoogle).not.toHaveBeenCalled()
    expect(onError).toHaveBeenCalledWith('Google sign-in could not be completed. Please try again.')
  })
})
