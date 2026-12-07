# Sahaara architecture

## Principles

1. **The senior stays in control.** Caregivers act only inside scopes the senior granted, and the senior can revoke them at any moment.
2. **Deterministic where it matters.** Readiness, conflicts, missing items and the next action are pure functions. An LLM may explain, never decide.
3. **Never pretend.** Every external capability reports `live` or `demo`; the API and the UI both say which one produced a result.
4. **Nothing is submitted.** Sahaara produces a draft for human review, stamped on every page.

## System view

```mermaid
flowchart LR
  subgraph Browser
    UI["React + Vite SPA<br/>senior & caregiver shells"]
    MIC["MediaRecorder"] --> UI
  end

  subgraph API["FastAPI"]
    AUTH["HMAC demo auth"]
    ROUTES["REST routes<br/>claims · documents · policy<br/>caregivers · packs · activity"]
    ORCH["Orchestrator<br/>create · process · index · recalc"]
    READY["Readiness + next action<br/>(deterministic)"]
    PERM["Permission guard<br/>claim_for_user"]
  end

  subgraph Services
    NLU["NLU / intake"]
    OCR["pypdf + Tesseract"]
    EXTR["Field extraction"]
    RET["Hybrid retrieval<br/>lexical + vectors + rerank"]
    LLM["Grounded answers<br/>+ guarantee guardrail"]
    PDF["ReportLab pack"]
  end

  subgraph External["Optional integrations"]
    SIE["Superlinked SIE<br/>encode · rerank · extract · STT"]
    OAI["OpenAI-compatible LLM"]
  end

  DB[("PostgreSQL / SQLite")]
  FS[("Storage<br/>uploads + packs")]

  UI -->|Bearer token| ROUTES
  ROUTES --> AUTH
  ROUTES --> PERM --> ORCH
  ORCH --> NLU & OCR & EXTR & RET & PDF
  EXTR -.->|key present| SIE
  RET -.->|key present| SIE
  LLM -.->|key present| OAI
  ORCH --> READY
  ROUTES --> DB
  PDF --> FS
  ROUTES -->|authenticated file stream| UI
```

## Request flow: uploading a document

```mermaid
sequenceDiagram
  participant U as Senior/Caregiver
  participant A as API
  participant O as Orchestrator
  participant X as Extraction
  participant R as Readiness
  U->>A: POST /claims/{id}/documents (file, doc_type)
  A->>A: validate type, size, and scope
  A->>O: process_document(...)
  O->>O: store file, create Document(status=processing)
  O->>X: read text layer → OCR if raster
  X-->>O: text, per-page quality, confidence
  O->>O: extract fields + source quotes
  alt doc_type == policy
    O->>O: split clauses, embed, index
  end
  O->>R: recalculate claim
  R-->>O: score, issues, stage, next action
  O-->>A: document + fields
  A-->>U: 201 with quality, fields, readiness
```

If a scan cannot be read the document is still saved, marked `quality: "unreadable"`, given a human-readable `processing_message`, and readiness records a blocking issue — never a silent failure.

## Data model

```mermaid
erDiagram
  USER ||--o{ CLAIM : owns
  USER ||--o{ CAREGIVER_PERMISSION : "may act as caregiver"
  CLAIM ||--o{ DOCUMENT : has
  CLAIM ||--o{ EXTRACTED_FIELD : contains
  CLAIM ||--o{ POLICY_CLAUSE : indexes
  CLAIM ||--o{ ASSISTANT_EXCHANGE : records
  CLAIM ||--o{ ACTIVITY_EVENT : logs
  CLAIM ||--o{ CLAIM_PACK_VERSION : versions
  CLAIM ||--o{ CAREGIVER_PERMISSION : shares
  DOCUMENT ||--o{ EXTRACTED_FIELD : yields
```

