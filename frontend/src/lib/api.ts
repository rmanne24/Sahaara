/**
 * Typed API client. The base URL is empty in development so Vite's proxy handles
 * /api, and set to the deployed backend origin with VITE_API_URL in production.
 */
export function resolveApiBase(raw?: string): string {
  return (raw ?? '').trim().replace(/\/+$/, '')
}

export const API_BASE = resolveApiBase(import.meta.env.VITE_API_URL as string | undefined)

export type Lang = 'en' | 'te' | 'hi'

export interface LocalizedText {
  en: string
  te: string
  hi: string
}

export interface User {
  id: string
  full_name: string
  email: string
  role: 'senior' | 'caregiver'
  language: Lang
  phone?: string | null
  accessibility?: { large_text?: boolean; high_contrast?: boolean }
  is_demo: boolean
}

export interface Session {
  access_token: string
  token_type: string
  expires_at: number
  user: User
  provider?: string
  created?: boolean
}

export interface AuthProviders {
  google: { enabled: boolean; client_id: string | null }
  demo: { enabled: boolean }
}

export interface DemoGuideDocument {
  id: string
  doc_type: string
  doc_type_label: string
  original_filename: string
  mime_type: string
  status: string
  quality: 'good' | 'low' | 'unreadable'
  is_unreadable: boolean
  field_count: number
}

export interface DemoGuideClause {
  section: string
  heading: string
  page: number
  text: string
  simple: Record<string, string> | null
}

export interface DemoGuide {
  personas: (User & { description: string })[]
  claim: Claim | null
  documents: DemoGuideDocument[]
  policy_clauses: DemoGuideClause[]
  sample_questions: { question: string; note: string }[]
  walkthrough: { title: string; body: string; route: string; role: 'senior' | 'caregiver' }[]
  disclaimer: string
  prefilled: Record<string, unknown>
}

export interface ExtractedField {
  id: string
  field_name: string
  value: string
  confidence: number
  source_page: number
  source_quote: string | null
  status: 'extracted' | 'needs_verification' | 'confirmed' | 'rejected'
  extractor: string
  document_id: string
  document_name: string | null
}

export interface Doc {
  id: string
  claim_id: string
  doc_type: string
  doc_type_label: string
  original_filename: string
  mime_type: string
  size_bytes: number
  status: 'uploaded' | 'processing' | 'processed' | 'failed'
  quality: 'good' | 'low' | 'unreadable'
  ocr_confidence: number
  page_count: number
  extraction_mode: string
  processing_message: string | null
  uploaded_by_role: 'senior' | 'caregiver'
  uploaded_by_id: string
  is_synthetic: boolean
  has_text: boolean
  created_at: string
  updated_at: string
  file_url: string
  fields?: ExtractedField[]
  text_preview?: string
  claim_reference?: string
}

export interface Check {
  id: string
  label: LocalizedText
  status: 'passed' | 'attention' | 'failed'
  detail: LocalizedText
  weight: number
  earned: number
}

export interface Issue {
  code: string
  severity: 'blocking' | 'attention' | 'info'
  title: LocalizedText
  message: LocalizedText
  action_label: LocalizedText
  route: string
  document_id?: string | null
}

export interface Readiness {
  claim_id: string
  score: number
  base_score: number
  penalty: number
  band: 'ready' | 'nearly_ready' | 'in_progress' | 'getting_started'
  stage: number
  stage_label: LocalizedText
  checks: Check[]
  issues: Issue[]
  missing_documents: { doc_type: string; label: LocalizedText; route: string }[]
  unreadable_documents: { document_id: string; doc_type: string; label: LocalizedText; filename: string }[]
  conflicts: { field: string; values: string[]; sources: { document_id: string; document_name: string; value: string }[] }[]
  unverified_fields: { field: string; value: string; document_id: string; confidence: number }[]
  required_documents: { doc_type: string; label: LocalizedText; received: boolean }[]
  recommended_documents: { doc_type: string; label: LocalizedText; received: boolean }[]
  caregiver: { active: number; pending: number }
  has_pack: boolean
  documents_total: number
  evaluated_at: string
}

export interface NextAction {
  code: string
  title: LocalizedText
  message: LocalizedText
  action_label: LocalizedText
  route: string
  severity: 'info' | 'blocking' | 'attention' | 'success'
  icon?: string
  document_id?: string | null
}

export interface Claim {
  id: string
  reference: string
  senior_id: string
  senior_name?: string
  title: string
  status: 'draft' | 'in_progress' | 'ready_for_review' | 'pack_generated'
  stage: number
  language: Lang
  source: string
  claimant_name: string | null
  policy_number: string | null
  insurer_name: string | null
  hospital_name: string | null
  admission_date: string | null
  discharge_date: string | null
  bill_number: string | null
  bill_amount: number | null
  diagnosis: string | null
  treatment_summary: string | null
  intent_transcript: string | null
  created_at: string
  updated_at: string
  confirmed_at: string | null
  document_count: number
  caregiver_count: number
  pack_count: number
  documents?: Doc[]
  fields?: ExtractedField[]
  readiness?: Readiness
  next_action?: NextAction
  access?: { role: string; permissions: string[]; is_owner: boolean }
  caregivers?: Caregiver[]
}

