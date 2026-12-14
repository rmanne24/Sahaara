import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'

type GoogleCredentialResponse = { credential?: string; select_by?: string }

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (options: Record<string, unknown>) => void
          renderButton: (parent: HTMLElement, options: Record<string, unknown>) => void
        }
      }
    }
  }
}

let scriptPromise: Promise<void> | null = null

function loadGoogleScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve()
  if (scriptPromise) return scriptPromise
  scriptPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-sahaara-google]')
    if (existing) {
      existing.addEventListener('load', () => resolve())
      existing.addEventListener('error', () => {
        scriptPromise = null
        reject(new Error('Google sign-in could not load.'))
      })
      return
    }
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.defer = true
    script.dataset.sahaaraGoogle = 'true'
    script.addEventListener('load', () => resolve())
    script.addEventListener('error', () => {
      scriptPromise = null
      reject(new Error('Google sign-in could not load.'))
    })
    document.head.appendChild(script)
  })
  return scriptPromise
}

/**
 * Renders Google's own "Sign in with Google" button when the server has a
 * GOOGLE_CLIENT_ID configured. Otherwise it explains what is missing, so the
 * demo accounts below remain the way in.
 */
export function GoogleSignIn({ onError }: { onError?: (message: string) => void }) {
  const { t } = useI18n()
  const { loginWithGoogle } = useAuth()
  const navigate = useNavigate()
  const holder = useRef<HTMLDivElement | null>(null)
  const onErrorRef = useRef(onError)
  onErrorRef.current = onError
  const tRef = useRef(t)
  tRef.current = t
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'failed'>('idle')

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['auth-providers'],
    queryFn: () => api.authProviders(),
    staleTime: 5 * 60 * 1000,
    retry: 1,
  })

  const clientId = data?.google.client_id ?? null
  const enabled = Boolean(data?.google.enabled && clientId)

  useEffect(() => {
    if (!enabled || !clientId || !holder.current) return
    let cancelled = false
    setStatus('loading')

    void loadGoogleScript()
      .then(() => {
        if (cancelled || !holder.current || !window.google?.accounts?.id) return
        holder.current.innerHTML = ''
        window.google.accounts.id.initialize({
          client_id: clientId,
          ux_mode: 'popup',
          callback: async (response: GoogleCredentialResponse) => {
            if (!response.credential) {
              onErrorRef.current?.(tRef.current('auth.googleFailed'))
              return
            }
            try {
              const session = await loginWithGoogle(response.credential)
              navigate(
                session.user.role === 'caregiver' ? '/caregiver/overview' : '/app/home',
                { replace: true },
              )
            } catch (err) {
              onErrorRef.current?.(err instanceof Error ? err.message : tRef.current('auth.googleFailed'))
            }
          },
        })
        window.google.accounts.id.renderButton(holder.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: 'signin_with',
          logo_alignment: 'left',
          width: 320,
        })
        setStatus('ready')
      })
      .catch((err: Error) => {
        if (cancelled) return
        setStatus('failed')
        onErrorRef.current?.(err.message)
      })

    return () => {
      cancelled = true
    }
  }, [clientId, enabled, loginWithGoogle, navigate])

  if (isLoading) {
    return (
      <p className="text-center text-sm text-muted" role="status">
        {t('auth.googleLoading')}
      </p>
    )
  }

  if (isError) {
    return (
      <div className="rounded-2xl border border-dashed border-line bg-white px-5 py-4 text-center">
        <p className="text-sm font-semibold text-deep">{t('auth.googleTitle')}</p>
        <p className="mt-1 text-xs leading-relaxed text-muted">
          {error instanceof Error ? error.message : t('auth.googleUnavailable')}
        </p>
      </div>
    )
  }

  if (!enabled) {
    return (
      <div className="rounded-2xl border border-dashed border-line bg-white px-5 py-4 text-center">
        <p className="text-sm font-semibold text-deep">{t('auth.googleTitle')}</p>
        <p className="mt-1 text-xs leading-relaxed text-muted">{t('auth.googleUnavailable')}</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col items-center gap-2">
      <div ref={holder} className="flex min-h-11 justify-center" />
      {status === 'loading' && (
        <p className="text-center text-xs text-muted" role="status">
          {t('auth.googleLoading')}
        </p>
      )}
      {status === 'failed' && (
        <p className="text-xs text-muted">{t('auth.googleUnavailable')}</p>
      )}
      <p className="max-w-md text-center text-xs leading-relaxed text-muted">
        {t('auth.googleNote')}
      </p>
    </div>
  )
}
