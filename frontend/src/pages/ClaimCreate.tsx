import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, CalendarDays, Hospital, Mic, ReceiptText } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input, Label, Textarea } from '@/components/ui/input'
import { ErrorNotice } from '@/components/ui/misc'
import { BackLink } from '@/components/AppShell'
import { api } from '@/lib/api'
import { useI18n } from '@/lib/i18n'

const schema = z
  .object({
    hospital_name: z.string().min(3, 'claim.hospital'),
    admission_date: z.string().min(1, 'claim.admission'),
    discharge_date: z.string().min(1, 'claim.discharge'),
    bill_amount: z
      .string()
      .optional()
      .refine((value) => !value || Number(value) >= 0, 'claim.billAmount'),
    policy_number: z.string().optional(),
    treatment_summary: z.string().optional(),
  })
  .refine(
    (values) => new Date(values.discharge_date) >= new Date(values.admission_date),
    { path: ['discharge_date'], message: 'claim.discharge' },
  )

type FormValues = z.infer<typeof schema>

export default function ClaimCreate() {
  const { t, lang } = useI18n()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const [step, setStep] = useState<1 | 2>(1)

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      hospital_name: '',
      admission_date: '',
      discharge_date: '',
      bill_amount: '',
      policy_number: '',
      treatment_summary: '',
    },
  })

  const create = useMutation({
    mutationFn: (values: FormValues) =>
      api.createClaim({
        language: lang,
        hospital_name: values.hospital_name,
        admission_date: values.admission_date,
        discharge_date: values.discharge_date,
        bill_amount: values.bill_amount ? Number(values.bill_amount) : null,
        policy_number: values.policy_number || null,
        treatment_summary: values.treatment_summary || null,
        source: 'guided',
        confirm: true,
      }),
    onSuccess: (claim) => {
      void queryClient.invalidateQueries({ queryKey: ['claims'] })
      void queryClient.invalidateQueries({ queryKey: ['claim', claim.id] })
      navigate('/app/home', { replace: true })
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const values = form.watch()

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('claim.title')}</h1>
        <p className="mt-2 text-base text-muted hc-muted">{t('claim.subtitle')}</p>
      </header>

      <div className="rounded-3xl border border-[#cfe5da] bg-mint/60 p-5">
        <p className="flex items-center gap-2 text-sm font-semibold text-deep">
          <Mic className="h-4 w-4" aria-hidden="true" />
          {t('home.voiceSub')}
        </p>
        <Link
          to="/app/home"
          className="mt-2 inline-flex items-center gap-1 text-sm font-bold text-primary hover:text-deep"
        >
          {t('home.tapToSpeak')}
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>

      {error && <ErrorNotice message={error} />}

      <form
        onSubmit={form.handleSubmit(() => setStep(2))}
        className="rounded-3xl border border-line bg-white p-6 shadow-soft sm:p-8"
      >
        <fieldset className="space-y-5" disabled={step === 2}>
          <legend className="text-lg font-bold text-ink">{t('claim.hospital')}</legend>

          <div>
            <Label htmlFor="hospital_name" className="flex items-center gap-1.5">
              <Hospital className="h-4 w-4 text-primary" aria-hidden="true" />
              {t('claim.hospital')}
            </Label>
            <Input
              id="hospital_name"
              placeholder="Sunrise Multispeciality Hospital"
              {...form.register('hospital_name')}
              aria-invalid={Boolean(form.formState.errors.hospital_name)}
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="admission_date" className="flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4 text-primary" aria-hidden="true" />
                {t('claim.admission')}
              </Label>
              <Input id="admission_date" type="date" {...form.register('admission_date')} />
            </div>
            <div>
              <Label htmlFor="discharge_date" className="flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4 text-primary" aria-hidden="true" />
                {t('claim.discharge')}
              </Label>
              <Input id="discharge_date" type="date" {...form.register('discharge_date')} />
            </div>
          </div>
          {form.formState.errors.discharge_date && (
            <p role="alert" className="text-sm text-danger">
              {t('claim.discharge')} ≥ {t('claim.admission')}
            </p>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <Label htmlFor="bill_amount" className="flex items-center gap-1.5">
                <ReceiptText className="h-4 w-4 text-primary" aria-hidden="true" />
                {t('claim.billAmount')} <span className="font-normal text-muted">({t('common.optional')})</span>
              </Label>
              <Input id="bill_amount" type="number" min="0" step="1" {...form.register('bill_amount')} />
            </div>
            <div>
              <Label htmlFor="policy_number">
                {t('claim.policy')} <span className="font-normal text-muted">({t('common.optional')})</span>
              </Label>
              <Input id="policy_number" {...form.register('policy_number')} />
            </div>
          </div>

          <div>
            <Label htmlFor="treatment_summary">
              {t('claim.treatment')} <span className="font-normal text-muted">({t('common.optional')})</span>
            </Label>
            <Textarea id="treatment_summary" rows={3} {...form.register('treatment_summary')} />
          </div>
        </fieldset>

        {step === 1 ? (
          <Button type="submit" size="lg" className="mt-6 w-full">
            {t('common.continue')}
            <ArrowRight className="h-5 w-5" aria-hidden="true" />
          </Button>
        ) : (
          <div className="mt-6 space-y-4">
            <div className="rounded-2xl bg-canvas p-5">
              <h2 className="text-base font-bold text-ink">{t('home.transcriptTitle')}</h2>
              <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-muted">{t('claim.hospital')}</dt>
                  <dd className="font-semibold text-ink">{values.hospital_name || '—'}</dd>
                </div>
                <div>
                  <dt className="text-muted">{t('claim.admission')}</dt>
                  <dd className="font-semibold text-ink">{values.admission_date || '—'}</dd>
                </div>
                <div>
                  <dt className="text-muted">{t('claim.discharge')}</dt>
                  <dd className="font-semibold text-ink">{values.discharge_date || '—'}</dd>
                </div>
                <div>
                  <dt className="text-muted">{t('claim.billAmount')}</dt>
                  <dd className="font-semibold text-ink">{values.bill_amount || '—'}</dd>
                </div>
              </dl>
              <p className="mt-3 text-sm text-muted">{t('home.transcriptNote')}</p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row">
              <Button
                type="button"
                size="lg"
                className="sm:flex-1"
                loading={create.isPending}
                disabled={form.formState.isValid === false}
                onClick={form.handleSubmit((data) => create.mutate(data))}
              >
                {create.isPending ? t('home.creating') : t('home.createClaim')}
              </Button>
              <Button type="button" variant="outline" size="lg" onClick={() => setStep(1)}>
                {t('common.edit')}
              </Button>
            </div>
          </div>
        )}
      </form>
    </div>
  )
}
