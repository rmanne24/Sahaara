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
      if (existing.dataset.loaded === 'true' && window.google?.accounts?.id) {
        resolve()
        return
      }
      existing.addEventListener('load', () => resolve(), { once: true })
      existing.addEventListener(
        'error',
        () => {
          scriptPromise = null
          reject(new Error('Google sign-in could not load.'))
        },
        { once: true },
      )
      return
    }
    const script = document.createElement('script')
    script.src = 'https://accounts.google.com/gsi/client'
    script.async = true
    script.defer = true
    script.dataset.sahaaraGoogle = 'true'
    script.addEventListener(
      'load',
      () => {
        script.dataset.loaded = 'true'
        resolve()
      },
      { once: true },
    )
    script.addEventListener(
      'error',
      () => {
        scriptPromise = null
        reject(new Error('Google sign-in could not load.'))
      },
      { once: true },
    )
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
  const tRef = useRef(t)
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'failed'>('idle')

  useEffect(() => {
    onErrorRef.current = onError
  }, [onError])

  useEffect(() => {
    tRef.current = t
  }, [t])

  const { data, isLoading, isError } = useQuery({
    queryKey: ['auth-providers'],
    queryFn: () => api.authProviders(),
    staleTime: 5 * 60 * 1000,
  })

  const clientId = data?.google.client_id ?? null
  const enabled = Boolean(data?.google.enabled && clientId)

  useEffect(() => {
    if (!enabled || !clientId || !holder.current) return
    let cancelled = false
    setStatus('loading')

    void loadGoogleScript()
      .then(() => {
        if (cancelled || !holder.current || !window.google?.accounts?.id) {
          if (!cancelled && !window.google?.accounts?.id) {
            setStatus('failed')
            onErrorRef.current?.(tRef.current('auth.googleFailed'))
          }
          return
        }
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
            } catch (error) {
              onErrorRef.current?.(
                error instanceof Error ? error.message : tRef.current('auth.googleFailed'),
              )
            }
          },
        })
        holder.current.innerHTML = ''
        window.google.accounts.id.renderButton(holder.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: 'signin_with',
          logo_alignment: 'left',
          width: Math.min(320, holder.current.clientWidth || 320),
        })
        setStatus('ready')
      })
      .catch((error: Error) => {
        if (cancelled) return
        setStatus('failed')
        onErrorRef.current?.(error.message)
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

  if (isError || !enabled) {
    return (
      <div className="rounded-2xl border border-dashed border-line bg-white px-5 py-4 text-center">
        <p className="text-sm font-semibold text-deep">{t('auth.googleTitle')}</p>
        <p className="mt-1 text-xs leading-relaxed text-muted">{t('auth.googleUnavailable')}</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col items-center gap-2">
      {(status === 'idle' || status === 'loading') && (
        <p className="text-center text-sm text-muted" role="status">
          {t('auth.googleLoading')}
        </p>
      )}
      <div ref={holder} className="flex min-h-11 justify-center" />
      {status === 'failed' && (
        <p className="text-xs text-muted">{t('auth.googleUnavailable')}</p>
      )}
      <p className="max-w-md text-center text-xs leading-relaxed text-muted">
        {t('auth.googleNote')}
      </p>
    </div>
  )
}
