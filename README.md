# Sahaara — Your Claim. Your Voice. Your Trusted Person.

**A voice-first AI-powered health-insurance claim companion for senior citizens and their families.**

Sahaara (सहारा / సహారా, meaning *support*) helps senior citizens in India navigate the often confusing process of preparing a health-insurance reimbursement claim. It transforms hospital documents, policy information, and missing paperwork into one organised, human-reviewable claim folder — one calm step at a time, in the language they are comfortable with.

**DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER**

[Demo](#demo) · [Features](#features) · [Architecture](#architecture) · [Tech Stack](#technology-stack) · [Getting Started](#getting-started)

---

## 1. The Problem

A hospital discharge is often followed by another stressful process: filing a health-insurance reimbursement claim.

Families may need to collect discharge summaries, itemised bills, prescriptions, investigation reports, policy documents, and bank details. A single missing document, unreadable bill, or inconsistent date can delay the process.

For many senior citizens, the experience is even more difficult:

- Insurance portals often assume familiarity with technical terminology.
- Instructions and documentation requirements can be difficult to understand.
- Most claim workflows are designed around English and desktop-first interfaces.
- Family members often need to help remotely, without taking control away from the claimant.
- Missing documents and errors may only be discovered after the family has left the hospital.

**Sahaara addresses this gap by making claim preparation accessible, understandable, and collaborative.**

## 2. Our Solution

Sahaara provides a guided, voice-first experience that helps a senior citizen understand what is needed, organise documents, identify gaps, and prepare a claim folder for human review.

Instead of overwhelming users with dashboards and complicated checklists, Sahaara focuses on three things:

1. **Speak naturally:** Explain the hospital visit using voice or text in English, Hindi, or Telugu.
2. **Know what to do next:** Receive one clear, actionable recommendation based on the current state of the claim.
3. **Get help without losing control:** Give a trusted family member specific permissions to assist with the process.

Sahaara is not an insurer, claims portal, or approval engine. It does not submit claims or guarantee insurance coverage or reimbursement. Its purpose is to help people prepare better-organised claims and understand their policy information.

## 3. Who We Build For

| User | Need | Sahaara's role |
|---|---|---|
| **Lakshmi Devi, 68 — Senior claimant** | Understand the claim process without feeling overwhelmed | Voice-first interaction, simple instructions, document guidance, and claim progress |
| **Ananya Rao, 34 — Daughter and caregiver** | Help remotely without taking over | Permission-scoped access, document uploads, progress visibility, and activity history |
| **Claim reviewer** | Review a complete and organised set of documents | A draft claim pack with extracted information, evidence, conflicts, and a sign-off section |

## 4. The Experience

### The Senior Home — The Heart of Sahaara

The senior home is designed to feel welcoming, calm, and easy to understand.

When a claimant opens Sahaara, they see:

- A friendly greeting such as **"Namaste, Amma!"**
- A prominent microphone button to begin speaking.
- A five-stage claim progress indicator.
- A clear readiness score.
- One primary **"What should I do next?"** action.
- Simple shortcuts to documents, the assistant, and family assistance.

The goal is to make the next step obvious without requiring the user to understand the entire insurance process.

### The Five-Stage Claim Journey

1. Understanding your hospital stay
2. Checking your documents
3. Fixing small gaps
4. Ready for your review
5. Claim folder prepared

The journey progresses as information is collected, documents are checked, and blocking issues are resolved.

## 5. Key Features

### For Senior Citizens

**Voice-first claim intake**
- Speak naturally instead of filling out lengthy forms.
- Supports English, Telugu, and Hindi interfaces.
- Uses browser speech recognition when available.
- Displays an editable transcript before creating a claim.
- Supports server-side transcription when configured.

**One next action at a time**
- Recommends the most important pending action.
- Prioritises conflicting information, unreadable documents, missing required documents, and remaining preparation steps.
- Updates automatically when the claim changes.

**Intelligent document processing**
- Upload policy documents, discharge summaries, bills, prescriptions, and investigation reports.
- Extract relevant fields from documents.
- Display the source page and supporting text for extracted information.
- Flag unreadable documents and low-confidence fields for verification.
- Allow users to review, replace, and delete documents.

**Policy assistant**
- Ask questions about policy coverage in natural language.
- Retrieve relevant policy clauses.
- Explain policy language in simpler terms.
- Display clause references, page numbers, and supporting quotations.
- Refuse unsupported answers and coverage guarantees.

**Claim readiness**
- Identify missing documents and inconsistent information.
- Highlight issues that need human verification.
- Recalculate readiness when documents or claim details change.

**Claim pack generation**
- Generate a downloadable, versioned PDF.
- Include claim information, document inventory, readiness, conflicts, and reviewer sign-off.
- Clearly mark every pack as a draft for human review.

### For Family Caregivers

**Consent-based assistance**
- Invite a trusted caregiver using a verification code.
- Select the permissions granted to that caregiver.
- Revoke access whenever required.

**Permission-scoped access**
- View claim progress and permitted documents.
- Upload documents only when permission is granted.
- Update claim information only when explicitly authorised.
- View an activity history of changes.

Caregivers cannot independently invite others, approve claims, change permissions, or revoke the senior's consent.

### Accessibility and Language

- English, Telugu, and Hindi interface support.
- Adjustable text sizes.
- High-contrast mode.
- Visible keyboard focus indicators.
- Reduced-motion support.
- Semantic headings and labelled controls.
- Telugu and Devanagari font support.

---

## 6. Demo

The project includes a guided demonstration with two fictional user accounts and a pre-populated claim.

**Open `/demo` in the application** to explore the walkthrough, account details, sample documents, policy clauses, and suggested questions.

### Demo Scenario

| Field | Demo information |
|---|---|
| Claimant | Lakshmi Devi, 68 |
| Caregiver | Ananya Rao, 34 |
| Hospital | Sunrise Multispeciality Hospital |
| Location | Hyderabad, India |
| Diagnosis | Acute gastroenteritis with dehydration |
| Hospital stay | 4–8 December 2026 |
| Policy | Sunrise Health Assurance |
| Policy number | SUN-2024-887231 |
| Sum insured | ₹5,00,000 |
| Bill number | SB-2026-1187 |
| Total bill | ₹84,500 |
| Claim ID | SAH-2026-0042 |

All people, hospitals, policy numbers, and financial amounts in the demonstration are fictional.

### Seeded Claim State

The demonstration begins with:

- Claim stage: 2 of 5
- Readiness: 60/100
- Conflicting admission dates
- Missing bank details
- One deliberately unreadable bill

### Suggested Two-Minute Walkthrough

1. Open the landing page and explore Sahaara's purpose.
2. Sign in as Lakshmi Devi using the demo account.
3. Explore the Senior Home and its claim progress.
4. Open the suggested next action and resolve the date conflict.
5. Upload the missing bank-details document or use the labelled sample.
6. Ask the policy assistant: *"Is the room rent covered?"*
7. Review the cited policy clause and its source.
8. Generate and preview the draft claim PDF.
9. Sign in as Ananya Rao to explore the caregiver experience and granted permissions.

The demo can be reset from the login screen.

**Demo accounts:** Lakshmi Devi (Senior) and Ananya Rao (Caregiver). Demo sign-in does not require a password.

---

## 7. How the Intelligence Works

Sahaara combines document processing, information extraction, policy retrieval, and deterministic claim-readiness logic.

### System Workflow

**Voice and claim intake**

Voice / typed input → Speech-to-text (when configured) → Intent and field extraction → Claim information

**Document processing**

Uploaded documents → PDF text extraction → OCR when needed → Structured field extraction → Source verification

**Policy understanding**

Policy PDF → Clause extraction → Chunking → Embeddings → Hybrid retrieval → Reranking → Grounded response with citations

**Claim readiness**

Extracted information + document status + consistency checks → Deterministic readiness calculation → Next recommended action

### Document Intelligence

The document pipeline uses:

- `pypdf` for PDF text extraction.
- Tesseract OCR when installed and applicable.
- Regex and label-aware extraction.
- SIE GLiNER for entity extraction when configured.
- Page-level source references and supporting quotations.
- Confidence values to identify fields requiring verification.

Low-confidence information is marked for human verification rather than silently treated as correct.

### Policy Retrieval and Question Answering

The policy assistant follows a retrieval-grounded approach:

1. Extract policy text and divide it into clauses.
2. Generate embeddings for semantic retrieval.
3. Combine lexical and vector retrieval.
4. Rerank relevant clauses.
5. Generate an answer using retrieved evidence or a grounded template.
6. Display supporting clause references, page numbers, and quotations.

Answers without sufficient supporting evidence are refused.

### Deterministic Claim Readiness

Claim readiness, document requirements, conflicts, and next actions are calculated by backend Python logic — not decided by an LLM.

The current readiness formula is:

`Readiness = 45 × document completeness + 20 × readability + 20 × field completeness + 15 × consistency − min(20, 8 × blocking issues)`

The components are normalised by the implementation before scoring.

The system prioritises resolving blocking issues before presenting the claim pack as ready for review.

**Important:** A readiness score is an indication of document preparation, not an estimate of claim approval probability.

---

## 8. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 18, TypeScript, Vite |
| Styling and UI | Tailwind CSS, shadcn-style components, Lucide |
| Frontend state and data | React Router, TanStack Query |
| Forms and validation | React Hook Form, Zod |
| Backend | Python 3.12, FastAPI |
| API validation | Pydantic v2 |
| Database | SQLAlchemy 2, SQLite / PostgreSQL |
| Migrations | Alembic |
| Document processing | pypdf, Pillow, Tesseract |
| AI and information extraction | Superlinked SIE, GLiNER, BGE-M3 |
| Retrieval | Lexical + vector retrieval and reranking |
| Language model | OpenAI-compatible LLM API |
| Speech processing | Browser speech recognition / configured SIE Whisper |
| PDF generation | ReportLab |
| Backend testing | pytest |
| Frontend testing | Vitest, Testing Library |

---

## 9. Architecture

Sahaara follows a modular full-stack architecture.

```text
                    SENIOR / CAREGIVER
                            |
                            v
                 React + TypeScript Frontend
                            |
                     FastAPI REST API
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      Authentication   Claim Management   Permissions
          |                 |                 |
          +-----------------+-----------------+
                            |
                      Service Layer
                            |
       +--------------------+--------------------+
       |                    |                    |
       v                    v                    v
 Document Processing   Policy Retrieval     Voice / NLU
       |                    |                    |
       v                    v                    v
 OCR + Extraction      Embeddings + Rerank   Transcription
       |                    |                    |
       +--------------------+--------------------+
                            |
                 Readiness + Next Action
                            |
              +-------------+-------------+
              |                           |
              v                           v
        Activity Audit               Claim Pack PDF
              |
              v
       SQLite / PostgreSQL
```

### Backend Modules

- `auth` — authentication and session management
- `claims` — claim creation and management
- `voice` — voice intake and transcription
- `documents` — uploads, extraction, and review
- `policy` — policy questions and retrieval
- `caregivers` — invitations and permissions
- `activity` — audit trail
- `claim_packs` — draft PDF generation
- `system` — integration status and health information

### Frontend Pages

- Landing
- Login
- Demo Guide
- Onboarding
- Senior Home
- Claim Overview
- Claim Creation
- Documents
- Document Review
- Policy Assistant
- Family
- Activity
- Claim Pack
- Caregiver Overview
- Caregiver Claims
- Caregiver Documents
- Caregiver Permissions
- Caregiver Activity

For additional implementation details, see [`docs/architecture.md`](docs/architecture.md) and [`docs/api.md`](docs/api.md).

---

## 10. Real Integrations vs Demo Mode

Sahaara distinguishes between real integrations and demonstration fallbacks.

| Capability | When configured | Without credentials / dependencies |
|---|---|---|
| SIE embeddings | Real embedding API calls | Deterministic demo adapter |
| SIE reranking | Real reranking API calls | Demo retrieval fallback |
| GLiNER extraction | Configured entity extraction | Regex and rule-based extraction |
| Speech-to-text | Configured transcription provider | Labelled seeded demo transcript |
| PDF text extraction | Real `pypdf` processing | Same |
| Scanned document OCR | Tesseract when installed | Explicit low-confidence result |
| Policy answers | Grounded LLM response | Grounded template response |
| Email/SMS invitations | Not implemented | Verification code displayed in demo |
| Database | PostgreSQL when configured | SQLite locally |

The API endpoint `/api/system/status` reports integration modes.

Demo functionality is labelled in the interface wherever applicable. The system does not represent simulated integrations as live services.

**Integration note:** SIE and LLM paths are implemented against their configured APIs, but live behaviour must be verified with valid credentials.

---

## 11. Privacy, Permissions and Safety

Sahaara is designed around the principle that the senior claimant remains in control.

- Caregiver access is checked server-side using stored permissions.
- Client-supplied roles and IDs are not trusted for authorisation.
- Owner-only operations are separated from caregiver operations.
- Document files are stored outside the public frontend directory.
- Documents are accessed through authenticated endpoints.
- Meaningful actions are recorded in the activity history.
- Permission changes are visible to the senior.
- Policy responses require supporting evidence.
- Unsupported coverage questions and approval guarantees are refused.
- No claim is automatically submitted to an insurer.

Every generated claim pack carries the disclaimer:

**DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER**

Sahaara is not a medical device and does not provide legal, insurance, or financial advice.

---

## 12. Testing

The project includes automated backend and frontend tests covering the main user journeys and safety boundaries.

### Backend Coverage

- Voice intake in English and Telugu.
- Document extraction and source quotations.
- Conflicting claim information.
- Readiness calculation and next-action selection.
- Policy retrieval and citation requirements.
- Unsupported policy questions.
- Caregiver invitations and permission enforcement.
- Owner-only operations and unauthorised requests.
- PDF disclaimer and claim-pack versioning.
- Invalid uploads and unreadable documents.
- Activity ordering and demo reset.

### Frontend Coverage

- Language switching and persistence.
- Senior Home greeting, microphone, progress, and next action.
- Caregiver permission boundaries.
- Accessibility-related rendering checks.

### Run Tests

```bash
# Backend
cd backend
python -m pytest

# Frontend
cd frontend
npm test

# Production build
npm run build
```

The README's current test report lists 54 backend tests and 7 frontend tests. Re-run the suites before submission and update the counts to match the actual results.

---

## 13. Getting Started

### Prerequisites

- Python 3.12
- Node.js 20+
- npm
- Git

Optional:
- SIE API key
- OpenAI-compatible LLM API key
- Tesseract OCR installation
- PostgreSQL database

### 1. Clone the Repository

```bash
git clone https://github.com/rmanne24/Sahaara.git
cd Sahaara
```

### 2. Set Up the Backend

```bash
cd backend

# Create the virtual environment
python -m venv ../.venv
```

**Windows PowerShell:**

```powershell
../.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
```

**macOS / Linux:**

```bash
../.venv/bin/python -m pip install -r requirements-dev.txt
```

Create your environment file:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

### 3. Initialise the Database

From the repository root:

**Windows:**

```powershell
.venv/Scripts/python.exe -m app.scripts.bootstrap
```

**macOS / Linux:**

```bash
.venv/bin/python -m app.scripts.bootstrap
```

This initialises the database and seeds the demonstration data when needed.

### 4. Start the Backend

From the `backend` directory:

**Windows:**

```powershell
../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**macOS / Linux:**

```bash
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Backend API documentation:

`http://127.0.0.1:8000/docs`

### 5. Start the Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open:

**http://127.0.0.1:5173**

Choose Lakshmi Devi or Ananya Rao to explore the demonstration.

### 6. Reset Demo Data

From the `backend` directory:

```bash
../.venv/Scripts/python.exe -m app.scripts.seed
```

Use the equivalent `.venv/bin/python` command on macOS or Linux.

---

## 14. Environment Variables

Copy `.env.example` to `.env` and configure the values you need.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Database connection; SQLite by default |
| `SECRET_KEY` | Session token signing |
| `APP_ENV` | Application environment |
| `STORAGE_DIR` | Document storage location |
| `MAX_UPLOAD_BYTES` | Maximum upload size |
| `CORS_ORIGINS` | Allowed frontend origins |
| `GOOGLE_CLIENT_ID` | Optional Google sign-in |
| `ACCESS_TOKEN_TTL_MINUTES` | Session duration |
| `SIE_API_KEY` | Superlinked SIE integration |
| `SIE_BASE_URL` | SIE API host |
| `SIE_EMBEDDING_MODEL` | Embedding model |
| `SIE_RERANK_MODEL` | Reranking model |
| `SIE_EXTRACT_MODEL` | Entity extraction model |
| `LLM_PROVIDER` | LLM provider selection |
| `OPENAI_API_KEY` | Optional LLM API key |
| `OPENAI_BASE_URL` | OpenAI-compatible API endpoint |
| `OPENAI_MODEL` | Configured language model |
| `STT_PROVIDER` | Speech-to-text provider |
| `OCR_PROVIDER` | OCR provider |
| `VITE_API_URL` | Backend API origin for production frontend |

Never commit API keys, private credentials, or real claimant documents to the repository.

---

## 15. Limitations

Sahaara is a prototype focused on claim preparation and accessibility.

Current limitations include:

- Document extraction is primarily tuned for English documents.
- Telugu and Hindi scanned-document extraction is not yet reliable.
- OCR quality depends on scan quality and the availability of Tesseract.
- Email and SMS invitation delivery are not implemented.
- Live SIE and LLM behaviour requires valid credentials and further verification.
- The interface focuses on one active claim per senior, although the API supports multiple claims.
- There is no insurer integration, e-signature, or payment tracking.
- Policy interpretation must be checked by a human against the original policy.

These limitations are made explicit rather than hidden behind simulated functionality.

---

## 16. Future Scope

Potential improvements include:

- Reliable Telugu and Hindi OCR and document extraction.
- Human-in-the-loop correction workflows.
- Real SMS/email caregiver invitations with signed, expiring consent links.
- Insurer-specific document checklists.
- Support for more complex policy structures and multiple claims.
- Offline-first document capture for poor connectivity.
- Family-level claim timelines.
- Reviewer workspaces for hospital help desks and TPAs.

---

## 17. Deployment

The repository includes deployment configuration for:

**Backend**
- Render web service.
- Managed PostgreSQL database.
- Environment-based configuration.
- Persistent storage for uploaded and generated documents.

**Frontend**
- Vercel deployment.
- SPA route rewrites.
- Configurable backend API origin.

For production deployment:

1. Configure PostgreSQL and production environment variables.
2. Set a secure `SECRET_KEY`.
3. Configure frontend origins in `CORS_ORIGINS`.
4. Configure persistent document storage.
5. Set `VITE_API_URL` to the deployed backend.
6. Seed the demonstration data where required.
7. Verify the health endpoint and authentication flows.

SQLite is intended for local development and demonstration, not production deployment.

---

## 18. Repository Structure

```text
Sahaara/
├── backend/
│   ├── app/
│   │   ├── api/routes/
│   │   ├── core/
│   │   ├── db/
│   │   ├── services/
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── orchestrator.py
│   │   └── main.py
│   ├── alembic/
│   ├── tests/
│   ├── scripts/
│   ├── storage/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── lib/
│   │   └── locales/
│   ├── tests/
│   └── package.json
├── docs/
│   ├── architecture.md
│   └── api.md
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── render.yaml
└── vercel.json
```

---

## 19. License

This project is licensed under the **MIT License**. See [`LICENSE`](LICENSE) for details.

---

## 20. Our Vision

A hospital stay is already difficult. Understanding insurance paperwork should not make it harder.

We believe senior citizens should not have to depend entirely on someone else to understand their own claims. They should be able to speak, ask questions, understand what is missing, and decide who they trust to help.

**Sahaara puts the claimant first — with a voice, a clear next step, and a trusted person by their side.**

*Your Claim. Your Voice. Your Trusted Person.*
