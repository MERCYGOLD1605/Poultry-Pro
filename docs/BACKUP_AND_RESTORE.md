# PoultryPro — Backup & Restore Procedure

## Overview
PoultryPro uses SQLite in WAL mode with foreign keys enabled for local pilot deployments. Consistent backups are created using Python's `sqlite3.Connection.backup()` online backup API so backups can safely be taken while the application is running.

## Backup via Web UI (Recommended — Admin Only)
1. Sign in as an **Admin** user.
2. Open **Administration → Backups**.
3. Click **Create Backup**.
4. Optionally click **Download** to store a copy off-machine (external drive or encrypted cloud storage).

## Backup via API
```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/admin/backups `
  -H "Authorization: Bearer <ADMIN_JWT_TOKEN>"
```

## Restore via Web UI (Admin Only)
1. Open **Administration → Backups**.
2. Locate the snapshot and click **Restore**.
3. PoultryPro automatically:
   - Verifies the backup file passes `PRAGMA integrity_check`.
   - Saves a **pre-restore safety snapshot** (`*_pre_restore.db`).
   - Replaces the live database using the SQLite backup API.
4. Refresh the page and verify dashboard counts match expected balances.

## Offline Restore (Manual CLI)
1. Stop the backend server.
2. Copy your verified `.db` backup file over `backend/poultrypro.db` (remove stale `poultrypro.db-wal` and `poultrypro.db-shm` files if present).
3. Verify integrity:
   ```powershell
   backend\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('backend/poultrypro.db'); print(c.execute('PRAGMA integrity_check').fetchone())"
   ```
4. Restart the backend server.

## PostgreSQL Deployments
For production PostgreSQL databases, use `pg_dump` and `pg_restore`:
```bash
pg_dump "$DATABASE_URL" -Fc -f poultrypro_backup.dump
pg_restore --clean --if-exists -d "$DATABASE_URL" poultrypro_backup.dump
```
