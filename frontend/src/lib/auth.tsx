import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, type Session, type User } from '@/lib/api'
import { useI18n } from '@/lib/i18n'

type AuthValue = {
  user: User | null
  token: string | null
  loading: boolean
  login: (role: 'senior' | 'caregiver') => Promise<User>
  loginWithGoogle: (credential: string) => Promise<Session>
  logout: () => void
  refresh: () => Promise<void>
  updateProfile: (body: Record<string, unknown>) => Promise<User>
}

const AuthContext = createContext<AuthValue | null>(null)

function readUser(): User | null {
  try {
    const raw = localStorage.getItem('sahaara.user')
    return raw ? (JSON.parse(raw) as User) : null
  } catch {
    return null
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('sahaara.token'))
  const [user, setUser] = useState<User | null>(readUser)
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('sahaara.token')))
  const { setLang } = useI18n()

  const persist = useCallback(
    (session: Session) => {
      localStorage.setItem('sahaara.token', session.access_token)
      localStorage.setItem('sahaara.user', JSON.stringify(session.user))
      setToken(session.access_token)
      setUser(session.user)
      setLang(session.user.language)
    },
    [setLang],
  )

  const refresh = useCallback(async () => {
    if (!localStorage.getItem('sahaara.token')) {
      setLoading(false)
      return
    }
    try {
      const fresh = await api.me()
      localStorage.setItem('sahaara.user', JSON.stringify(fresh))
      setUser(fresh)
      setLang(fresh.language)
    } catch {
      localStorage.removeItem('sahaara.token')
      localStorage.removeItem('sahaara.user')
      setToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [setLang])

  useEffect(() => {
    void refresh()
  }, [refresh])

  useEffect(() => {
    const onUnauthorized = () => {
      localStorage.removeItem('sahaara.token')
      localStorage.removeItem('sahaara.user')
      setToken(null)
      setUser(null)
    }
    window.addEventListener('sahaara:unauthorized', onUnauthorized)
    return () => window.removeEventListener('sahaara:unauthorized', onUnauthorized)
  }, [])

  const login = useCallback(
    async (role: 'senior' | 'caregiver') => {
      const session = await api.login(role)
      persist(session)
      return session.user
    },
    [persist],
  )

  const loginWithGoogle = useCallback(
    async (credential: string) => {
      const session = await api.googleLogin(credential)
      persist(session)
      return session
    },
    [persist],
  )

  const logout = useCallback(() => {
    if (localStorage.getItem('sahaara.token')) {
      void api.logout().catch(() => {
        /* best-effort server revocation */
      })
    }
    localStorage.removeItem('sahaara.token')
    localStorage.removeItem('sahaara.user')
    setToken(null)
    setUser(null)
  }, [])

  const updateProfile = useCallback(
    async (body: Record<string, unknown>) => {
      const updated = await api.updateMe(body)
      localStorage.setItem('sahaara.user', JSON.stringify(updated))
      setUser(updated)
      if (updated.language) setLang(updated.language)
      return updated
    },
    [setLang],
  )

  const value = useMemo<AuthValue>(
    () => ({ user, token, loading, login, loginWithGoogle, logout, refresh, updateProfile }),
    [user, token, loading, login, loginWithGoogle, logout, refresh, updateProfile],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
