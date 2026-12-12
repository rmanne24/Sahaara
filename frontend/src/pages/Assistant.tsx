import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, Bot, CornerDownLeft, FileText, FileWarning, ShieldAlert, ShieldQuestion, Sparkles } from 'lucide-react'
import { BackLink } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/input'
import { Badge, EmptyState, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api, type PolicyAnswer } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { cn, formatTime } from '@/lib/utils'

const KNOWN_CLAUSE_TYPES = new Set([
  'coverage',
  'exclusion',
  'waiting_period',
  'limit',
  'documents_required',
  'condition',
  'general',
])

function clauseTypeKey(clauseType?: string | null): string {
  if (clauseType && KNOWN_CLAUSE_TYPES.has(clauseType)) {
    return `assistant.clauseType.${clauseType}`
  }
  return 'assistant.clauseType.general'
}

export default function Assistant() {
  const { t, lang } = useI18n()
  const queryClient = useQueryClient()
  const [question, setQuestion] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [live, setLive] = useState<PolicyAnswer[]>([])
  const bottomRef = useRef<HTMLDivElement>(null)

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]

  const historyQuery = useQuery({
    queryKey: ['exchanges', latest?.id],
    queryFn: () => api.exchanges(latest!.id),
    enabled: Boolean(latest?.id),
  })

  const statusQuery = useQuery({ queryKey: ['system-status'], queryFn: api.systemStatus })

  const ask = useMutation({
    mutationFn: (text: string) => api.ask(latest!.id, text, lang),
    onSuccess: (answer) => {
      setLive((current) => [...current, answer])
      setQuestion('')
      setError(null)
      void queryClient.invalidateQueries({ queryKey: ['exchanges', latest?.id] })
      void queryClient.invalidateQueries({ queryKey: ['claim', latest?.id] })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const messages: PolicyAnswer[] = [
    ...(historyQuery.data?.exchanges ?? []).filter(
      (exchange) => !live.some((item) => item.id === exchange.id),
    ),
    ...live,
  ]

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, ask.isPending])

  const suggestions = [
    'assistant.suggestion1',
    'assistant.suggestion2',
    'assistant.suggestion3',
    'assistant.suggestion4',
  ]

  if (claimsQuery.isLoading) return <LoadingBlock label={t('common.loading')} />

  if (!latest) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/home">{t('nav.home')}</BackLink>
        <EmptyState
          icon={<FileWarning className="h-6 w-6" aria-hidden="true" />}
          title={t('assistant.noPolicy')}
          description={t('claim.noClaimDesc')}
        />
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('assistant.title')}</h1>
          <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('assistant.subtitle')}</p>
        </div>
        {statusQuery.data?.llm.mode !== 'live' && (
          <Badge tone="neutral">
            <Sparkles className="h-3 w-3" aria-hidden="true" />
            {t('common.demo')}
          </Badge>
        )}
      </header>

      {statusQuery.data?.llm.mode !== 'live' && (
        <p className="rounded-2xl border border-line bg-cream px-4 py-3 text-xs leading-relaxed text-muted">
          {t('assistant.demoNote')}
        </p>
      )}

      <section
        aria-label={t('assistant.title')}
        className="hc-card min-h-[320px] rounded-3xl border border-line bg-white p-4 shadow-soft sm:p-6"
      >
        {historyQuery.isLoading && messages.length === 0 ? (
          <LoadingBlock label={t('assistant.historyLoading')} />
        ) : historyQuery.isError && messages.length === 0 ? (
          <div className="space-y-3 py-4">
            <ErrorNotice message={t('assistant.historyError')} />
            <Button type="button" variant="secondary" onClick={() => void historyQuery.refetch()}>
              {t('assistant.retry')}
            </Button>
          </div>
        ) : messages.length === 0 && !ask.isPending ? (
          <div className="flex flex-col items-center justify-center py-10 text-center">
            <span className="flex h-14 w-14 items-center justify-center rounded-full bg-mint text-primary">
              <ShieldQuestion className="h-7 w-7" aria-hidden="true" />
            </span>
            <p className="mt-4 max-w-md text-base text-muted hc-muted">{t('assistant.empty')}</p>
          </div>
        ) : (
          <ul className="space-y-5">
            {historyQuery.isError && (
              <li>
                <div className="space-y-2">
                  <ErrorNotice message={t('assistant.historyError')} />
                  <Button type="button" variant="secondary" onClick={() => void historyQuery.refetch()}>
                    {t('assistant.retry')}
                  </Button>
                </div>
              </li>
            )}
            {messages.map((message) => {
              const isRefusal = Boolean(message.refused_guarantee)
              const isNotFound = !message.grounded && !isRefusal
              const distinctDocCount = new Set(
                message.citations
                  .map((c) => c.document_id ?? c.document_name)
                  .filter((v): v is string => Boolean(v)),
              ).size
              return (
              <li key={message.id}>
                <div className="flex justify-end">
                  <p className="max-w-[85%] rounded-2xl rounded-br-md bg-primary px-4 py-2.5 text-base text-white">
                    {message.question}
                  </p>
                </div>
                <div className="mt-3 flex items-start gap-2.5">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-mint text-primary">
                    <Bot className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div
                      className={cn(
                        'rounded-2xl rounded-tl-md border px-4 py-3',
                        message.grounded
                          ? 'border-line bg-canvas'
                          : isRefusal
                            ? 'border-line bg-cream'
                            : 'border-[#F3DFC0] bg-[#FFFBF3]',
                      )}
                    >
                      <p className="whitespace-pre-wrap text-base leading-relaxed text-ink">
                        {message.answer}
                      </p>
                      {isRefusal && (
                        <p className="mt-2 flex items-center gap-1.5 text-xs font-semibold text-deep">
                          <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          {t('assistant.guaranteeRefused')}
                        </p>
                      )}
                      {isNotFound && (
                        <p className="mt-2 flex items-center gap-1.5 text-xs font-semibold text-[#8A5A12]">
                          <FileWarning className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          {t('assistant.notGrounded')}
                        </p>
                      )}
                    </div>

                    {message.citations.length > 0 && (
                      <div className="mt-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-primary">
                            <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                            {t('assistant.citations')}
                          </p>
                          {distinctDocCount > 1 && (
                            <span className="rounded-full border border-line bg-cream px-2.5 py-0.5 text-[11px] font-medium text-deep">
                              {t('assistant.multipleDocuments', { count: distinctDocCount })}
                            </span>
                          )}
                        </div>
                        <ul className="mt-2 space-y-2">
                          {message.citations.map((citation, index) => (
                            <li
                              key={`${citation.clause_id}-${index}`}
                              className="rounded-2xl border border-[#cfe5da] bg-mint/50 p-3"
                            >
                              <div className="flex flex-wrap items-center gap-2 text-xs font-semibold text-deep">
                                <span className="inline-flex items-center gap-1 rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold text-deep">
                                  <FileText className="h-3 w-3 text-primary" aria-hidden="true" />
                                  {citation.document_name || t('assistant.legacyDocument')}
                                </span>
                                <span className="rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-medium text-primary">
                                  {t(clauseTypeKey(citation.clause_type))}
                                </span>
                                <span>
                                  {t('assistant.section', { section: citation.section })}
                                </span>
                                <span className="text-muted">
                                  · {citation.heading}
                                </span>
                                <span className="rounded-full bg-white px-2 py-0.5 text-[11px] text-muted">
                                  {t('assistant.page', { page: citation.page })}
                                </span>
                              </div>
                              <blockquote className="mt-2 text-xs italic leading-relaxed text-muted">
                                “{citation.quote}”
                              </blockquote>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                    <p className="mt-2 text-[11px] text-muted">
                      {formatTime(message.created_at, lang)}
                    </p>
                  </div>
                </div>
              </li>
              )
            })}
            {ask.isPending && (
              <li className="flex items-center gap-2.5 text-sm text-muted" role="status">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-mint text-primary">
                  <Bot className="h-4 w-4 animate-pulse" aria-hidden="true" />
                </span>
                {t('assistant.thinking')}
              </li>
            )}
          </ul>
        )}
        <div ref={bottomRef} />
      </section>

      {error && <ErrorNotice message={error} />}

      <div className="flex flex-wrap gap-2">
        {suggestions.map((key) => (
          <button
            key={key}
            type="button"
            onClick={() => {
              setQuestion(t(key))
              ask.mutate(t(key))
            }}
            disabled={ask.isPending}
            className="rounded-full border border-line bg-white px-3.5 py-2 text-sm font-medium text-deep hover:bg-mint disabled:opacity-60"
          >
            {t(key)}
          </button>
        ))}
      </div>

      <form
        className="hc-card rounded-3xl border border-line bg-white p-3 shadow-soft sm:p-4"
        onSubmit={(event) => {
          event.preventDefault()
          if (question.trim().length < 3) return
          ask.mutate(question.trim())
        }}
      >
        <label htmlFor="assistant-question" className="sr-only">
          {t('assistant.placeholder')}
        </label>
        <Textarea
          id="assistant-question"
          rows={2}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder={t('assistant.placeholder')}
          className="border-0 focus:ring-0"
        />
        <div className="mt-2 flex items-center justify-between gap-3">
          <p className="text-xs text-muted">{t('assistant.disclaimer')}</p>
          <Button type="submit" loading={ask.isPending} disabled={question.trim().length < 3}>
            {t('common.ask')}
            <CornerDownLeft className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </form>
    </div>
  )
}
