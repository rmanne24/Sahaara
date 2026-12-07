# Sahaara — a voice-first health-insurance claim companion

Sahaara (सहारा / సహారా, "support") helps an Indian senior and the family member who assists them turn a hospital discharge pile into an organised health-insurance claim — one calm step at a time, in the language they think in.

It is **not** an insurer, a claims portal, or an approval engine. Sahaara prepares a complete, human-reviewable claim folder and explains the policy in plain language. **No claim is ever submitted automatically, and no screen promises approval.**

> DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER

---

## 1. The problem

A reimbursement claim after a hospital stay typically needs a discharge summary, itemised bills, prescriptions, investigation reports, the policy document and cancelled-cheque or bank proof. Families discover the gaps weeks later, after the hospital has stopped answering the phone. Portals assume English, desktop use, and familiarity with words like "pre-authorisation", "deductible" and "sub-limit". Seniors often hand the whole thing to a son or daughter who is not in the same city.

Sahaara puts the senior in control of a five-stage journey, speaks their language, asks for exactly one next action at a time, and keeps a caregiver involved only with explicit, revocable permission.

## 2. Who it is for

| Person | What they need | What Sahaara gives them |
| --- | --- | --- |
| **Lakshmi Devi, 68** — the claimant | To not feel lost or stupid; to know the one thing to do next | A huge mic button, "Namaste, Amma!", one clear action, reassurance, Telugu/Hindi/English |
| **Ananya Rao, 34** — daughter, remote caregiver | To see progress without taking over | A permission-scoped overview, documents, next action, full audit trail |
| **A reviewer / insurer** | A tidy folder that can be checked | A paginated PDF pack with sources, conflicts and a reviewer sign-off block |

## 3. The 2-minute demo

0. Open **`/demo`** — the guided demo page lists both accounts, every prefilled claim field, all seven documents, the ten policy clauses, suggested questions and an eight-stop walkthrough with one-click sign-in. Or download the project zip from that page.
1. Open the app → **Landing** explains the promise and the limits.
2. **Sign in as Lakshmi (senior)** → the home screen greets her, shows step 2 of 5, the score **60/100**, and exactly one next action.
3. The next action is a **date conflict**: the discharge summary says 4 December, the bill says 5 December. Tap it, pick the correct date, watch readiness recompute.
4. Upload the missing **bank details** (or use the labelled sample document) → the blocking issue clears.
5. Ask the assistant *"Is the room rent covered?"* → an answer grounded in the policy, with the clause, page and quote.
6. Open **Claim pack** → generate a **DRAFT** PDF, preview it inline, download it.
7. Sign out, **sign in as Ananya (caregiver)** → same claim, only the five permissions Lakshmi granted, no ability to invite or revoke.
8. **Reset demo data** on the login screen returns everything to the seeded state.

## 4. Feature overview

### Senior experience
- **Voice intake** — MediaRecorder → `POST /api/claims/voice`; transcript is shown, editable, and only creates a claim after an explicit confirmation. Browser speech recognition (when available) gives live words; the server transcription uses SIE Whisper when configured, otherwise a clearly labelled demo transcript.
- **One next action** — derived deterministically from readiness (conflict → unreadable document → missing blocking document → policy question → pack), never a list of chores.
- **Five stages** — Understanding your hospital stay → Checking your documents → Fixing small gaps → Ready for your review → Claim folder prepared.
- **Documents** — upload types, quality feedback, per-document field review with page and source quote, replace/delete.
- **Policy assistant** — grounded answers with clause citations; refuses coverage guarantees in all three languages.
- **Family** — invite a caregiver with a verification code, choose permissions, revoke at any time.
- **Activity** — the full audit trail of who did what.
- **Claim pack** — versioned draft PDF with readiness, conflicts, document list and reviewer sign-off.
- **Accessibility** — 3 text sizes, high contrast, visible focus rings, reduced-motion support, keyboard dialogs, semantic headings, labelled controls, `lang` switching and Telugu/Devanagari font classes.

### Caregiver experience
- Permission-scoped overview of assisted claims, pending tasks, documents and activity.
- Upload only when `upload_documents` is granted; edit claim information only with `update_claim_information`.
- A read-only **Your permissions** page so the caregiver always knows the boundary.
- Cannot invite, approve, change permissions or revoke — those routes require the senior as owner.

