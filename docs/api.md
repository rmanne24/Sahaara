# Sahaara API

Base URL: `http://127.0.0.1:8000` — all application routes live under `/api`. Interactive schema: `/docs` (Swagger) and `/redoc`.

Authentication is a bearer token minted by demo sign-in and signed with `SECRET_KEY` (HMAC, 12-hour default). Every route except `/health`, `/api/auth/demo-users`, `/api/auth/demo-login` and `/api/permissions/scopes` requires it.

```
Authorization: Bearer <access_token>
```

Errors use FastAPI's shape and keep a human-readable message:

```json
{ "detail": "The senior has not given you the 'View documents' permission." }
```

---

## Authentication

### `GET /api/auth/demo-users`
Lists the two seeded personas so the login screen can render them without hard-coding ids.

### `POST /api/auth/demo-login`
```json
{ "role": "senior" }
```
```json
{
  "access_token": "…",
  "token_type": "bearer",
  "expires_at": 1765000000,
  "user": {
    "id": "…", "full_name": "Lakshmi Devi", "email": "lakshmi.devi@example.com",
    "role": "senior", "language": "en", "is_demo": true
  }
}
```
`role` is `senior` or `caregiver`. This is a demo convenience, not a passwordless production login.

### `GET /api/auth/me` · `PATCH /api/auth/me`
Read or update `full_name`, `language` (`en`/`te`/`hi`), `phone`, `accessibility` (`large_text`, `high_contrast`).

### `POST /api/demo/reset`
Restores the seeded claim, documents, fields, caregivers and activity. Returns the reset claim reference.

---

## Claims

### `POST /api/claims`
```json
{
  "language": "en",
  "hospital_name": "Sunrise Multispeciality Hospital",
  "admission_date": "2026-12-04",
  "discharge_date": "2026-12-08",
  "bill_amount": 84500,
  "policy_number": "SUN-2024-887231",
  "treatment_summary": "Acute gastroenteritis with dehydration",
  "source": "guided",
  "confirm": true
}
```
`confirm: true` is required: Sahaara never creates a claim from an unconfirmed intake. Returns `201` with the claim (including `readiness` and `next_action`).

### `GET /api/claims`
Returns `{ "claims": [...] }`, newest first, each with document/caregiver/pack counts, `readiness` and `next_action`.

### `GET /api/claims/{claim_id}`
The full case: extracted fields with sources, documents, readiness, next action, access summary (`role`, `permissions`, `is_owner`).

### `PATCH /api/claims/{claim_id}`
Partial update of claimant, hospital, dates, bill, policy, diagnosis, treatment summary. A caregiver needs `update_claim_information`; the owner always can. Changing a value re-runs readiness and writes an activity event.

### `GET /api/claims/{claim_id}/readiness`
```json
{
  "score": 60,
  "base_score": 80,
  "penalty": 20,
  "band": "in_progress",
  "stage": 2,
  "checks": [ { "id": "documents", "status": "attention", "weight": 45, "earned": 35 } ],
  "issues": [ { "code": "conflicting_admission_dates", "severity": "blocking", "route": "/app/claim" } ],
  "conflicts": [ { "field": "admission_date", "values": ["2026-12-04", "2026-12-05"] } ],
  "missing_documents": [], "unreadable_documents": [], "unverified_fields": []
}
```
`band` is `ready` (≥90), `nearly_ready` (≥70, no blockers), `in_progress` (≥35) or `getting_started`.

### `GET /api/claims/{claim_id}/next-action`
Exactly one recommended action, derived from the issue order: conflicts → unreadable scans → missing blocking documents → unverified fields → policy questions → pack. Fallback is `review_claim`.

### `POST /api/claims/{claim_id}/fields/{field_id}/confirm`
```json
{ "confirm": true }
```
`confirm: false` marks the field rejected so it can be corrected. Recomputes readiness.

### `GET /api/claims/{claim_id}/fields` · `GET /api/claims/{claim_id}/activity`
Fields include `source_page`, `source_quote`, `confidence` and `status`. Activity is chronological, newest last, with actor name and type.

---

## Voice

### `POST /api/voice/transcribe`
`multipart/form-data` with `file` (webm/mp4/wav) and `language`. Response:

```json
{
  "transcript": "నా భార్య ఆసుపత్రిలో చేరింది…",
  "language": "te",
  "provider": "demo",
  "mode": "demo",
  "is_demo": true,
  "confidence": 0.92,
  "notice": "Demo transcript — configure SIE_API_KEY for live speech recognition.",
  "intake": { "intents": ["create_claim"], "hospital_name": null, "claim_type": "reimbursement" }
}
```
With `SIE_API_KEY` and `STT_PROVIDER=auto|sie` this calls SIE `/v1/audio/transcriptions`. When no key is configured the labelled demo transcript is returned and the UI requires explicit review before creating a claim.

### `GET /api/voice/status`
`{ "mode": "demo", "provider": "demo", "languages": ["en", "te", "hi"] }`.

---

## Documents

