# PoultryPro — Poultry Farm Management System

Web-based poultry farm management system built from the **PoultryPro Business Requirements Document (BRD v1.0)**.

## Architecture
- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, JWT (`PyJWT`), `bcrypt`, `openpyxl`, `reportlab`
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Recharts, Lucide Icons
- **Persistent Data**: SQLite database (`backend/poultrypro.db`); Excel is used for reports and exports
- **User Details**: JSON file (`backend/users.json`) automatically synchronized after user changes

## Key Guarantees & Business Rules
- **Zero fabricated initial data & no hardcoded credentials**: First-run setup creates the farm profile and administrator account (`POST /api/v1/auth/setup`, locked once initialized).
- **Auditable ledgers with idempotency**: Population, Egg Inventory, and Feed stock are computed strictly from signed ledger movements with unique `event_id` duplicate-submission protection.
- **Nonnegative balances enforced atomically**: Standard transactions cannot push bird population, usable egg stock, or feed stock below zero.
- **Internal shed transfers**: Paired `transfer_out` / `transfer_in` entries change shed balances without changing farm-wide live population.
- **Laying hens vs adult hens**: Dated `LayingStatusEvent` records track eligible and active laying hens; Hen-Day % returns `N/A` when denominator is zero.
- **Egg reconciliation**: `morning + afternoon + evening = good + small + cracked + dirty + rejected`; rejected eggs never inflate available stock.
- **Weight tracking separation**: Individual bird records and flock sample averages are stored, summarized, and charted separately (`N/A` when absent).
- **No double counting in Finance**: `Operating Profit = Recognized Revenue - Recorded Expenses`; `Cash Collected` and `Accounts Receivable` are reported separately; linked feed/health expenses enforce unique `(source_type, source_id)`.
- **Role-Based Access Control (RBAC)**: `admin`, `manager`, and `user` roles enforced on both API endpoints and UI routes. Existing `worker` accounts are migrated to `user` without removing the accounts.
- **Exports & Backups**: Filterable daily/monthly reports exported to **CSV**, **Excel (.xlsx)**, and **PDF**. Online SQLite backup/restore with integrity checks.
- **Period Summary Reports**: Executive summaries can be grouped by week, month, or year over a selected date range.
- **Section Exports**: Each data page exports its complete related records to a multi-sheet Excel workbook.
- **User Logs**: Admins can review account activity, authentication events, timestamps, and source IP addresses.

## Project Structure
```
backend/
  alembic/             # Database migrations
  app/
    api/v1/            # REST API routers
    core/              # Config, JWT security, RBAC dependencies
    db/                # SQLAlchemy base & engine/session
    models/            # Normalized relational models
    schemas/           # Pydantic request/response schemas
    services/          # Business rules, ledgers, alerts, reports, exports
  tests/               # Automated pytest suite
frontend/
  src/
    components/        # Shared UI library, Layout, ErrorBoundary
    lib/               # API client, Auth context, formatting helpers
    pages/             # Dashboard, Sheds, Livestock, Eggs, Weights, Feed,
                       # Health, Hatchery, Sales, Finance, Alerts, Reports, Admin
docs/
  BACKUP_AND_RESTORE.md
start-dev.ps1
```

## Quick Start (Windows PowerShell)

### Option 1: One-step script
```powershell
.\start-dev.ps1
```

### Option 2: Manual startup
**Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs: http://127.0.0.1:8000/docs  
Health check: http://127.0.0.1:8000/health

**Frontend:**
```powershell
cd frontend
npm run dev
```
App UI: http://localhost:5173

## Running Automated Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

## Frontend Production Build
```powershell
npm --prefix frontend run build
```

## Environment Configuration
- Backend: copy `backend/.env.example` to `backend/.env` (set `SECRET_KEY`; SQLite is the default database).
- Frontend: copy `frontend/.env.example` to `frontend/.env` if backend URL differs. Optional `VITE_DEMO_ADMIN_USERNAME` / `VITE_DEMO_ADMIN_PASSWORD`, `VITE_DEMO_MANAGER_USERNAME` / `VITE_DEMO_MANAGER_PASSWORD`, and `VITE_DEMO_USER_USERNAME` / `VITE_DEMO_USER_PASSWORD` settings enable the three role-specific buttons to fill credentials and sign in through the normal login endpoint. These values are included in the public browser bundle, so use only restricted demo accounts and remove them before production.

## PostgreSQL Migration Notes
1. Install `psycopg[binary]`.
2. Set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/poultrypro` in `backend/.env`.
3. Run `alembic upgrade head` inside `backend/`.
