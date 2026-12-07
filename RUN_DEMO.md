# Sahaara — run the demo from the zip

This folder is the complete project. It intentionally does **not** include the Python
virtual environment, `node_modules`, the local SQLite database or generated storage, so the
first run recreates them. Nothing else is missing.

## 1. Prerequisites

- Python 3.11 or newer (`py -3 --version` on Windows, `python3 --version` on macOS/Linux)
- Node.js 20 or newer (`node --version`)

## 2. Backend (terminal 1)

```bash
cd backend
python -m venv ../.venv
# Windows:
../.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
# macOS / Linux:
../.venv/bin/python -m pip install -r requirements-dev.txt

# migrate + seed the demo case (safe to run again; it only seeds when empty)
cd ..
.venv/Scripts/python.exe -m app.scripts.bootstrap     # macOS/Linux: .venv/bin/python
cd backend
../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API is at <http://127.0.0.1:8000> and its docs at <http://127.0.0.1:8000/docs>.

## 3. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open <http://127.0.0.1:5173>.

## 4. What to click

- **Guided demo page:** <http://127.0.0.1:5173/demo> — every account, document, policy
  clause, question and walkthrough step, with one-click sign-in.
- **Sign in as Lakshmi** (senior, no password) and follow the single next action.
- **Sign in as Ananya** (caregiver) to see the permission-scoped view.
- **Reset demo data** on the sign-in screen restores the original seeded state.

Demo accounts: `lakshmi.devi@example.com` (senior) and `ananya.rao@example.com` (caregiver).
No password is used — these are seeded personas.

## 5. Optional: Google sign-in

1. In Google Cloud Console create an **OAuth client ID → Web application**.
2. Add authorised JavaScript origins: `http://localhost:5173` and
   `http://127.0.0.1:5173`.
3. Put the client id in `backend/.env`:

   ```env
   GOOGLE_CLIENT_ID=1234567890-abcdef.apps.googleusercontent.com
   ```

4. Restart the backend. A **Sign in with Google** button appears on `/login`. On a first
   Google sign-in the app creates that person's own copy of the demo claim, so they can use
   every screen immediately.

No client secret is needed: the browser receives a Google ID token and the API verifies its
audience against `GOOGLE_CLIENT_ID`.

## 6. Tests (optional)

```bash
cd backend && ../.venv/Scripts/python.exe -m pytest      # 54 passed
cd frontend && npm test                                  # 7 passed
cd frontend && npm run build
```

## 7. Everything is fictional

People, hospital, policy number and amounts are invented. Sahaara never submits a claim and
never promises approval. The claim pack is always stamped
**DRAFT — FOR HUMAN REVIEW — NOT SUBMITTED TO INSURER**.