export interface Caregiver {
  id: string
  claim_id: string
  caregiver_id: string | null
  invited_name: string
  invited_email: string
  relationship_label: string
  status: 'pending' | 'active' | 'revoked'
  permissions: string[]
  consent_given_at: string | null
  created_at: string
  updated_at: string
  demo_otp?: string | null
  delivery?: string
  delivery_note?: string
}

export interface ActivityEvent {
  id: string
  claim_id: string
  actor_type: 'senior' | 'caregiver' | 'ai' | 'system'
  actor_id: string | null
  actor_name: string
  event_type: string
  message: string
  message_key: string | null
  metadata: Record<string, unknown>
  created_at: string
}

export interface PolicyCitation {
  clause_id: string
  document_id?: string | null
  document_name?: string | null
  clause_type?: string | null
  source?: string | null
  section: string
  heading: string
  page: number
  quote: string
}

export interface PolicyAnswer {
  id: string
  question: string
  answer: string
  language: Lang
  grounded: boolean
  refused_guarantee?: boolean
  citations: PolicyCitation[]
  confidence?: number | null
  retrieval?: { candidates: number; rerank_method: string; semantic: boolean }
  provider: string
  created_at: string
  sie?: { configured: boolean; mode: string }
}

export interface ClaimPack {
  id: string
  claim_id: string
  version: number
  status: string
  readiness_score: number
  readiness_breakdown: { checks: Check[] }
  summary: Record<string, unknown>
  disclaimer: string
  created_at: string
  download_url: string
  preview_url: string
}

export interface Transcription {
  transcript: string
  language: Lang
  provider: string
  mode: 'live' | 'demo' | 'error'
  is_demo: boolean
  confidence: number
  notice: string | null
  intake: {
    language: Lang
    intents: string[]
    hospital_name: string | null
    discharge_date: string | null
    claim_type: string
    confidence: number
    summary: string
  } | null
}

