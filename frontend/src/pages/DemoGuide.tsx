import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  ArrowRight,
  Check,
  ClipboardCopy,
  Download,
  FileText,
  HeartHandshake,
  LogIn,
  ShieldCheck,
  Sparkles,
  User,
} from 'lucide-react'
import { Brand } from '@/components/Brand'
import { LanguageSwitcher } from '@/components/Preferences'
import { Button } from '@/components/ui/button'
import { ErrorNotice } from '@/components/ui/misc'
import { api, type DemoGuide as DemoGuideData } from '@/lib/api'
import { useAuth } from '@/lib/auth'

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 border-b border-line py-3 last:border-b-0 sm:flex-row sm:items-baseline sm:gap-4">
      <dt className="w-44 shrink-0 text-xs font-bold uppercase tracking-wide text-muted">{label}</dt>
      <dd className="text-base font-semibold text-ink">{value}</dd>
    </div>
  )
}

function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      onClick={() => {
        void navigator.clipboard
          ?.writeText(text)
          .then(() => {
            setCopied(true)
            setTimeout(() => setCopied(false), 1800)
          })
          .catch(() => setCopied(false))
      }}
      className="inline-flex items-center gap-1.5 rounded-full border border-line bg-white px-3 py-1.5 text-xs font-semibold text-deep hover:bg-mint"
    >
      {copied ? (
        <Check className="h-3.5 w-3.5" aria-hidden="true" />
      ) : (
        <ClipboardCopy className="h-3.5 w-3.5" aria-hidden="true" />
      )}
      {copied ? 'Copied' : label}
    </button>
  )
}

