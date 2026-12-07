import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, HeartHandshake, Mail, ShieldCheck, UserPlus } from 'lucide-react'
import { BackLink } from '@/components/AppShell'
import { Button } from '@/components/ui/button'
import { Input, Label, Select } from '@/components/ui/input'
import { Badge, Dialog, EmptyState, ErrorNotice, LoadingBlock } from '@/components/ui/misc'
import { api, type Caregiver } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { formatDate } from '@/lib/utils'

const schema = z.object({
  name: z.string().min(2, 'family.name'),
  email: z.string().email('family.email'),
  relationship_label: z.string().min(1),
  permissions: z.array(z.string()).min(1, 'family.permissionsTitle'),
  consent: z.literal(true, { errorMap: () => ({ message: 'family.consent' }) }),
})

type FormValues = z.infer<typeof schema>

export default function Family() {
  const { t, lang, localized } = useI18n()
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)
  const [invited, setInvited] = useState<Caregiver | null>(null)
  const [dialog, setDialog] = useState<{ type: 'permissions' | 'revoke' | 'approve'; caregiver: Caregiver } | null>(null)
  const [otp, setOtp] = useState('')
  const [draftPermissions, setDraftPermissions] = useState<string[]>([])

  const claimsQuery = useQuery({ queryKey: ['claims'], queryFn: api.claims })
  const latest = claimsQuery.data?.claims?.[0]
  const claimQuery = useQuery({
    queryKey: ['claim', latest?.id],
    queryFn: () => api.claim(latest!.id),
    enabled: Boolean(latest?.id),
  })
  const claim = claimQuery.data
  const caregiversQuery = useQuery({
    queryKey: ['caregivers', claim?.id],
    queryFn: () => api.caregivers(claim!.id),
    enabled: Boolean(claim?.id),
  })
  const scopesQuery = useQuery({ queryKey: ['permission-scopes'], queryFn: api.permissionScopes })
  const scopes = scopesQuery.data?.scopes ?? []

  const form = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: '',
      email: '',
      relationship_label: 'daughter',
      permissions: ['view_progress', 'view_documents', 'upload_documents'],
      consent: false as unknown as true,
    },
  })
  const chosenPermissions = form.watch('permissions')

  const refreshFamily = () => {
    void queryClient.invalidateQueries({ queryKey: ['caregivers', claim?.id] })
    void queryClient.invalidateQueries({ queryKey: ['claim', claim?.id] })
    void queryClient.invalidateQueries({ queryKey: ['claims'] })
  }

  const invite = useMutation({
    mutationFn: (values: FormValues) =>
      api.inviteCaregiver(claim!.id, {
        name: values.name,
        email: values.email,
        relationship_label: values.relationship_label,
        permissions: values.permissions,
        consent: true,
      }),
    onSuccess: (link) => {
      setInvited(link)
      setOtp(link.demo_otp ?? '')
      form.reset({
        name: '',
        email: '',
        relationship_label: 'daughter',
        permissions: ['view_progress', 'view_documents', 'upload_documents'],
        consent: false as unknown as true,
      })
      setError(null)
      refreshFamily()
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const approve = useMutation({
    mutationFn: () => {
      if (!dialog || dialog.type !== 'approve') throw new Error('No invitation selected')
      return api.approveCaregiver(dialog.caregiver.id, otp)
    },
    onSuccess: () => {
      setDialog(null)
      setInvited(null)
      setOtp('')
      refreshFamily()
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const savePermissions = useMutation({
    mutationFn: () => {
      if (!dialog) throw new Error('No caregiver selected')
      return api.updatePermissions(dialog.caregiver.id, { permissions: draftPermissions })
    },
    onSuccess: () => {
      setDialog(null)
      refreshFamily()
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  const revoke = useMutation({
    mutationFn: () => {
      if (!dialog) throw new Error('No caregiver selected')
      return api.revokeCaregiver(dialog.caregiver.id)
    },
    onSuccess: () => {
      setDialog(null)
      refreshFamily()
    },
    onError: (mutationError: Error) => setError(mutationError.message),
  })

  if (claimsQuery.isLoading || claimQuery.isLoading) return <LoadingBlock label={t('common.loading')} />

  if (!claim) {
    return (
      <div className="space-y-4">
        <BackLink to="/app/home">{t('nav.home')}</BackLink>
        <EmptyState icon={<HeartHandshake className="h-6 w-6" />} title={t('family.empty')} description={t('family.emptyDesc')} />
      </div>
    )
  }

  const caregivers = caregiversQuery.data?.caregivers ?? []

  return (
    <div className="space-y-5">
      <BackLink to="/app/home">{t('nav.home')}</BackLink>

      <header>
        <h1 className="text-3xl font-extrabold tracking-tight text-deep">{t('family.title')}</h1>
        <p className="mt-1 max-w-2xl text-base text-muted hc-muted">{t('family.subtitle')}</p>
      </header>

      {error && <ErrorNotice message={error} />}

      <section className="rounded-3xl border border-[#cfe5da] bg-mint/60 p-5 sm:p-6">
        <h2 className="flex items-center gap-2 text-base font-bold text-deep">
          <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          {t('family.seniorControl')}
        </h2>
        <p className="mt-1.5 text-sm leading-relaxed text-deep/80">{t('family.permissionsNote')}</p>
      </section>

      {invited && (
        <section className="rounded-3xl border border-warning/40 bg-[#FFFBF3] p-5 sm:p-6">
          <h2 className="text-base font-bold text-ink">{t('family.otpTitle')}</h2>
          <p className="mt-1 text-sm text-muted">{t('family.otpNote')}</p>
          <p className="mt-3 inline-flex items-center gap-2 rounded-xl border border-[#F3DFC0] bg-white px-4 py-2 text-2xl font-extrabold tracking-[0.3em] text-deep">
            {invited.demo_otp ?? otp}
          </p>
          {invited.delivery_note && (
            <p className="mt-2 text-xs text-[#8A5A12]">{invited.delivery_note}</p>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              onClick={() => {
                setDialog({ type: 'approve', caregiver: invited })
                setOtp(invited.demo_otp ?? '')
              }}
            >
              <Check className="h-4 w-4" aria-hidden="true" />
              {t('family.approve')}
            </Button>
            <Button variant="outline" onClick={() => setInvited(null)}>
              {t('common.close')}
            </Button>
          </div>
        </section>
      )}

      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <section className="hc-card rounded-3xl border border-line bg-white p-5 shadow-soft sm:p-6">
          <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
            <UserPlus className="h-5 w-5 text-primary" aria-hidden="true" />
            {t('family.inviteTitle')}
          </h2>
          <p className="mt-1 text-sm text-muted">{t('family.inviteSub')}</p>

          <form
            className="mt-4 space-y-4"
            onSubmit={form.handleSubmit((values) => invite.mutate(values))}
          >
            <div>
              <Label htmlFor="name">{t('family.name')}</Label>
              <Input id="name" placeholder={t('family.namePlaceholder')} {...form.register('name')} />
              {form.formState.errors.name && (
                <p role="alert" className="mt-1 text-sm text-danger">{t('family.name')}</p>
              )}
            </div>
            <div>
              <Label htmlFor="email">{t('family.email')}</Label>
              <Input id="email" type="email" autoComplete="email" {...form.register('email')} />
              {form.formState.errors.email && (
                <p role="alert" className="mt-1 text-sm text-danger">{t('family.email')}</p>
              )}
            </div>
            <div>
              <Label htmlFor="relationship_label">{t('family.relationship')}</Label>
              <Select id="relationship_label" {...form.register('relationship_label')}>
                <option value="daughter">{t('family.relationshipDaughter')}</option>
                <option value="son">{t('family.relationshipSon')}</option>
                <option value="spouse">{t('family.relationshipSpouse')}</option>
                <option value="caregiver">{t('family.relationshipCaregiver')}</option>
              </Select>
            </div>

            <fieldset>
              <legend className="text-sm font-semibold text-ink">{t('family.permissionsTitle')}</legend>
              <div className="mt-2 space-y-2">
                {scopes.map((scope) => (
                  <label
                    key={scope.key}
                    className="flex cursor-pointer items-start gap-3 rounded-2xl border border-line bg-canvas px-3 py-2.5 hover:bg-cream"
                  >
                    <input
                      type="checkbox"
                      value={scope.key}
                      className="mt-0.5 h-4 w-4 accent-[#0F6B52]"
                      {...form.register('permissions')}
                    />
                    <span>
                      <span className="block text-sm font-semibold text-ink">{localized(scope.label)}</span>
                      <span className="block text-xs text-muted">{localized(scope.description)}</span>
                    </span>
                  </label>
                ))}
              </div>
              {form.formState.errors.permissions && (
                <p role="alert" className="mt-2 text-sm text-danger">{t('family.permissionsTitle')}</p>
              )}
            </fieldset>

            <label className="flex items-start gap-3 rounded-2xl bg-mint/60 p-3">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 accent-[#0F6B52]"
                {...form.register('consent')}
              />
              <span className="text-sm leading-relaxed text-deep">{t('family.consent')}</span>
            </label>
            {form.formState.errors.consent && (
              <p role="alert" className="text-sm text-danger">{t('family.consent')}</p>
            )}

            <Button type="submit" loading={invite.isPending} disabled={chosenPermissions.length === 0} className="w-full">
              <Mail className="h-4 w-4" aria-hidden="true" />
              {invite.isPending ? t('family.inviting') : t('family.invite')}
            </Button>
          </form>
        </section>

        <section aria-labelledby="family-list">
          <h2 id="family-list" className="mb-3 text-lg font-bold text-ink">
            {t('family.title')}
          </h2>
          {caregivers.length === 0 ? (
            <EmptyState title={t('family.empty')} description={t('family.emptyDesc')} />
          ) : (
            <ul className="space-y-3">
              {caregivers.map((caregiver) => (
                <li key={caregiver.id} className="hc-card rounded-3xl border border-line bg-white p-4 shadow-soft sm:p-5">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="text-base font-bold text-ink">{caregiver.invited_name}</p>
                      <p className="text-sm text-muted">
                        {t(`family.relationship${caregiver.relationship_label.charAt(0).toUpperCase()}${caregiver.relationship_label.slice(1)}` as 'family.relationshipDaughter')} · {caregiver.invited_email}
                      </p>
                    </div>
                    <Badge tone={caregiver.status === 'active' ? 'success' : caregiver.status === 'pending' ? 'warning' : 'danger'}>
                      {caregiver.status === 'active' ? t('family.active') : caregiver.status === 'pending' ? t('family.pending') : t('family.revoked')}
                    </Badge>
                  </div>

                  <ul className="mt-3 flex flex-wrap gap-1.5">
                    {caregiver.permissions.length === 0 && (
                      <li className="text-xs text-muted">{t('family.revoked')}</li>
                    )}
                    {caregiver.permissions.map((key) => {
                      const scope = scopes.find((item) => item.key === key)
                      return (
                        <li key={key} className="rounded-full bg-mint px-2.5 py-1 text-xs font-semibold text-primary">
                          {scope ? localized(scope.label) : key}
                        </li>
                      )
                    })}
                  </ul>

                  <p className="mt-2 text-xs text-muted">
                    {t('family.otpNote').split('.')[0]} · {formatDate(caregiver.updated_at, lang)}
                  </p>

                  {caregiver.status !== 'revoked' && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {caregiver.status === 'pending' && (
                        <Button
                          size="sm"
                          onClick={() => {
                            setDialog({ type: 'approve', caregiver })
                            setOtp(caregiver.demo_otp ?? '')
                          }}
                        >
                          <Check className="h-4 w-4" aria-hidden="true" />
                          {t('family.approve')}
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setDialog({ type: 'permissions', caregiver })
                          setDraftPermissions(caregiver.permissions)
                        }}
                      >
                        {t('family.editPermissions')}
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => setDialog({ type: 'revoke', caregiver })}
                      >
                        {t('family.revoke')}
                      </Button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <Dialog
        open={dialog?.type === 'approve'}
        onClose={() => setDialog(null)}
        title={t('family.otpTitle')}
        description={t('family.otpNote')}
      >
        <form
          onSubmit={(event) => {
            event.preventDefault()
            approve.mutate()
          }}
          className="space-y-4"
        >
          <div>
            <Label htmlFor="otp">{t('family.otpLabel')}</Label>
            <Input
              id="otp"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={otp}
              onChange={(event) => setOtp(event.target.value.replace(/\D/g, ''))}
              className="text-xl tracking-[0.3em]"
            />
            {dialog?.caregiver.demo_otp && (
              <p className="mt-2 text-xs text-[#8A5A12]">{t('family.demoOtp')}: {dialog.caregiver.demo_otp}</p>
            )}
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setDialog(null)}>
              {t('common.cancel')}
            </Button>
            <Button type="submit" loading={approve.isPending} disabled={otp.length !== 6}>
              {t('family.approve')}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog
        open={dialog?.type === 'permissions'}
        onClose={() => setDialog(null)}
        title={t('family.editPermissions')}
        description={dialog?.caregiver.invited_name}
      >
        <fieldset className="space-y-2">
          <legend className="sr-only">{t('family.permissionsTitle')}</legend>
          {scopes.map((scope) => (
            <label key={scope.key} className="flex cursor-pointer items-start gap-3 rounded-2xl border border-line bg-canvas px-3 py-2.5">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 accent-[#0F6B52]"
                checked={draftPermissions.includes(scope.key)}
                onChange={(event) =>
                  setDraftPermissions((current) =>
                    event.target.checked
                      ? [...current, scope.key]
                      : current.filter((key) => key !== scope.key),
                  )
                }
              />
              <span>
                <span className="block text-sm font-semibold text-ink">{localized(scope.label)}</span>
                <span className="block text-xs text-muted">{localized(scope.description)}</span>
              </span>
            </label>
          ))}
        </fieldset>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" onClick={() => setDialog(null)}>
            {t('common.cancel')}
          </Button>
          <Button
            loading={savePermissions.isPending}
            disabled={draftPermissions.length === 0}
            onClick={() => savePermissions.mutate()}
          >
            {t('common.save')}
          </Button>
        </div>
      </Dialog>

      <Dialog
        open={dialog?.type === 'revoke'}
        onClose={() => setDialog(null)}
        title={t('family.revokeTitle')}
        description={t('family.revokeDesc')}
      >
        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => setDialog(null)}>
            {t('common.cancel')}
          </Button>
          <Button variant="danger" loading={revoke.isPending} onClick={() => revoke.mutate()}>
            {t('family.revoke')}
          </Button>
        </div>
      </Dialog>
    </div>
  )
}
