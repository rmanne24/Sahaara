import { Link } from 'react-router-dom'
import { ArrowUpRight, Bot, FolderOpen, ShieldCheck, Users } from 'lucide-react'
import { useI18n } from '@/lib/i18n'

const ACTIONS = [
  { to: '/app/documents', icon: FolderOpen, title: 'home.quickDocuments', desc: 'home.quickDocumentsDesc' },
  { to: '/app/assistant', icon: Bot, title: 'home.quickAssistant', desc: 'home.quickAssistantDesc' },
  { to: '/app/claim', icon: ShieldCheck, title: 'home.quickClaim', desc: 'home.quickClaimDesc' },
  { to: '/app/family', icon: Users, title: 'home.quickFamily', desc: 'home.quickFamilyDesc' },
]

export function QuickActions() {
  const { t } = useI18n()
  return (
    <ul className="grid grid-cols-2 gap-3 sm:gap-4">
      {ACTIONS.map((action) => (
        <li key={action.to}>
          <Link
            to={action.to}
            className="group flex h-full min-h-[132px] flex-col justify-between rounded-3xl border border-line bg-white p-5 shadow-soft transition-all hover:-translate-y-0.5 hover:border-[#cfe5da] hover:shadow-lift"
          >
            <span className="flex items-center justify-between">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-mint text-primary">
                <action.icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <ArrowUpRight
                className="h-4 w-4 text-muted transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                aria-hidden="true"
              />
            </span>
            <span className="mt-4 block">
              <span className="block text-base font-bold text-ink">{t(action.title)}</span>
              <span className="mt-1 block text-sm leading-snug text-muted hc-muted">{t(action.desc)}</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