### `POST /api/claims/{claim_id}/documents`
`multipart/form-data`: `file`, `doc_type`. Allowed: PDF, PNG, JPG/JPEG; default limit 10 MB. Requires owner or `upload_documents`.

`doc_type`: `policy`, `discharge_summary`, `hospital_bill`, `prescription`, `investigation_report`, `bank_details`, `other`.

The response includes processing results: `status` (`processed`/`failed`), `quality` (`good`/`low`/`unreadable`), `ocr_confidence`, extracted `fields`, and `processing_message` when a scan could not be read. Uploading a `policy` automatically indexes its clauses.

### `POST /api/claims/{claim_id}/documents/sample`
```json
{ "doc_type": "bank_details", "replace_document_id": null }
```
Attaches the generated sample document of that type — for demos only, flagged `is_synthetic: true`.

### `GET /api/documents/{document_id}` · `GET /api/documents/{document_id}/file?inline=true`
Metadata and the bytes. Files are not public; both routes require claim access.

### `DELETE /api/documents/{document_id}` (owner) · `POST /api/documents/{document_id}/process` (re-run extraction)

---

## Policy assistant

### `POST /api/claims/{claim_id}/policy/ask`
```json
{ "question": "Is room rent covered?", "language": "en" }
```
```json
{
  "answer": "Your policy covers room rent up to 1% of the sum insured per day…",
  "grounded": true,
  "refused_guarantee": false,
  "citations": [
    { "clause_id": "…", "section": "3.2", "heading": "Room rent limits", "page": 4, "quote": "…" }
  ],
  "confidence": 0.78,
  "retrieval": { "candidates": 6, "rerank_method": "sie", "semantic": true },
  "provider": "demo"
}
```
Requires `view_policy_explanations` for caregivers. `grounded: false` means no clause supported the answer, and the UI says so. Questions asking for a guarantee ("will my claim be approved?") get `refused_guarantee: true` and a localized refusal — never a prediction.

### `GET /api/claims/{claim_id}/policy/exchanges` · `GET /api/claims/{claim_id}/policy/clauses`

---

## Caregivers and permissions

Scopes: `view_progress`, `view_documents`, `upload_documents`, `view_policy_explanations`, `update_claim_information`.

| Action | Senior (owner) | Caregiver |
| --- | --- | --- |
| View progress / next action | ✓ | `view_progress` |
| Open documents | ✓ | `view_documents` |
| Upload a document | ✓ | `upload_documents` |
| Ask/read policy answers | ✓ | `view_policy_explanations` |
| Edit claim information | ✓ | `update_claim_information` |
| Generate a claim pack | ✓ | ✗ |
| Invite / approve / change permissions / revoke | ✓ | ✗ |

### `GET /api/permissions/scopes`
Localized labels and descriptions used by the consent UI.

### `POST /api/claims/{claim_id}/caregivers/invite` (owner)
```json
{
  "name": "Ananya Rao",
  "email": "ananya.rao@example.com",
  "relationship_label": "daughter",
  "permissions": ["view_progress", "view_documents"],
  "consent": true
}
```
`consent` must be `true` — the senior is confirming they agree. Returns `201` with `status: "pending"`, a `demo_otp` and `delivery: "demo"` (email is not configured).

### `POST /api/caregivers/{id}/approve` (owner)
```json
{ "otp": "482913" }
```
Activates the link, creating the caregiver user if needed.

### `PATCH /api/caregivers/{id}/permissions` (owner)
`{ "permissions": ["view_progress"], "status": "active" }` — at least one scope must remain; to remove all access use revoke.

### `DELETE /api/caregivers/{id}` (owner)
Sets `status: "revoked"` and clears scopes. The audit trail keeps the history.

### `GET /api/claims/{claim_id}/caregivers`
Owner also sees the pending `demo_otp`.

### `GET /api/caregiver/overview`
For caregivers only: active claims with permissions, readiness and pending action, plus pending invitations.

---

## Claim pack

### `POST /api/claims/{claim_id}/claim-pack`
`{ "confirm": true, "language": "en" }`. Blocked with `409` while any blocking issue remains. Creating a new version never overwrites an old one.

### `GET /api/claims/{claim_id}/claim-packs` · `GET /api/claim-packs/{id}` · `GET /api/claim-packs/{id}/download?inline=true`
The PDF contains: draft banner on every page, claim summary, readiness breakdown, document inventory with page counts, extracted fields with sources, conflicts, policy citations, missing items, next steps and a reviewer sign-off block. Status is `draft`; nothing is sent to an insurer.

---

## System

### `GET /health`
`{ "status": "ok", "database": "connected", "engine": "sqlite", "version": "1.0.0" }`

### `GET /api/system/status`
Per-integration mode (`sie`, `llm`, `stt`, `ocr`, `database`), each `live` or `demo`, so the UI can label fallbacks honestly.

### `GET /api/stats`
Aggregate demo counters (claims, documents, packs). No personal analytics dashboard is exposed in the senior UI.