- `users` — senior/caregiver, language, accessibility flags, `is_demo`.
- `claims` — reference `SAH-YYYY-NNNN`, status, stage, hospital and bill facts, language, source.
- `documents` — type, mime, size, status, quality, OCR confidence, page count, storage path, `is_synthetic`.
- `extracted_fields` — value, confidence, page, source quote, status (`extracted`/`needs_verification`/`confirmed`/`rejected`).
- `policy_clauses` — section, heading, page, text, embedding JSON, plain-language explanation in en/te/hi.
- `caregiver_permissions` — invited person, relationship, status, scopes, OTP hash, consent timestamp.
- `activity_events` — actor type/name, event type, message key, JSON metadata, timestamp.
- `claim_pack_versions` — immutable PDF snapshot with score, breakdown and summary.
- `assistant_exchanges` — question, answer, citations, provider, grounded flag.

Migrations are Alembic-managed (`backend/alembic/versions/dcf171e95059_initial_sahaara_schema.py`); `app/scripts/bootstrap.py` applies them and adopts pre-Alembic databases by stamping head.

## Readiness

```
base = 45 · documents + 20 · readability + 20 · fields + 15 · consistency
score = max(0, base − min(20, 8 × blocking_issues))
```

| Component | Full marks when |
| --- | --- |
| Documents (45) | every required document type is present |
| Readability (20) | no uploaded document is unreadable |
| Fields (20) | all key fields extracted and none pending verification |
| Consistency (15) | hospital, dates, bill number/amount agree across documents |

Bands: `ready` ≥ 90, `nearly_ready` ≥ 70 with no blocking issue, `in_progress` ≥ 35, otherwise `getting_started`. Stages follow the same evidence: 1 intake, 2 documents, 3 gaps, 4 review, 5 pack.

The **next action** is chosen from a fixed priority so the senior sees one thing, not a backlog:

1. conflicting values → 2. unreadable document → 3. missing blocking document → 4. unverified field → 5. policy question worth asking → 6. generate the pack → 7. review.

## Retrieval and answering

1. The policy PDF is split into numbered clauses with section, heading and page.
2. Each clause is embedded through SIE (`BAAI/bge-m3`) when configured; lexical scoring works without it.
3. A question retrieves candidates by both signals, reranks them (`BAAI/bge-reranker-v2-m3` or lexical fallback), and keeps the top supported clauses.
4. The answer is generated from those clauses (LLM or template) and must carry citations; otherwise `grounded: false` and the UI says the policy does not answer it.
5. Guarantee intents are intercepted **before** generation and refused in the user's language.

## Permissions

`claim_for_user(db, claim_id, user, scope)` is the single gate used by every claim-scoped route. It resolves the claim, then:

- the owner passes any scope;
- a caregiver passes only if an `active` link exists for that user (by id or invited email) and the scope is in `link.permissions`;
- everything else is `403` with a message the UI can show verbatim.

Owner-only actions (`require_owner`) cover invites, approvals, permission edits, revokes and document deletion. Client-supplied ids, emails or roles never widen access.

## Frontend structure

- `SeniorShell` — large targets, five primary destinations, language and accessibility controls, sign-out.
- `CaregiverShell` — overview, assisted claims, documents, activity, permissions.
- TanStack Query keys: `claims`, `claim:{id}`, `claim-activity:{id}`, `caregivers:{id}`, `packs:{id}`, `document:{id}`, `exchanges:{id}`, `caregiver-overview`, `permission-scopes`, `system-status`.
- `i18n.tsx` merges per-language dictionaries over English, so a missing translation degrades to English rather than a key.
- `accessibility.tsx` applies text scale and high contrast to the document root and persists them locally.

## Failure modes and choices

| Failure | Behaviour |
| --- | --- |
| SIE unreachable / no key | Demo adapters, response labelled `demo`, no crash |
| OCR engine missing | Text layer still read; raster marked low confidence with message |
| LLM error | Falls back to grounded templates, `provider: "demo"` |
| Upload too large / wrong type | `400` with a plain message, nothing stored |
| Caregiver without scope | `403`, senior's UI unaffected |
| Pack requested with blockers | `409` listing what is missing |
| Token expired | `401`, the SPA clears the session and returns to login |

## Deployment topology

```
Vercel (static SPA) ──HTTPS──► Render web service (FastAPI + uvicorn)
                                   │
                                   ├── Render PostgreSQL (DATABASE_URL)
                                   ├── persistent disk (STORAGE_DIR)
                                   └── optional SIE / OpenAI APIs
```

CORS is restricted to configured origins, uploads are size- and type-checked before storage, and generated files are never served from a public directory.
