import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, Loader2, Mic, MicOff, Sparkles, Square } from 'lucide-react'
import { api, type Claim, type Transcription } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { useAuth } from '@/lib/auth'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/input'
import { cn } from '@/lib/utils'

type Phase = 'idle' | 'requesting' | 'recording' | 'transcribing' | 'review'

const WAVE_BARS = [0.4, 0.75, 0.5, 1, 0.6, 0.85, 0.45, 0.7]

export function VoiceCard({ onCreated }: { onCreated?: (claim: Claim) => void }) {
  const { t, lang } = useI18n()
  const { user } = useAuth()
  const queryClient = useQueryClient()

  const [phase, setPhase] = useState<Phase>('idle')
  const [error, setError] = useState<string | null>(null)
  const [seconds, setSeconds] = useState(0)
  const [liveText, setLiveText] = useState('')
  const [transcription, setTranscription] = useState<Transcription | null>(null)
  const [draft, setDraft] = useState('')

  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<BlobPart[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)
  const recognitionRef = useRef<{ stop: () => void; start: () => void } | null>(null)

  const supportsRecording =
    typeof navigator !== 'undefined' &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof MediaRecorder !== 'undefined'

  const cleanup = () => {
    if (timerRef.current) window.clearInterval(timerRef.current)
    timerRef.current = null
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    try {
      recognitionRef.current?.stop()
    } catch {
      /* recognition may already be stopped */
    }
    recognitionRef.current = null
  }

  useEffect(() => cleanup, [])

  const transcribe = useMutation({
    mutationFn: (blob: Blob | null) => api.transcribe(blob, lang),
    onSuccess: (result) => {
      setTranscription(result)
      setDraft(result.transcript)
      setPhase('review')
      setLiveText('')
    },
    onError: (mutationError: Error) => {
      setError(mutationError.message)
      setPhase('idle')
    },
  })

  const createClaim = useMutation({
    mutationFn: () =>
      api.createClaim({
        language: lang,
        transcript: draft.trim(),
        hospital_name: transcription?.intake?.hospital_name ?? null,
        discharge_date: transcription?.intake?.discharge_date ?? null,
        source: 'voice',
        confirm: true,
      }),
    onSuccess: (claim) => {
      setPhase('idle')
      setTranscription(null)
      setDraft('')
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
      void queryClient.invalidateQueries({ queryKey: ['claim', claim.id] })
      onCreated?.(claim)
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const startTimer = () => {
    setSeconds(0)
    timerRef.current = window.setInterval(() => setSeconds((value) => value + 1), 1000)
  }

  const startRecording = async () => {
    setError(null)
    if (!supportsRecording) {
      setError(t('home.micUnsupported'))
      return
    }
    setPhase('requesting')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      streamRef.current = stream
      const recorder = new MediaRecorder(stream)
      recorderRef.current = recorder
      chunksRef.current = []
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data)
      }
      recorder.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        cleanup()
        if (blob.size < 200) {
          setError(t('home.micUnsupported'))
          setPhase('idle')
          return
        }
        setPhase('transcribing')
        transcribe.mutate(blob)
      }
      recorder.start()
      setPhase('recording')
      startTimer()

      // Live words where the browser supports speech recognition.
      const Recognition =
        (window as unknown as { SpeechRecognition?: new () => never; webkitSpeechRecognition?: new () => never })
          .SpeechRecognition ??
        (window as unknown as { webkitSpeechRecognition?: new () => never }).webkitSpeechRecognition
      if (Recognition) {
        try {
          const recognition = new Recognition() as unknown as {
            lang: string
            continuous: boolean
            interimResults: boolean
            onresult: (event: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void
            start: () => void
            stop: () => void
          }
          recognition.lang = lang === 'te' ? 'te-IN' : lang === 'hi' ? 'hi-IN' : 'en-IN'
          recognition.continuous = true
          recognition.interimResults = true
          recognition.onresult = (event) => {
            let text = ''
            for (let index = event.resultIndex; index < event.results.length; index += 1) {
              text += event.results[index][0].transcript
            }
            setLiveText(text.trim())
          }
          recognition.start()
          recognitionRef.current = recognition
        } catch {
          /* live captions are optional */
        }
      }
    } catch {
      setPhase('idle')
      setError(t('home.micDenied'))
    }
  }

  const stopRecording = () => {
    try {
      recognitionRef.current?.stop()
    } catch {
      /* ignore */
    }
    recorderRef.current?.stop()
    if (phase === 'recording') setPhase('transcribing')
  }

  const useDemo = () => {
    setError(null)
    setPhase('transcribing')
    transcribe.mutate(null)
  }

  const reset = () => {
    setTranscription(null)
    setDraft('')
    setError(null)
    setLiveText('')
    setPhase('idle')
  }

  const busy = phase === 'requesting' || phase === 'transcribing' || createClaim.isPending

  return (
    <section
      aria-labelledby="voice-title"
      className="hc-card relative overflow-hidden rounded-[2rem] border border-line bg-white p-6 text-center shadow-soft sm:p-10"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-mint/70 blur-2xl"
      />
      <div className="relative">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-mint px-3 py-1 text-xs font-semibold text-deep">
          <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
          {t('home.speakIn')}
        </span>
        <h1 id="voice-title" className="mt-5 text-3xl font-extrabold tracking-tight text-deep sm:text-4xl">
          {t('home.voiceTitle')}
        </h1>
        <p className="mx-auto mt-2 max-w-md text-lg text-muted hc-muted">{t('home.voiceSub')}</p>

        <div className="relative mx-auto mt-8 flex h-48 w-48 items-center justify-center">
          {phase === 'recording' && (
            <>
              <span className="absolute inset-0 animate-pulse-ring rounded-full bg-primary/30" aria-hidden="true" />
              <span
                aria-hidden="true"
                className="absolute inset-3 animate-pulse-ring rounded-full bg-primary/20"
                style={{ animationDelay: '0.6s' }}
              />
            </>
          )}
          <button
            type="button"
            onClick={phase === 'recording' ? stopRecording : startRecording}
            disabled={busy}
            aria-label={phase === 'recording' ? t('home.stop') : t('home.tapToSpeak')}
            aria-pressed={phase === 'recording'}
            className={cn(
              'relative z-10 flex h-40 w-40 flex-col items-center justify-center gap-2 rounded-full text-white shadow-lift transition-all',
              phase === 'recording'
                ? 'bg-danger hover:bg-[#b53f3f]'
                : 'bg-primary hover:bg-deep disabled:opacity-80',
            )}
          >
            {busy ? (
              <Loader2 className="h-14 w-14 animate-spin" aria-hidden="true" />
            ) : phase === 'recording' ? (
              <Square className="h-12 w-12" aria-hidden="true" />
            ) : (
              <Mic className="h-14 w-14" aria-hidden="true" />
            )}
            <span className="px-4 text-sm font-semibold">
              {phase === 'recording'
                ? t('home.stop')
                : phase === 'transcribing'
                  ? t('home.processing')
                  : phase === 'requesting'
                    ? t('common.loading')
                    : t('home.tapToSpeak')}
            </span>
          </button>
        </div>

        {phase === 'recording' && (
          <div className="mt-4 flex flex-col items-center gap-2" aria-live="polite">
            <div className="flex h-8 items-end gap-1" aria-hidden="true">
              {WAVE_BARS.map((height, index) => (
                <span
                  key={index}
                  className="w-1.5 animate-wave rounded-full bg-primary/70"
                  style={{ height: `${height * 100}%`, animationDelay: `${index * 0.08}s` }}
                />
              ))}
            </div>
            <p className="text-sm font-semibold text-primary">
              {t('home.listening')} {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
            </p>
            {liveText && <p className="max-w-md text-sm italic text-muted">“{liveText}”</p>}
          </div>
        )}

        {phase === 'transcribing' && (
          <p className="mt-4 text-sm font-semibold text-primary" aria-live="polite">
            {t('home.processing')}
          </p>
        )}

        <p className="mt-4 text-base font-medium text-muted hc-muted">{t('home.speakIn')}</p>

        {error && (
          <div
            role="alert"
            className="mx-auto mt-5 flex max-w-lg items-start gap-2 rounded-2xl border border-[#F1D2D2] bg-[#FBEAEA] px-4 py-3 text-left text-sm text-danger"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <p>{error}</p>
          </div>
        )}

        {!supportsRecording && (
          <p className="mx-auto mt-4 max-w-md text-sm text-muted">{t('home.micUnsupported')}</p>
        )}

        {phase !== 'review' && (
          <button
            type="button"
            onClick={useDemo}
            disabled={busy}
            className="mt-5 inline-flex items-center gap-2 rounded-full border border-line bg-cream px-4 py-2 text-sm font-semibold text-deep hover:bg-white disabled:opacity-60"
          >
            <MicOff className="h-4 w-4" aria-hidden="true" />
            {t('home.demoInstead')}
          </button>
        )}

        {phase === 'review' && transcription && (
          <div className="mx-auto mt-6 max-w-2xl rounded-3xl border border-line bg-canvas p-5 text-left">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-ink">{t('home.transcriptTitle')}</h2>
              <span className="inline-flex items-center gap-1 rounded-full border border-line bg-white px-3 py-1 text-xs font-semibold text-muted">
                {transcription.is_demo ? t('common.demo') : t('common.language')}
              </span>
            </div>
            <p className="mt-1 text-sm text-muted hc-muted">{t('home.transcriptNote')}</p>

            <label className="sr-only" htmlFor="voice-transcript">
              {t('home.transcriptTitle')}
            </label>
            <Textarea
              id="voice-transcript"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              rows={4}
              className="mt-3"
            />

            {transcription.notice && (
              <p className="mt-2 rounded-xl bg-[#FFFBF3] px-3 py-2 text-xs leading-relaxed text-[#8A5A12]">
                {transcription.is_demo ? t('home.demoTranscript') : transcription.notice}
              </p>
            )}

            {transcription.intake?.hospital_name && (
              <p className="mt-3 text-sm text-muted">
                <span className="font-semibold text-ink">{t('claim.hospital')}:</span>{' '}
                {transcription.intake.hospital_name}
              </p>
            )}
            {transcription.intake?.discharge_date && (
              <p className="mt-1 text-sm text-muted">
                <span className="font-semibold text-ink">{t('claim.discharge')}:</span>{' '}
                {transcription.intake.discharge_date}
              </p>
            )}

            <div className="mt-4 flex flex-col gap-2 sm:flex-row">
              <Button
                onClick={() => createClaim.mutate()}
                loading={createClaim.isPending}
                disabled={draft.trim().length < 5}
                size="lg"
                className="sm:flex-1"
              >
                {createClaim.isPending ? t('home.creating') : t('home.createClaim')}
              </Button>
              <Button variant="outline" onClick={reset} size="lg">
                {t('common.cancel')}
              </Button>
            </div>
          </div>
        )}

        {user && (
          <p className="mt-6 text-xs text-muted">
            {t('home.speakNote')}
          </p>
        )}
      </div>
    </section>
  )
}