## 5. The demo case (fictional)

- **Claimant:** Lakshmi Devi, 68, Hyderabad
- **Hospital:** Sunrise Multispeciality Hospital — acute gastroenteritis with dehydration, 4–8 December 2026
- **Policy:** Sunrise Health Assurance, `SUN-2024-887231`, sum insured ₹5,00,000
- **Bill:** `SB-2026-1187`, ₹84,500
- **Documents:** policy (10 clauses), discharge summary, two readable bills, one deliberately blurred JPG bill, prescription, investigation report
- **Seeded state:** claim `SAH-2026-0042`, stage 2, readiness **60/100**, blocking issues: `conflicting_admission_dates`, `missing_bank_details`, `unreadable_document`
- People, hospitals, policy numbers and amounts are invented. Documents are generated by `backend/app/scripts/generate_synthetic_docs.py`.

## 6. How the intelligence works

```
voice / typed text ──► NLU (intent + fields) ──► claim
documents ──► text layer (pypdf) ──► OCR (Tesseract if installed) ──► extraction (regex + SIE GLiNER)
policy PDF ──► clause split ──► embeddings (SIE BGE-M3) ──► lexical + vector retrieval ──► rerank ──► LLM/templates
                                                                     │
                                                             citations + guardrails
readiness = 45 documents + 20 readability + 20 fields + 15 consistency − min(20, 8 × blocking)
```

- **Deterministic core.** Readiness, conflicts, missing documents and the next action are pure Python; they never depend on an LLM.
- **Extraction** is table-layout and label aware, with per-field confidence, page number and the exact source quote. Low confidence becomes `needs_verification`.
- **Retrieval** combines lexical scoring with SIE embeddings when a key is present, then reranks. Answers must carry at least one clause citation or they are refused as unsupported.
- **Guardrails.** The assistant never guarantees approval or coverage, never says a claim will be paid, and refuses to submit anything.

## 7. Real vs demo

| Capability | With credentials | Without credentials (default) |
| --- | --- | --- |
| SIE embeddings / rerank / GLiNER / Whisper | Real calls to `api.superlinked.com` | Deterministic adapters, labelled `demo` in API and UI |
| Speech to text | SIE Whisper | Seeded transcript in en/te/hi, clearly marked demo, editable before use |
| PDF text | Always real (`pypdf`) | Same |
| Scanned image OCR | Tesseract when installed | Low-confidence result with an explicit "could not read clearly" message |
| Policy answers | OpenAI-compatible LLM grounded on retrieved clauses | Grounded template answers, no LLM |
| Email/SMS invites | Not implemented | Verification code shown on screen (demo delivery), marked as such |
| Database | PostgreSQL via `DATABASE_URL` | SQLite file |

Nothing pretends to be live: `/api/system/status` reports each integration's mode, and the UI shows a **Demo** badge where relevant.

## 8. Tech stack

**Frontend** React 18, TypeScript, Vite, Tailwind, shadcn-style primitives, Lucide icons, React Router, TanStack Query, React Hook Form + Zod, Vitest + Testing Library.
**Backend** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, ReportLab, pypdf, Pillow, httpx, pytest.
**Data** SQLite locally, PostgreSQL in deployment (JSONB-compatible JSON columns).

## 9. Repository layout

```
backend/
  app/
    api/routes/        auth, claims, voice, documents, policy, caregivers,
                       activity, claim_packs, system
    core/              config, security (HMAC demo tokens)
    db/                engine + session
    services/          sie, ocr, extraction, nlu, stt, retrieval, llm,
                       readiness, next_action, permissions, activity, pdf, storage
    scripts/           bootstrap, seed, generate_synthetic_docs
    models.py  schemas.py  serializers.py  orchestrator.py  main.py
  alembic/             migrations (initial schema)
  tests/               58 tests across the 25 required scenarios
  storage/             uploaded + generated files (created at runtime)
  requirements.txt  requirements-dev.txt  .env.example  alembic.ini
frontend/
  public/
    sahaara-demo.zip   Downloadable copy of this project (served at /sahaara-demo.zip)
  src/
    pages/             Landing, Login, DemoGuide, Onboarding, SeniorHome, ClaimOverview,
                       ClaimCreate, Documents, DocumentReview, Assistant, Family,
                       Activity, ClaimPack, CaregiverOverview, CaregiverClaims,
                       CaregiverClaim, CaregiverDocuments, CaregiverPermissions,
                       CaregiverActivity, NotFound
    components/        AppShell, VoiceCard, DocumentUploader, ClaimProgress,
                       NextActionCard, QuickActions, StatusBadge, Preferences…
    lib/               api, auth, i18n, accessibility, utils
    locales/           en/en2, te/te2, hi/hi2
  tests/               i18n, senior home, caregiver permissions
docs/
  architecture.md  api.md
```

