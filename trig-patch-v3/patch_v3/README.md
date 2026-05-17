# TRIG Platform — Patch v3

## What This Fixes

The Revenue Tracker upload was failing because:
1. The Kenya Excel file has **blank rows at the top** before headers — pandas was reading those as the headers
2. Column names had **trailing whitespace** (`"Total amount of work Done "` with a space)
3. **"Unnamed: 7", "Unnamed: 8"** columns confused the matcher
4. The auto-detect of the header row was missing

## How It Works Now

The tracker now:
1. **Scans the first 10 rows** to find the actual header row (the one with "Month" in it)
2. **Drops "Unnamed:" columns** (pandas placeholders)
3. **Strips whitespace** from column names automatically
4. **Tolerates Arabic month names** (يناير, فبراير, etc.)
5. **Each successful row writes to PostgreSQL**: PO → Activity → Invoice → Collection

---

## About Your SQL Database

**Your data is ALREADY connecting to PostgreSQL.** That's how the seed data appeared in your dashboards.

The architecture is:
```
Streamlit UI (port 8501)
        ↓ HTTP
FastAPI Backend (port 8000)
        ↓ SQLAlchemy + psycopg2
PostgreSQL Database (port 5432, container: trig-postgres)
```

Every successful upload writes rows to these tables in PostgreSQL:
- `purchase_order`
- `activity`
- `invoice`
- `collection`
- `project`
- `upload_batch` (audit log)

You can verify directly:
```powershell
docker exec -it trig-postgres psql -U postgres -d trig_platform -c "SELECT COUNT(*) FROM invoice;"
docker exec -it trig-postgres psql -U postgres -d trig_platform -c "SELECT invoice_number, total_amount FROM invoice ORDER BY created_at DESC LIMIT 10;"
```

---

## How to Apply

### 1. Place the patch file
Copy `app/services/etl/tracker.py` from this zip **over** your existing file:
```
trig-platform/trig/app/services/etl/tracker.py
```

### 2. Rebuild and restart
```powershell
cd "D:\Downloads\Telecom Revenue Intelligence & Governance Platform\trig-platform\trig"
docker compose down
docker compose build --no-cache api
docker compose up -d
```

(Only the API needs rebuilding since only the backend changed.)

### 3. Test
1. Open http://localhost:8501
2. Login: admin / admin
3. Go to **📊 Revenue Tracker** tab
4. Branch: Kenya Operations
5. Customer: Huawei
6. Year: 2026
7. Upload your `04-Kenya Revenue_Expenses Tracker (Kenya) 20260430.xlsx`

Expected result: **🟢 COMPLETED** or **🟡 PARTIAL** with rows written to DB.

### 4. Verify in SQL
After upload, check that data hit the DB:
```powershell
docker exec -it trig-postgres psql -U postgres -d trig_platform -c "SELECT * FROM invoice WHERE invoice_number LIKE 'TRK-INV-%' ORDER BY created_at DESC LIMIT 12;"
```

---

## If It Still Fails

Send me:
1. Logs: `docker compose logs api --tail=50`
2. A screenshot of the first 5 rows of your Excel file (open it in Excel and screenshot the visible area)

The improved tracker will now log exactly which columns it found:
```
Detected header row: N
Tracker columns after cleanup: [...]
Resolved columns: month=..., work=..., invoiced=..., paid=...
```

These logs will tell us exactly what's happening.
