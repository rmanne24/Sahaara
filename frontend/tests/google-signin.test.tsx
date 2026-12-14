import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { GoogleSignIn } from '@/components/GoogleSignIn'
import { AuthProvider } from '@/lib/auth'
import { I18nProvider } from '@/lib/i18n'
import { api } from '@/lib/api'

function renderGoogleSignIn() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <I18nProvider>
          <AuthProvider>
            <GoogleSignIn />
          </AuthProvider>
        </I18nProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('GoogleSignIn', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('shows unavailable notice when Google client_id is not configured', async () => {
    vi.spyOn(api, 'authProviders').mockResolvedValue({
      google: { enabled: false, client_id: null },
      demo: { enabled: true },
    })

    renderGoogleSignIn()

    await waitFor(() => {
      expect(screen.getByText(/Google sign-in is not switched on for this server/i)).toBeInTheDocument()
    })
  })

  it('mounts button holder and initializes GIS when Google is enabled', async () => {
    const initialize = vi.fn()
    const renderButton = vi.fn()
    window.google = {
      accounts: {
        id: { initialize, renderButton },
      },
    }
    vi.spyOn(api, 'authProviders').mockResolvedValue({
      google: { enabled: true, client_id: 'test-client-id.apps.googleusercontent.com' },
      demo: { enabled: true },
    })

    renderGoogleSignIn()

    await waitFor(() => {
      expect(initialize).toHaveBeenCalledWith(
        expect.objectContaining({
          client_id: 'test-client-id.apps.googleusercontent.com',
          ux_mode: 'popup',
        }),
      )
      expect(renderButton).toHaveBeenCalled()
    })
  })
})