## 10. Run it locally

Prerequisites: Python 3.12, Node 20+.

```bash
# Backend
cd backend
cp .env.example .env                  # optional: fill SIE_API_KEY / OPENAI_API_KEY
python -m venv ../.venv               # once
../.venv/Scripts/python.exe -m pip install -r requirements-dev.txt   # macOS/Linux: ../.venv/bin/python
cd ..
.venv/Scripts/python.exe -m app.scripts.bootstrap    # migrate + seed demo data if empty
cd backend
../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# Frontend (second terminal)
cd frontend
npm install
npm run dev            # http://127.0.0.1:5173
```

Open <http://127.0.0.1:5173>, choose **Lakshmi Devi** or **Ananya Rao** — demo sign-in needs no password. API docs: <http://127.0.0.1:8000/docs>.

Reset the demo at any time:

```bash
cd backend && ../.venv/Scripts/python.exe -m app.scripts.seed
```

## 11. Environment variables

| Name | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./sahaara.db` | PostgreSQL in deployment |
| `SECRET_KEY` | dev value | HMAC signing for demo tokens |
| `GOOGLE_CLIENT_ID` | empty | Enables **Sign in with Google**; the API verifies the Google ID token's audience against this client id (no client secret) |
| `ACCESS_TOKEN_TTL_MINUTES` | `720` | Session length |
| `APP_ENV` | `development` | `production` tightens CORS/docs |
| `STORAGE_DIR` | `./storage` | Uploaded and generated files |
| `MAX_UPLOAD_BYTES` | `10485760` | Upload limit |
| `CORS_ORIGINS` | localhost Vite | Comma-separated allowed origins |
| `SIE_API_KEY` | empty | Enables SIE embeddings, rerank, GLiNER, Whisper |
| `SIE_BASE_URL` | `https://api.superlinked.com` | SIE host |
| `SIE_EMBEDDING_MODEL` | `BAAI/bge-m3` | Embeddings |
| `SIE_RERANK_MODEL` | `BAAI/bge-reranker-v2-m3` | Rerank |
| `SIE_EXTRACT_MODEL` | `urchade/gliner_multi-v2.1` | Entity extraction |
| `LLM_PROVIDER` | `auto` | `openai` / `demo` |
| `OPENAI_API_KEY` | empty | Enables grounded LLM answers |
| `OPENAI_BASE_URL` | `https://api.openai.com/v1` | Any OpenAI-compatible endpoint |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model name |
| `STT_PROVIDER` | `auto` | `sie` / `openai` / `demo` |
| `OCR_PROVIDER` | `auto` | `tesseract` / `demo` |
| `VITE_API_URL` (frontend) | empty | Backend origin in production; empty uses the Vite proxy |

## 12. Tests

```bash
cd backend && ../.venv/Scripts/python.exe -m pytest      # 54 passed
cd frontend && npm test                                  # 7 passed
cd frontend && npm run build                             # tsc -b + vite build
```

Backend suites cover voice intake (en/te), extraction and source quotes, conflicts and readiness, policy retrieval with citations, caregiver permission enforcement, PDF disclaimer text, guarantee refusal, invalid uploads, claim-pack versioning, activity ordering and demo reset. Frontend suites cover language switching (en → te → hi, persisted), the senior home's greeting/next action/mic label/progress, and the caregiver permission boundary.

The 25 required scenarios map to tests as follows:

