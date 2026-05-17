# TRIG Platform — Telecom Revenue Intelligence & Governance

> Production-grade revenue lifecycle platform for telecom managed-services portfolios.
> **PO → Done Activity → Invoice → Cash Collection** — visualized, governed, AI-augmented.

---

## ⚡ Quick Start (Docker — recommended)

```bash
cd trig
cp .env.example .env                                            # adjust LLM_PROVIDER if desired
docker compose up -d
docker compose exec api python -m app.db.init_db                # creates admin user
docker compose exec api python -m scripts.seed_data             # optional sample data
# UI:   http://localhost:8501   (login admin / admin)
# Docs: http://localhost:8000/docs
```

## 🛠 Manual Setup

```bash
createdb trig_platform
psql trig_platform -f app/db/schema.sql
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                            # set DATABASE_URL
python -m app.db.init_db
python -m scripts.seed_data                                     # optional
uvicorn app.main:app --reload --port 8000                       # terminal 1
streamlit run ui/app.py                                         # terminal 2
```

---

## 🏗 Architecture

```
   Streamlit UI (8501) ──httpx──> FastAPI (8000) ──SQLAlchemy──> PostgreSQL 15
                                       │
                                       └──> LLM (OpenAI / Anthropic / Azure / Mock)
```

| Layer       | Technology                                    |
|-------------|-----------------------------------------------|
| Frontend    | Streamlit 1.41 + Plotly 5.24                 |
| API         | FastAPI 0.115 + Pydantic 2                   |
| DB          | PostgreSQL 15 + SQLAlchemy 2.0               |
| Analytics   | Pandas 2.2 + SQL views/materialized views    |
| AI          | Pluggable LLM (OpenAI / Anthropic / Azure)   |
| Auth        | JWT (HS256) + bcrypt + role-based access     |

---

## 📁 Folder Structure

```
trig/
├── app/
│   ├── main.py                  # FastAPI entry
│   ├── core/                    # config, logging, security
│   ├── db/
│   │   ├── schema.sql           # canonical PostgreSQL schema
│   │   ├── session.py
│   │   └── init_db.py           # schema + admin user bootstrap
│   ├── models/                  # 5 SQLAlchemy ORM files
│   ├── schemas/                 # Pydantic models
│   ├── api/v1/                  # FastAPI routers
│   └── services/
│       ├── auth/                # login + role guards
│       ├── analytics/           # Pandas analytics
│       ├── compliance/          # alert scanners
│       ├── etl/                 # upload + mapping + cleaning
│       └── ai/                  # LLM abstraction + insights
├── ui/
│   ├── app.py                   # Streamlit entry
│   ├── pages/                   # 8 dashboard pages
│   ├── components/              # charts, widgets
│   └── utils/                   # API client, theme, auth
├── scripts/seed_data.py
├── docker-compose.yml
├── Dockerfile.api / Dockerfile.ui
└── requirements.txt
```

---

## 🎯 Key Features

### Revenue Lifecycle
**PO → Activity → Invoice → Collection** with:
- Generated `amount_outstanding` on invoices
- Generated `activity_month_end` for Aging Type B
- Triggers auto-sync `invoice.amount_paid` from cleared collections

### Compliance Engine

**Event-driven (DB triggers):**
- `ACTIVITY_BEFORE_PO` — activity start precedes PO date
- `INVOICE_BEFORE_DELIVERY` — invoice issued before activity DONE
- `PO_BUDGET_EXCEEDED` — activities exceed PO total

**Time-based (Python scanners — run via `/compliance/scan`):**
- Invoice overdue 30 / 60 / 90 days
- PO expired with open activities
- Customer credit limit breached
- Activity DONE 7+ days with no invoice
- Blacklisted customer with active projects
- Billing delay > 60 days (Aging B)

### Analytics (7 SQL views + 1 materialized view)
- Aging Type A (collection delay) + Type B (billing delay)
- Revenue funnel with lifecycle leakage
- Customer payment behavior (weighted DSO, SLA adherence)
- Branch performance (weighted averages — never simple avg of %s)
- PM scoreboard
- Materialized executive KPIs

### Excel Upload Engine
- Built-in column mapping for English / Arabic / abbreviated variants
- Per-row cleaning: numeric (`(1,234)` → `-1234`), dates, enum coercion
- Validation with row-level errors stored in JSONB
- FK resolution (customer code → UUID, PO number → activity)
- Full audit trail in `upload_batch`

### AI Insights — Pluggable
| Provider     | Env vars required                                          |
|--------------|------------------------------------------------------------|
| `openai`     | `OPENAI_API_KEY`, `OPENAI_MODEL`                           |
| `anthropic`  | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`                     |
| `azure`      | `AZURE_OPENAI_API_KEY`, `_ENDPOINT`, `_DEPLOYMENT`         |
| `mock`       | None — deterministic placeholder (works with no API key)   |

Capabilities: branch insights, customer churn/payment insights, alert explanations.
All persisted with `confidence_score`, `estimated_impact`, `recommended_action`.

### Dashboards
1. **Executive** — KPIs, funnel, branch comparison, top insights
2. **Branch** — P&L, lifecycle leakage, branch alerts, on-demand AI
3. **Customer** — Risk-vs-exposure bubble, top-risk, drill-down
4. **PM** — On-time delivery scoreboard, collection efficiency
5. **Aging** — Type A + Type B with worst-offender tables
6. **Compliance** — Alerts, scan trigger, lifecycle actions, AI explain
7. **AI Insights** — Browse and generate
8. **Upload Data** — Excel ingestion UI

---

## 🔐 Roles

| Role   | Capabilities                                                  |
|--------|---------------------------------------------------------------|
| ADMIN  | Everything: user mgmt, scans, uploads, MV refresh             |
| PM     | Uploads, scans, AI insights, alert lifecycle actions          |
| VIEWER | Read-only across all dashboards                               |

Default seeded user: **admin / admin** — change immediately in production.

---

## 🧪 Key API Endpoints

OpenAPI auto-docs at `http://localhost:8000/docs`

| Method | Path                                       | Notes                       |
|--------|--------------------------------------------|-----------------------------|
| POST   | `/api/v1/auth/login`                       | Get JWT                     |
| GET    | `/api/v1/analytics/executive/kpis`         | Headline KPIs               |
| GET    | `/api/v1/analytics/aging`                  | Aging Type A                |
| GET    | `/api/v1/analytics/aging/type-b`           | Aging Type B (billing)      |
| GET    | `/api/v1/analytics/funnel`                 | Lifecycle funnel            |
| POST   | `/api/v1/compliance/scan`                  | Run time-based scanners     |
| POST   | `/api/v1/uploads/`                         | Upload Excel/CSV            |
| POST   | `/api/v1/ai/insights/branch/{id}`          | Generate branch insight     |
| POST   | `/api/v1/ai/insights/customer/{id}`        | Generate customer insight   |
| GET    | `/api/v1/ai/explain/alert/{id}`            | Plain-language explanation  |

---

## 📜 License

Proprietary — Afrotel Group internal use.

**بدماغه مش بدراعه** — work with your mind, not just your hands.
