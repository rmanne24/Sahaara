import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import {
  Bot,
  ClipboardList,
  FileText,
  FolderOpen,
  Home,
  KeyRound,
  LogOut,
  Menu,
  ShieldCheck,
  Users,
  X,
} from 'lucide-react'
import { Brand } from '@/components/Brand'
import { AccessibilityMenu, LanguageSwitcher } from '@/components/Preferences'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'
import { useI18n } from '@/lib/i18n'
import { cn, initials } from '@/lib/utils'

type NavItem = { to: string; key: string; icon: React.ElementType; end?: boolean }

const SENIOR_NAV: NavItem[] = [
  { to: '/app/home', key: 'nav.home', icon: Home },
  { to: '/app/claim', key: 'nav.claim', icon: ShieldCheck },
  { to: '/app/documents', key: 'nav.documents', icon: FolderOpen },
  { to: '/app/assistant', key: 'nav.assistant', icon: Bot },
  { to: '/app/family', key: 'nav.family', icon: Users },
]

const CAREGIVER_NAV: NavItem[] = [
  { to: '/caregiver/overview', key: 'nav.overview', icon: Home },
  { to: '/caregiver/claims', key: 'nav.assistedClaims', icon: ClipboardList },
  { to: '/caregiver/documents', key: 'nav.documents', icon: FileText },
  { to: '/caregiver/permissions', key: 'nav.permissions', icon: KeyRound },
  { to: '/caregiver/activity', key: 'nav.activity', icon: ShieldCheck },
]

function AccountMenu() {
  const { user, logout } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)

  if (!user) return null

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        aria-haspopup="menu"
        className="flex h-10 items-center gap-2 rounded-full border border-line bg-white pl-1 pr-3 text-left hover:bg-cream"
      >
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-xs font-bold text-white">
          {initials(user.full_name)}
        </span>
        <span className="hidden text-sm font-semibold text-deep sm:block">{user.full_name.split(' ')[0]}</span>
      </button>
      {open && (
        <div
          role="menu"
          className="absolute right-0 z-40 mt-2 w-60 rounded-2xl border border-line bg-white p-2 shadow-lift"
        >
          <div className="px-3 py-2">
            <p className="text-sm font-bold text-ink">{user.full_name}</p>
            <p className="text-xs text-muted">{user.email}</p>
            <p className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-primary">
              {user.role === 'senior' ? t('nav.seniorMode') : t('nav.caregiverMode')}
            </p>
          </div>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              logout()
              navigate('/')
            }}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-deep hover:bg-mint"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            {t('nav.logout')}
          </button>
        </div>
      )}
    </div>
  )
}

function Shell({
  nav,
  homePath,
  title,
}: {
  nav: NavItem[]
  homePath: string
  title: string
}) {
  const { t } = useI18n()
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <div className="min-h-screen bg-canvas">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-xl focus:bg-primary focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-line bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between gap-3 px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-line text-deep lg:hidden"
              onClick={() => setMenuOpen((value) => !value)}
              aria-label={menuOpen ? t('common.close') : title}
              aria-expanded={menuOpen}
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <Brand to={homePath} />
          </div>

          <div className="flex items-center gap-2">
            <div className="hidden sm:block">
              <LanguageSwitcher />
            </div>
            <div className="sm:hidden">
              <LanguageSwitcher compact />
            </div>
            <AccessibilityMenu />
            <AccountMenu />
          </div>
        </div>

        {menuOpen && (
          <nav className="border-t border-line bg-white px-4 py-3 lg:hidden" aria-label={title}>
            <ul className="grid gap-1">
              {nav.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={() => setMenuOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        'flex items-center gap-3 rounded-xl px-3 py-3 text-base font-semibold',
                        isActive ? 'bg-mint text-deep' : 'text-muted hover:bg-cream',
                      )
                    }
                  >
                    <item.icon className="h-5 w-5" aria-hidden="true" />
                    {t(item.key)}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </header>

      <div className="mx-auto flex max-w-[1240px] gap-8 px-4 pb-28 pt-6 sm:px-6 lg:pb-12">
        <aside className="hidden w-60 shrink-0 lg:block">
          <nav aria-label={title} className="sticky top-24 space-y-1">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 rounded-2xl px-4 py-3 text-base font-semibold transition-colors',
                    isActive
                      ? 'bg-white text-deep shadow-soft ring-1 ring-line'
                      : 'text-muted hover:bg-white/70 hover:text-deep',
                  )
                }
              >
                <item.icon className="h-5 w-5" aria-hidden="true" />
                {t(item.key)}
              </NavLink>
            ))}
            <div className="mt-6 rounded-2xl border border-line bg-cream/70 p-4">
              <p className="text-sm font-semibold text-deep">Sahaara</p>
              <p className="mt-1 text-xs leading-relaxed text-muted">
                {t('landing.disclaimer').split('.')[0]}.
              </p>
            </div>
          </nav>
        </aside>

        <main id="main-content" className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>

      <nav
        aria-label={title}
        className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/98 backdrop-blur lg:hidden"
      >
        <ul className="mx-auto grid max-w-lg grid-cols-5">
          {nav.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    'flex min-h-[64px] flex-col items-center justify-center gap-1 px-1 py-2 text-[11px] font-semibold',
                    isActive ? 'text-primary' : 'text-muted',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={cn(
                        'flex h-8 w-8 items-center justify-center rounded-full',
                        isActive ? 'bg-mint' : '',
                      )}
                    >
                      <item.icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="text-center leading-tight">{t(item.key)}</span>
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}

export function SeniorShell() {
  const { t } = useI18n()
  return <Shell nav={SENIOR_NAV} homePath="/app/home" title={t('nav.seniorMode')} />
}

export function CaregiverShell() {
  const { t } = useI18n()
  return <Shell nav={CAREGIVER_NAV} homePath="/caregiver/overview" title={t('nav.caregiverMode')} />
}

export function BackLink({ to, children }: { to: string; children: React.ReactNode }) {
  return (
    <Link
      to={to}
      className="inline-flex items-center gap-2 text-sm font-semibold text-primary hover:text-deep"
    >
      <span aria-hidden="true">←</span>
      {children}
    </Link>
  )
}

export function SignOutButton() {
  const { logout } = useAuth()
  const { t } = useI18n()
  const navigate = useNavigate()
  return (
    <Button
      variant="outline"
      onClick={() => {
        logout()
        navigate('/')
      }}
    >
      <LogOut className="h-4 w-4" aria-hidden="true" />
      {t('nav.logout')}
    </Button>
  )
}