export default function DemoGuide() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState<string | null>(null)

  const { data, isLoading, isError, refetch } = useQuery<DemoGuideData>({
    queryKey: ['demo-guide'],
    queryFn: () => api.demoGuide(),
    staleTime: 60 * 1000,
  })

  async function signInAs(role: 'senior' | 'caregiver', route?: string) {
    setError(null)
    setBusy(route ?? role)
    try {
      const account = await login(role)
      navigate(route ?? (account.role === 'caregiver' ? '/caregiver/overview' : '/app/home'), {
        replace: true,
      })
    } catch (signInError) {
      setError(signInError instanceof Error ? signInError.message : 'Sign-in failed.')
    } finally {
      setBusy(null)
    }
  }

  function openStep(route: string, role: 'senior' | 'caregiver') {
    if (user?.role === role) {
      navigate(route)
      return
    }
    void signInAs(role, route)
  }

  const prefilled = (data?.prefilled ?? {}) as Record<string, string>

  return (
    <div className="min-h-screen bg-cream text-ink">
      <header className="sticky top-0 z-30 border-b border-line/70 bg-cream/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Brand />
          <div className="flex items-center gap-2">
            <LanguageSwitcher compact />
            <Link
              to="/login"
              className="inline-flex min-h-10 items-center gap-2 rounded-full bg-primary px-4 text-sm font-semibold text-white hover:bg-deep"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              Sign in
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-[#cfe5da] bg-white px-3 py-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-primary">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Guided demonstration
          </span>
          <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-deep sm:text-5xl">
            Everything in the demo, in one place
          </h1>
          <p className="mt-4 text-lg leading-relaxed text-muted">
            Every account, document, policy clause and amount below is fictional and already
            loaded. Sign in with one click, or follow the walkthrough to show the whole story —
            voice intake, document reading, the date conflict, policy answers and the draft claim
            pack.
          </p>
        </div>

        {error && (
          <div className="mt-6">
            <ErrorNotice message={error} />
          </div>
        )}

        {isLoading && <p className="mt-10 text-base text-muted">Loading the demo case…</p>}

        {isError && (
          <div className="mt-10 rounded-2xl border border-line bg-white p-6">
            <p className="text-base font-semibold text-deep">
              The demo guide needs the backend to be running.
            </p>
            <p className="mt-1 text-sm text-muted">
              Start it with <code className="rounded bg-cream px-1.5 py-0.5">python -m uvicorn app.main:app --port 8000</code>{' '}
              from the backend folder, then try again.
            </p>
            <Button className="mt-4" variant="outline" onClick={() => void refetch()}>
              Try again
            </Button>
          </div>
        )}

        {data && (
          <>
            <section className="mt-10">
              <h2 className="text-2xl font-extrabold tracking-tight text-deep">The two accounts</h2>
              <p className="mt-1 text-base text-muted">
                No password needed. Both people see the same claim through different permissions.
              </p>
              <div className="mt-5 grid gap-5 md:grid-cols-2">
                {data.personas.map((persona) => (
                  <article
                    key={persona.id}
                    className="flex flex-col rounded-3xl border border-line bg-white p-6 shadow-soft"
                  >
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-mint text-primary">
                      {persona.role === 'senior' ? (
                        <User className="h-5 w-5" aria-hidden="true" />
                      ) : (
                        <HeartHandshake className="h-5 w-5" aria-hidden="true" />
                      )}
                    </span>
                    <h3 className="mt-4 text-xl font-bold text-ink">{persona.full_name}</h3>
                    <p className="text-sm font-semibold text-primary">
                      {persona.role === 'senior' ? 'Senior · claim owner' : 'Caregiver · permission-scoped'}
                    </p>
                    <p className="mt-2 flex-1 text-sm leading-relaxed text-muted">
                      {persona.description}
                    </p>
                    <div className="mt-4 flex flex-wrap items-center gap-2">
                      <code className="rounded-full bg-cream px-3 py-1 text-xs text-deep">
                        {persona.email}
                      </code>
                      <CopyButton text={persona.email} label="Copy email" />
                    </div>
                    <Button
                      className="mt-5"
                      size="lg"
                      loading={busy === persona.role}
                      onClick={() => void signInAs(persona.role)}
                    >
                      Continue as {persona.full_name.split(' ')[0]}
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </article>
                ))}
              </div>
            </section>

            <section className="mt-12 rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-2xl font-extrabold tracking-tight text-deep">
                    Pre-filled claim information
                  </h2>
                  <p className="mt-1 text-sm text-muted">
                    Exactly what the database holds when the demo starts.
                  </p>
                </div>
                {data.claim && (
                  <span className="rounded-full bg-mint px-3 py-1 text-xs font-bold text-deep">
                    {data.claim.reference} · step {data.claim.stage} of 5
                  </span>
                )}
              </div>
              <dl className="mt-4">
                <InfoRow label="Claimant" value={prefilled.claimant ?? '—'} />
                <InfoRow label="Hospital" value={prefilled.hospital ?? '—'} />
                <InfoRow label="Hospital stay" value={prefilled.stay ?? '—'} />
                <InfoRow label="Policy" value={prefilled.policy ?? '—'} />
                <InfoRow label="Hospital bill" value={prefilled.bill ?? '—'} />
                <InfoRow label="Readiness" value={prefilled.readiness ?? '—'} />
                <InfoRow label="Caregiver" value={prefilled.caregiver ?? '—'} />
                {data.claim && (
                  <>
                    <InfoRow label="Diagnosis" value={data.claim.diagnosis ?? '—'} />
                    <InfoRow label="Bill number" value={data.claim.bill_number ?? '—'} />
                    <InfoRow
                      label="Admission / discharge"
                      value={`${data.claim.admission_date ?? '—'} → ${data.claim.discharge_date ?? '—'}`}
                    />
                  </>
                )}
              </dl>
              <div className="mt-4 rounded-2xl bg-cream p-4">
                <p className="text-xs font-bold uppercase tracking-wide text-muted">
                  Blocking issues to fix in the demo
                </p>
                <ul className="mt-2 flex flex-wrap gap-2">
                  {((prefilled.blocking_issues as unknown as string[]) ?? []).map((issue) => (
                    <li
                      key={issue}
                      className="rounded-full border border-line bg-white px-3 py-1 text-xs font-semibold text-deep"
                    >
                      {issue.replaceAll('_', ' ')}
                    </li>
                  ))}
                </ul>
              </div>
            </section>

            <section className="mt-12 grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
              <div className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
                <h2 className="text-2xl font-extrabold tracking-tight text-deep">
                  Documents already uploaded
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Real files, generated for the demo. One bill is deliberately blurred.
                </p>
                <ul className="mt-4 space-y-3">
                  {data.documents.map((document) => (
                    <li
                      key={document.id}
                      className="flex items-start gap-3 rounded-2xl border border-line bg-canvas p-3"
                    >
                      <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-mint text-primary">
                        <FileText className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-ink">
                          {document.original_filename}
                        </p>
                        <p className="text-xs text-muted">
                          {document.doc_type_label} · {document.field_count} fields read
                          {document.is_unreadable ? ' · deliberately unreadable' : ''}
                        </p>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${
                          document.is_unreadable
                            ? 'bg-amber-100 text-amber-900'
                            : 'bg-mint text-deep'
                        }`}
                      >
                        {document.status}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
                <h2 className="text-2xl font-extrabold tracking-tight text-deep">
                  Questions to try
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Answers cite the clause, page and quote. The last one is refused on purpose.
                </p>
                <ul className="mt-4 space-y-3">
                  {data.sample_questions.map((item) => (
                    <li key={item.question} className="rounded-2xl border border-line bg-canvas p-3">
                      <p className="text-sm font-semibold text-ink">“{item.question}”</p>
                      <p className="mt-0.5 text-xs text-muted">{item.note}</p>
                      <div className="mt-2">
                        <CopyButton text={item.question} label="Copy question" />
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            </section>

            <section className="mt-12 rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
              <h2 className="text-2xl font-extrabold tracking-tight text-deep">
                Demo walkthrough
              </h2>
              <p className="mt-1 text-sm text-muted">
                Eight stops, in order. Each button takes you there, signing in as the right person
                if needed.
              </p>
              <ol className="mt-5 grid gap-4 md:grid-cols-2">
                {data.walkthrough.map((step, index) => (
                  <li
                    key={step.title}
                    className="flex flex-col rounded-2xl border border-line bg-canvas p-4"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="text-base font-bold text-ink">
                        {index + 1}. {step.title}
                      </h3>
                      <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-primary">
                        {step.role}
                      </span>
                    </div>
                    <p className="mt-1 flex-1 text-sm leading-relaxed text-muted">{step.body}</p>
                    <button
                      type="button"
                      onClick={() => openStep(step.route, step.role)}
                      disabled={busy === step.route}
                      className="mt-3 inline-flex w-fit items-center gap-1.5 rounded-full border border-line bg-white px-3 py-1.5 text-xs font-semibold text-deep hover:bg-mint disabled:opacity-60"
                    >
                      {busy === step.route ? 'Opening…' : 'Open this step'}
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ol>
            </section>

            <section className="mt-12 grid gap-6 lg:grid-cols-2">
              <div className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
                <h2 className="text-xl font-extrabold tracking-tight text-deep">
                  Policy, in the demo
                </h2>
                <p className="mt-1 text-sm text-muted">
                  Ten fictional clauses. Answers must name one of these.
                </p>
                <div className="mt-4 space-y-2">
                  {data.policy_clauses.map((clause) => (
                    <details
                      key={`${clause.section}-${clause.page}`}
                      className="rounded-2xl border border-line bg-canvas p-3"
                    >
                      <summary className="cursor-pointer text-sm font-semibold text-deep">
                        {clause.section} · {clause.heading}{' '}
                        <span className="font-normal text-muted">(page {clause.page})</span>
                      </summary>
                      <p className="mt-2 text-sm leading-relaxed text-muted">{clause.text}</p>
                    </details>
                  ))}
                </div>
              </div>

              <div className="flex flex-col gap-6">
                <div className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
                  <h2 className="text-xl font-extrabold tracking-tight text-deep">
                    Take the project with you
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-muted">
                    Download the complete source as a zip and open the folder in any IDE. It
                    excludes virtual environments, installed packages and the local database, so
                    it stays small; the run steps recreate them.
                  </p>
                  <a
                    href="/sahaara-demo.zip"
                    download
                    className="mt-4 inline-flex min-h-11 items-center gap-2 rounded-2xl bg-primary px-5 text-sm font-semibold text-white hover:bg-deep"
                  >
                    <Download className="h-4 w-4" aria-hidden="true" />
                    Download sahaara-demo.zip
                  </a>
                  <p className="mt-3 text-xs text-muted">
                    Then read RUN_DEMO.md and follow the two commands for the backend and the
                    frontend.
                  </p>
                </div>

                <div className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8">
                  <h2 className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-deep">
                    <ShieldCheck className="h-5 w-5 text-primary" aria-hidden="true" />
                    What this demo does not do
                  </h2>
                  <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
                    <li>It never submits a claim to an insurer.</li>
                    <li>It never promises that a claim will be approved.</li>
                    <li>Email and SMS delivery is simulated with on-screen codes.</li>
                    <li>Every person, hospital and amount is fictional.</li>
                  </ul>
                  <p className="mt-3 text-xs leading-relaxed text-muted">{data.disclaimer}</p>
                </div>
              </div>
            </section>
          </>
        )}
      </main>

      <footer className="border-t border-line bg-white py-8">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <Brand />
          <Link to="/login" className="font-semibold text-primary hover:text-deep">
            Go to sign-in
          </Link>
        </div>
      </footer>
    </div>
  )
}