export interface PermissionScope {
  key: string
  label: LocalizedText
  description: LocalizedText
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function token() {
  return localStorage.getItem('sahaara.token')
}

async function request<T>(
  path: string,
  options: RequestInit & { auth?: boolean } = {},
): Promise<T> {
  const headers = new Headers(options.headers)
  if (!(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
  }
  const bearer = token()
  if (bearer) headers.set('Authorization', `Bearer ${bearer}`)

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!response.ok) {
    let message = 'Something went wrong. Please try again.'
    try {
      const data = await response.json()
      if (typeof data?.detail === 'string') message = data.detail
      else if (Array.isArray(data?.errors) && data.errors[0]?.message) message = data.errors[0].message
    } catch {
      /* keep fallback message */
    }
    if (response.status === 401 && !path.includes('login') && !path.includes('logout')) {
      localStorage.removeItem('sahaara.token')
      localStorage.removeItem('sahaara.user')
      window.dispatchEvent(new CustomEvent('sahaara:unauthorized'))
    }
    throw new ApiError(response.status, message)
  }
  if (response.status === 204) return undefined as T
  const contentType = response.headers.get('content-type') || ''
  if (!contentType.includes('application/json')) {
    throw new ApiError(502, 'Unexpected response from the Sahaara API server.')
  }
  return (await response.json()) as T
}

export const api = {
  base: API_BASE,

  login: (role: 'senior' | 'caregiver') =>
    request<Session>('/api/auth/demo-login', {
      method: 'POST',
      body: JSON.stringify({ role }),
    }),
  authProviders: () => request<AuthProviders>('/api/auth/providers'),
  googleLogin: (credential: string) =>
    request<Session>('/api/auth/google', {
      method: 'POST',
      body: JSON.stringify({ credential }),
    }),
  logout: () =>
    request<{ logged_out: boolean }>('/api/auth/logout', {
      method: 'POST',
    }),
  demoGuide: () => request<DemoGuide>('/api/demo/guide'),
  me: () => request<User>('/api/auth/me'),
  updateMe: (body: Record<string, unknown>) =>
    request<User>('/api/auth/me', { method: 'PATCH', body: JSON.stringify(body) }),
  demoUsers: () =>
    request<{ users: (User & { description: string })[] }>('/api/auth/demo-users'),
  systemStatus: () =>
    request<{
      sie: { configured: boolean; mode: string; missing: string[] }
      llm: { mode: string; provider: string; missing: string[] }
      speech_to_text: { mode: string; providers: Record<string, boolean> }
      ocr: { mode: string; pdf_text_layer: boolean; tesseract: boolean }
      database: { engine: string; connected: boolean }
      disclaimer: string
    }>('/api/system/status'),
  resetDemo: () => request<Record<string, unknown>>('/api/demo/reset', { method: 'POST' }),

  claims: () => request<{ claims: Claim[] }>('/api/claims'),
  claim: (id: string) => request<Claim>(`/api/claims/${id}`),
  createClaim: (body: Record<string, unknown>) =>
    request<Claim>('/api/claims', { method: 'POST', body: JSON.stringify(body) }),
  updateClaim: (id: string, body: Record<string, unknown>) =>
    request<Claim>(`/api/claims/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  confirmField: (claimId: string, fieldId: string, body: Record<string, unknown>) =>
    request<Claim>(`/api/claims/${claimId}/fields/${fieldId}/confirm`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  readiness: (id: string) => request<Readiness>(`/api/claims/${id}/readiness`),
  nextAction: (id: string) => request<NextAction>(`/api/claims/${id}/next-action`),

  transcribe: (blob: Blob | null, language: Lang) => {
    const form = new FormData()
    if (blob) {
      form.append('audio', blob, 'voice-note.webm')
    } else {
      form.append('audio', new Blob([new Uint8Array(1200)], { type: 'audio/webm' }), 'voice-note.webm')
    }
    form.append('language', language)
    return request<Transcription>('/api/voice/transcribe', { method: 'POST', body: form })
  },

  documents: (claimId: string) =>
    request<{ documents: Doc[] }>(`/api/claims/${claimId}/documents`),
  document: (id: string) => request<Doc>(`/api/documents/${id}`),
  uploadDocument: (
    claimId: string,
    file: File,
    docType: string,
    replaceDocumentId?: string,
  ) => {
    const form = new FormData()
    form.append('file', file)
    form.append('doc_type', docType)
    form.append('process_now', 'true')
    if (replaceDocumentId) form.append('replace_document_id', replaceDocumentId)
    return request<{ document: Doc; readiness: Readiness; next_action: NextAction }>(
      `/api/claims/${claimId}/documents`,
      { method: 'POST', body: form },
    )
  },
  uploadSample: (claimId: string, docType: string) => {
    const form = new FormData()
    form.append('doc_type', docType)
    return request<{ document: Doc; demo_document: boolean; notice: string; readiness: Readiness }>(
      `/api/claims/${claimId}/documents/sample`,
      { method: 'POST', body: form },
    )
  },
  deleteDocument: (id: string) =>
    request<{ deleted: boolean }>(`/api/documents/${id}`, { method: 'DELETE' }),
  processDocument: (id: string) =>
    request<{ document: Doc; readiness: Readiness }>(`/api/documents/${id}/process`, {
      method: 'POST',
    }),
  documentFileUrl: (id: string) => `${API_BASE}/api/documents/${id}/file?inline=true`,
  fetchBlob: async (path: string) => {
    const response = await fetch(`${API_BASE}${path}`, {
      headers: token() ? { Authorization: `Bearer ${token()}` } : undefined,
    })
    if (!response.ok) {
      throw new ApiError(response.status, 'This file could not be opened.')
    }
    return response.blob()
  },

  ask: (claimId: string, question: string, language: Lang) =>
    request<PolicyAnswer>(`/api/claims/${claimId}/policy/ask`, {
      method: 'POST',
      body: JSON.stringify({ question, language }),
    }),
  exchanges: (claimId: string) =>
    request<{ exchanges: PolicyAnswer[] }>(`/api/claims/${claimId}/policy/exchanges`),

  caregivers: (claimId: string) =>
    request<{ caregivers: Caregiver[] }>(`/api/claims/${claimId}/caregivers`),
  inviteCaregiver: (claimId: string, body: Record<string, unknown>) =>
    request<Caregiver>(`/api/claims/${claimId}/caregivers/invite`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  approveCaregiver: (id: string, otp: string) =>
    request<Caregiver>(`/api/caregivers/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ otp }),
    }),
  updatePermissions: (id: string, body: Record<string, unknown>) =>
    request<Caregiver>(`/api/caregivers/${id}/permissions`, {
      method: 'PATCH',
      body: JSON.stringify(body),
    }),
  revokeCaregiver: (id: string) =>
    request<{ revoked: boolean }>(`/api/caregivers/${id}`, { method: 'DELETE' }),
  permissionScopes: () => request<{ scopes: PermissionScope[]; all_scopes: string[] }>('/api/permissions/scopes'),
  caregiverOverview: () =>
    request<{
      claims: {
        claim: Claim
        permissions: string[]
        link: Caregiver
        senior_name: string
        pending_action: LocalizedText | null
      }[]
      pending_invitations: Caregiver[]
      caregiver_name: string
    }>('/api/caregiver/overview'),

  activity: (claimId: string) =>
    request<{ events: ActivityEvent[] }>(`/api/claims/${claimId}/activity`),

  packs: (claimId: string) => request<{ packs: ClaimPack[] }>(`/api/claims/${claimId}/claim-packs`),
  createPack: (claimId: string, confirm = true, language: Lang = 'en') =>
    request<{ pack: ClaimPack; claim: Claim; readiness: Readiness }>(
      `/api/claims/${claimId}/claim-pack`,
      { method: 'POST', body: JSON.stringify({ confirm, language }) },
    ),
  pack: (id: string) => request<ClaimPack>(`/api/claim-packs/${id}`),
  packUrl: (pack: ClaimPack, inline = false) =>
    `${API_BASE}${pack.download_url}${inline ? '?inline=true' : ''}`,
}