| # | Scenario | Where |
| --- | --- | --- |
| 1–2 | Voice intake in Telugu / English | `test_auth_and_voice.py` |
| 3 | Field extraction with page + quote | `test_documents_and_readiness.py` |
| 4 | Conflicting values surface | same |
| 5 | Readiness score and stage | same |
| 6 | Policy answer cites a clause | `test_policy_and_caregiver.py` |
| 7 | Ungrounded question refused | same |
| 8–12 | Caregiver invite, approve, permissions, revoke, 403s | same |
| 13 | PDF contains the DRAFT disclaimer | `test_claim_pack_and_activity.py` |
| 14 | Guarantee request refused in en/te/hi | `test_policy_and_caregiver.py` |
| 15 | Invalid file type/size rejected | `test_documents_and_readiness.py` |
| 16 | Unreadable scan flagged | same |
| 17 | Missing bank details blocks pack | `test_claim_pack_and_activity.py` |
| 18 | Pack blocked below threshold | same |
| 19 | Next action changes with state | `test_documents_and_readiness.py` |
| 20 | Activity trail order | `test_claim_pack_and_activity.py` |
| 21 | Demo reset | `test_zz_demo_reset.py` |
| 22 | Language switch (frontend) | `frontend/tests/i18n.test.tsx` |
| 23 | Senior home accessibility/render | `frontend/tests/senior-home.test.tsx` |
| 24 | Caregiver permission UI | `frontend/tests/caregiver-permissions.test.tsx` |
| 25 | Claim pack preview/download auth | `test_claim_pack_and_activity.py` |

## 13. Privacy and safety

- Caregiver access is decided server-side from the database, never from a client-supplied role or id.
- Every claim route checks `view_progress` or a stronger scope; owner-only actions are separate.
- Documents are stored outside the public directory and served only through authenticated endpoints.
- Every meaningful change writes an activity event; permission changes are visible to the senior.
- The assistant refuses approval/coverage guarantees and marks unsupported answers.
- No claim is submitted anywhere. The PDF says so on every page.

## 14. Limitations

- Document extraction is tuned for English documents; Telugu/Hindi scans are not yet extracted reliably.
- OCR quality depends on Tesseract and scan quality; the blurred sample is intentionally unreadable.
- Email/SMS delivery is not wired: invitation codes appear on screen and are labelled as demo delivery.
- The SIE and LLM paths are implemented against the documented APIs but were exercised here without keys, so their live behaviour is unverified in this environment.
- Single-claim focus per senior in the UI; the API supports multiple claims.
- No e-signature, no insurer integration, no payment tracking.
- Not a medical device and not legal or financial advice.

## 15. Deployment

- **Backend:** `render.yaml` describes a Python web service running `python -m app.scripts.bootstrap` as a pre-deploy step and `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, with a managed PostgreSQL database. Set `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS` and optionally `SIE_API_KEY` / `OPENAI_API_KEY` / `STORAGE_DIR` (attach a persistent disk, e.g. `/var/data`). SQLite is not suitable for production.
- **Frontend:** `vercel.json` builds `frontend/`, rewrites SPA routes to `index.html`, and expects `VITE_API_URL` to point at the deployed API origin.
- After deploying, add the frontend origin to `CORS_ORIGINS`, run the seed script once, and verify `/health`.

## 16. What we would do next

1. Real SMS/email delivery with a signed, expiring consent link.
2. Insurer-specific checklists and policy parsing from real PDFs.
3. Telugu/Hindi OCR and extraction with a human-in-the-loop correction queue.
4. Multi-claim timeline for a family, plus offline-first capture for poor connectivity.
5. Reviewer workspace for a hospital help-desk or insurer TPA.

## 17. Sign-in

Two sign-in paths coexist:

- **Demo personas (always on).** Lakshmi Devi and Ananya Rao sign in with no password. These are seeded rows, marked `is_demo`.
- **Sign in with Google (optional).** Set `GOOGLE_CLIENT_ID` in `backend/.env` to the public client id of a Google **Web application** OAuth client, and add `http://localhost:5173` and `http://127.0.0.1:5173` as authorised JavaScript origins. The login page loads Google Identity Services, receives an ID token in the browser, and `POST /api/auth/google` verifies it against Google's tokeninfo endpoint (audience, verified email, expiry) before issuing a Sahaara session. On a first sign-in the person gets their own copy of the demo claim (`seed_personal_claim`), so every screen is immediately usable. No client secret is stored. The frontend reads `GET /api/auth/providers` first, so no Google button is shown when the server is not configured.

`/demo` is public and read-only: it exposes only the fictional seeded case.

## 18. License

MIT — see [LICENSE](LICENSE). The demo people, hospital, policy and amounts are fictional; do not present them as real claims.
