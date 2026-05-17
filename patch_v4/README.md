# TRIG Platform — Final Patch v4

## What This Fixes

**Error you're hitting:** `ModuleNotFoundError: No module named 'ui.utils.config'`

**Root cause:** The current project has a hybrid mix:
- `ui/app.py` imports `from ui.utils.config import APP_NAME` — but `ui/utils/config.py` doesn't exist
- `ui/app.py` also imports `from ui.utils.api_client import client` — but the current `api_client.py` only has functions, no `client` object

This patch fixes BOTH:
1. ✅ Creates the missing `ui/utils/config.py`
2. ✅ Rewrites `ui/utils/api_client.py` to expose BOTH the function-style API AND a `client` singleton (backward compatible)
3. ✅ Provides all UI views in a fresh `ui/views/` folder
4. ✅ Provides the working Revenue Tracker backend

---

## How to Apply (Simple)

### Step 1: Extract this zip

You should see:
```
patch_v4/
├── ui/
│   ├── app.py
│   ├── components/
│   ├── utils/
│   │   ├── api_client.py
│   │   └── config.py        ← NEW (the missing file)
│   └── views/               ← NEW (renamed from pages/)
├── app/
│   ├── api/v1/uploads.py
│   └── services/etl/tracker.py
└── README.md
```

### Step 2: Replace files in your project

Open PowerShell as your normal user:

```powershell
cd "D:\Downloads\Telecom Revenue Intelligence & Governance Platform\trig-platform\trig"

# Stop containers
docker compose down

# Remove the old broken ui folder entirely
Remove-Item -Recurse -Force "ui"

# Copy new ui folder (replace SOURCE_PATH with where you extracted this zip)
Copy-Item -Recurse "PATH_TO_EXTRACTED\patch_v4\ui" "ui"

# Copy backend updates
Copy-Item -Force "PATH_TO_EXTRACTED\patch_v4\app\services\etl\tracker.py" "app\services\etl\tracker.py"
Copy-Item -Force "PATH_TO_EXTRACTED\patch_v4\app\api\v1\uploads.py" "app\api\v1\uploads.py"
```

### Step 3: Verify

```powershell
# Should show: app.py, components/, utils/, views/
Get-ChildItem ui

# Should show: api_client.py, config.py, __init__.py
Get-ChildItem ui\utils

# Should show: 'client = APIClient()' at the bottom
Get-Content ui\utils\api_client.py | Select-String "^client = APIClient"
```

### Step 4: Rebuild and restart

```powershell
docker compose build --no-cache
docker compose up -d
```

Wait 30 seconds, then check logs:

```powershell
docker compose logs ui --tail=20
```

You should see NO errors. The UI should be running on port 8501.

### Step 5: Open and test

http://localhost:8501

Login: `admin` / `admin`

You should land on the **Upload & Data Entry** page (NOT Executive Dashboard).

---

## Test the Upload

### Revenue Tracker test
1. Click tab **📊 Revenue Tracker**
2. Branch: **Kenya Operations**
3. Customer: **Huawei** (or any)
4. Year: **2026**
5. Upload your `04-Kenya Revenue_Expenses Tracker (Kenya) 20260430.xlsx`
6. Expected: 🟢 **COMPLETED** or 🟡 **PARTIAL**

### Verify in PostgreSQL
```powershell
docker exec -it trig-postgres psql -U postgres -d trig_platform -c "SELECT invoice_number, total_amount FROM invoice WHERE invoice_number LIKE 'TRK-INV-%' ORDER BY created_at DESC LIMIT 12;"
```

You should see 12 rows (one per month).

---

## Architecture Summary

| Layer | Tech | Port | Container |
|-------|------|------|-----------|
| UI | Streamlit | 8501 | trig-ui |
| API | FastAPI | 8000 | trig-api |
| DB | PostgreSQL 15 | 5432 | trig-postgres |

**Data flow:**
```
Browser → Streamlit UI → FastAPI → SQLAlchemy → PostgreSQL
```

All uploaded data is stored in PostgreSQL tables:
- `purchase_order`
- `activity`
- `invoice`
- `collection`
- `project`
- `upload_batch` (audit log)

---

## Troubleshooting

### Still getting `ModuleNotFoundError`
The `ui/` folder wasn't replaced properly. Make sure:
1. The old `ui/` folder was deleted first
2. The new `ui/` folder has `utils/config.py` inside it

```powershell
Test-Path "ui\utils\config.py"   # Must return: True
```

### `client` import error
Check `ui/utils/api_client.py` ends with:
```python
client = APIClient()
```

```powershell
Get-Content "ui\utils\api_client.py" -Tail 3
```

### Upload still fails
Run:
```powershell
docker compose logs api --tail=30
```

Send me the output.
