# Architecture

## Layered Design

```
┌──────────────────────────────────────────────────────────────┐
│                      Streamlit UI                             │
│  (Login → Sidebar Nav → 8 Pages → API Client)                │
└──────────────────────────────────────────────────────────────┘
                            │  HTTPS + JWT
┌──────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                          │
│  /auth  /reference  /analytics  /compliance  /uploads  /ai   │
└──────────────────────────────────────────────────────────────┘
                            │
┌──────────────────────────────────────────────────────────────┐
│                     Service Layer                             │
│  auth   analytics   compliance   etl   ai (pluggable)        │
└──────────────────────────────────────────────────────────────┘
                            │
┌──────────────────────────────────────────────────────────────┐
│              SQLAlchemy 2.0 ORM + Pandas                     │
└──────────────────────────────────────────────────────────────┘
                            │
┌──────────────────────────────────────────────────────────────┐
│  PostgreSQL 15                                               │
│  • 15 tables, 14 ENUMs                                       │
│  • 7 views (live) + 1 materialized view (executive KPIs)     │
│  • 16 triggers (updated_at + business rules)                 │
│  • 52 indexes (incl. partial, GIN trigram, JSONB GIN)        │
└──────────────────────────────────────────────────────────────┘
```

## Data Lifecycle

```
PROJECT
  └─ PURCHASE_ORDER       (po_date)
       └─ ACTIVITY        (actual_start, actual_end → month_end GENERATED)
            └─ INVOICE    (invoice_date, due_date, amount_outstanding GENERATED)
                 └─ COLLECTION  (days_to_pay set by trigger)
```

**Guarantees enforced in DB:**
- Activity start ≥ PO date  → if violated, CRITICAL alert
- Invoice date ≥ activity DONE/acceptance  → if violated, HIGH alert
- Sum of activity values ≤ PO total  → if violated, CRITICAL alert
- Invoice amount_paid is auto-synced from CLEARED collections
- Invoice amount_outstanding is GENERATED (never out of sync)

## Compliance Engine — Two Tiers

| Tier | Where | When |
|---|---|---|
| **Event-driven** | DB triggers | On INSERT/UPDATE — instant |
| **Time-based** | Python scanners | On `/compliance/scan` — periodic |

Event-driven catches: bad data on entry.
Time-based catches: things that age into a problem (overdue invoices, expired POs, blacklisted customer activity).

## Why Materialized View for Executive KPIs

The executive dashboard hits 7 tables with multiple LEFT JOINs. A live query runs in ~150-300ms on a populated DB; the MV reduces this to <20ms. Refresh nightly or after major ingestion (`POST /analytics/executive/refresh`).

## AI Provider Abstraction

Single `LLMProvider` interface with 4 implementations. Selected at startup from `LLM_PROVIDER` env. All providers expose `complete()` (text) and `complete_json()` (structured). `MockProvider` is the default — deterministic, no API key required, perfect for demos.

## Scaling Considerations

- **Connection pool**: pool_size=10, max_overflow=20 (set in config)
- **Async**: API endpoints are sync def + thread pool — fine up to ~1000 RPS. For higher, swap to AsyncSession.
- **MV refresh**: schedule via cron or pg_cron extension
- **Upload**: streamed to disk + processed in-process. For multi-MB files >50MB, move to background worker (Celery / RQ)
- **AI**: built-in `tenacity` retry handles transient API failures
- **Auth**: stateless JWT — horizontally scalable. For revocation, add a token blacklist (Redis).

## Security Posture

- Passwords: bcrypt (passlib)
- Tokens: HS256 JWT, 8-hour default expiry
- RBAC: 3 roles enforced at route level via FastAPI dependencies
- SQL: parameterized everywhere via SQLAlchemy text() bound params
- CORS: open in dev, locked to localhost:8501 in production
- Secrets: `.env` (gitignored) + `APP_SECRET_KEY` for JWT signing

## Trade-offs Made

| Decision | Why |
|---|---|
| Kept `invoice.customer_id` (denormalized) | Legally the invoice IS to the customer; saves 4 joins on aging |
| Used GENERATED STORED columns | DB enforces integrity better than app code |
| Mock LLM as default | Platform is demo-runnable without API keys |
| Pluggable LLM (not OpenAI-only) | Per Anthropic Privacy / data residency requirements at some BUs |
| Sync FastAPI handlers | Simpler ORM usage; works fine at expected load |
