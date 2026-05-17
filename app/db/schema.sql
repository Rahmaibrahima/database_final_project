-- ================================================================
-- TELECOM REVENUE INTELLIGENCE & GOVERNANCE PLATFORM
-- PostgreSQL 15+ Schema (production-grade)
-- ================================================================
-- Target Stack: PostgreSQL + SQLAlchemy + FastAPI + Streamlit
-- Conventions:
--   * snake_case everywhere
--   * UUID primary keys (gen_random_uuid)
--   * TIMESTAMPTZ for all audit timestamps
--   * ENUMs for controlled vocabularies
--   * Generated columns for derived values
--   * Triggers for updated_at + business rules
--   * Indexes on every FK + every common filter column
-- ================================================================

-- ┌─────────────────────────────────────────────────────────────┐
-- │ 0. EXTENSIONS                                                │
-- └─────────────────────────────────────────────────────────────┘
CREATE EXTENSION IF NOT EXISTS pgcrypto;       -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS pg_trgm;        -- fuzzy text search (customer/PO lookup)
CREATE EXTENSION IF NOT EXISTS btree_gin;      -- composite GIN indexes


-- ┌─────────────────────────────────────────────────────────────┐
-- │ 1. ENUM TYPES (controlled vocabularies)                      │
-- └─────────────────────────────────────────────────────────────┘
CREATE TYPE project_status_enum   AS ENUM ('DRAFT','ACTIVE','ON_HOLD','COMPLETED','CANCELLED');
CREATE TYPE po_status_enum        AS ENUM ('PENDING','APPROVED','ACTIVE','CLOSED','CANCELLED');
CREATE TYPE activity_status_enum  AS ENUM ('PLANNED','IN_PROGRESS','DONE','CANCELLED');
CREATE TYPE invoice_status_enum   AS ENUM ('DRAFT','ISSUED','PARTIALLY_PAID','PAID','OVERDUE','DISPUTED','WRITTEN_OFF');
CREATE TYPE collection_status_enum AS ENUM ('PENDING','CLEARED','BOUNCED','REVERSED');
CREATE TYPE payment_method_enum   AS ENUM ('BANK_TRANSFER','CHEQUE','CASH','CREDIT_CARD','ONLINE');
CREATE TYPE alert_severity_enum   AS ENUM ('INFO','WARNING','HIGH','CRITICAL');
CREATE TYPE alert_status_enum     AS ENUM ('OPEN','ACKNOWLEDGED','RESOLVED','SUPPRESSED');
CREATE TYPE entity_type_enum      AS ENUM ('PROJECT','PURCHASE_ORDER','INVOICE','COLLECTION','CUSTOMER','ACTIVITY');
CREATE TYPE insight_type_enum     AS ENUM ('REVENUE_RISK','CHURN_RISK','PAYMENT_PATTERN','ANOMALY','FORECAST','RECOMMENDATION');
CREATE TYPE insight_status_enum   AS ENUM ('NEW','REVIEWED','ACTIONED','DISMISSED');
CREATE TYPE priority_enum         AS ENUM ('LOW','MEDIUM','HIGH','CRITICAL');
CREATE TYPE product_type_enum     AS ENUM ('PRODUCT','SERVICE','SUBSCRIPTION','MAINTENANCE');
CREATE TYPE upload_status_enum    AS ENUM ('PENDING','PROCESSING','COMPLETED','FAILED','PARTIAL');


-- ┌─────────────────────────────────────────────────────────────┐
-- │ 2. SHARED FUNCTION — updated_at maintenance                  │
-- └─────────────────────────────────────────────────────────────┘
CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- ════════════════════════════════════════════════════════════════
-- 3. CORE REFERENCE TABLES
-- ════════════════════════════════════════════════════════════════

-- ─── 3.1 COUNTRY ──────────────────────────────────────────────
CREATE TABLE country (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(100)    NOT NULL UNIQUE,
    iso_code            CHAR(2)         NOT NULL UNIQUE,
    iso_code_3          CHAR(3)         UNIQUE,
    currency_code       CHAR(3)         NOT NULL,
    currency_symbol     VARCHAR(5),
    timezone            VARCHAR(60)     NOT NULL,
    region              VARCHAR(60),
    phone_prefix        VARCHAR(10),
    vat_rate            NUMERIC(5,2)    NOT NULL DEFAULT 0.00 CHECK (vat_rate >= 0),
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_country_updated BEFORE UPDATE ON country
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 3.2 BRANCH ───────────────────────────────────────────────
CREATE TABLE branch (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    country_id          UUID            NOT NULL REFERENCES country(id) ON DELETE RESTRICT,
    name                VARCHAR(150)    NOT NULL,
    code                VARCHAR(20)     NOT NULL UNIQUE,
    address             TEXT,
    city                VARCHAR(80),
    manager_name        VARCHAR(120),
    manager_email       VARCHAR(180),
    phone               VARCHAR(30),
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_branch_country ON branch(country_id);
CREATE INDEX idx_branch_active  ON branch(is_active) WHERE is_active = TRUE;

CREATE TRIGGER trg_branch_updated BEFORE UPDATE ON branch
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 3.3 PROJECT MANAGER ──────────────────────────────────────
CREATE TABLE project_manager (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    branch_id               UUID            NOT NULL REFERENCES branch(id) ON DELETE RESTRICT,
    employee_id             VARCHAR(40)     NOT NULL UNIQUE,
    full_name               VARCHAR(120)    NOT NULL,
    email                   VARCHAR(180)    NOT NULL UNIQUE,
    phone                   VARCHAR(30),
    department              VARCHAR(80),
    hire_date               DATE,
    performance_score       NUMERIC(4,2)    CHECK (performance_score IS NULL OR performance_score BETWEEN 0 AND 100),
    total_revenue_managed   NUMERIC(18,2)   NOT NULL DEFAULT 0,
    active_projects_count   INT             NOT NULL DEFAULT 0,
    on_time_delivery_rate   NUMERIC(5,2)    CHECK (on_time_delivery_rate IS NULL OR on_time_delivery_rate BETWEEN 0 AND 100),
    collection_efficiency   NUMERIC(5,2)    CHECK (collection_efficiency IS NULL OR collection_efficiency BETWEEN 0 AND 100),
    is_active               BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_pm_branch ON project_manager(branch_id);
CREATE INDEX idx_pm_active ON project_manager(is_active) WHERE is_active = TRUE;

CREATE TRIGGER trg_pm_updated BEFORE UPDATE ON project_manager
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 3.4 CUSTOMER ─────────────────────────────────────────────
CREATE TABLE customer (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    branch_id           UUID            NOT NULL REFERENCES branch(id) ON DELETE RESTRICT,
    name                VARCHAR(200)    NOT NULL,
    code                VARCHAR(40)     NOT NULL UNIQUE,
    industry            VARCHAR(80),
    segment             VARCHAR(60),                                                  -- Enterprise / SME / Government
    primary_contact     VARCHAR(120),
    contact_email       VARCHAR(180),
    contact_phone       VARCHAR(30),
    billing_address     TEXT,
    credit_limit        NUMERIC(18,2)   NOT NULL DEFAULT 0,
    payment_terms_days  INT             NOT NULL DEFAULT 30 CHECK (payment_terms_days >= 0),
    risk_score          NUMERIC(4,2)    CHECK (risk_score IS NULL OR risk_score BETWEEN 0 AND 100),
    churn_probability   NUMERIC(5,4)    CHECK (churn_probability IS NULL OR churn_probability BETWEEN 0 AND 1),
    lifetime_value      NUMERIC(18,2)   NOT NULL DEFAULT 0,
    outstanding_balance NUMERIC(18,2)   NOT NULL DEFAULT 0,
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    kyc_verified        BOOLEAN         NOT NULL DEFAULT FALSE,
    blacklisted         BOOLEAN         NOT NULL DEFAULT FALSE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_customer_branch       ON customer(branch_id);
CREATE INDEX idx_customer_risk         ON customer(risk_score);
CREATE INDEX idx_customer_segment      ON customer(segment);
CREATE INDEX idx_customer_blacklisted  ON customer(blacklisted) WHERE blacklisted = TRUE;
CREATE INDEX idx_customer_name_trgm    ON customer USING gin (name gin_trgm_ops);     -- fuzzy search

CREATE TRIGGER trg_customer_updated BEFORE UPDATE ON customer
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 3.5 PRODUCT / SERVICE CATALOG ────────────────────────────
CREATE TABLE product_service (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(200)    NOT NULL,
    code                VARCHAR(40)     NOT NULL UNIQUE,
    category            VARCHAR(80),
    product_type        product_type_enum NOT NULL DEFAULT 'SERVICE',
    unit_price          NUMERIC(14,4)   NOT NULL DEFAULT 0,
    currency_code       CHAR(3)         NOT NULL DEFAULT 'USD',
    unit_of_measure     VARCHAR(30),
    description         TEXT,
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_product_category ON product_service(category);
CREATE INDEX idx_product_type     ON product_service(product_type);

CREATE TRIGGER trg_product_updated BEFORE UPDATE ON product_service
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ════════════════════════════════════════════════════════════════
-- 4. REVENUE LIFECYCLE TABLES
--    PO → Activity → Invoice → Collection
-- ════════════════════════════════════════════════════════════════

-- ─── 4.1 PROJECT ──────────────────────────────────────────────
CREATE TABLE project (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    branch_id               UUID            NOT NULL REFERENCES branch(id)   ON DELETE RESTRICT,
    customer_id             UUID            NOT NULL REFERENCES customer(id) ON DELETE RESTRICT,
    pm_id                   UUID            REFERENCES project_manager(id)   ON DELETE SET NULL,
    name                    VARCHAR(250)    NOT NULL,
    code                    VARCHAR(50)     NOT NULL UNIQUE,
    description             TEXT,
    project_type            VARCHAR(80),
    status                  project_status_enum NOT NULL DEFAULT 'DRAFT',
    start_date              DATE,
    end_date                DATE,
    total_contracted_value  NUMERIC(18,2)   NOT NULL DEFAULT 0,
    currency_code           CHAR(3)         NOT NULL DEFAULT 'USD',
    total_invoiced          NUMERIC(18,2)   NOT NULL DEFAULT 0,
    total_collected         NUMERIC(18,2)   NOT NULL DEFAULT 0,
    approved_by             VARCHAR(120),
    approval_date           DATE,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_project_dates CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);

CREATE INDEX idx_project_branch   ON project(branch_id);
CREATE INDEX idx_project_customer ON project(customer_id);
CREATE INDEX idx_project_pm       ON project(pm_id);
CREATE INDEX idx_project_status   ON project(status);
CREATE INDEX idx_project_dates    ON project(start_date, end_date);

CREATE TRIGGER trg_project_updated BEFORE UPDATE ON project
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 4.2 PURCHASE ORDER ───────────────────────────────────────
CREATE TABLE purchase_order (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID            NOT NULL REFERENCES project(id) ON DELETE RESTRICT,
    po_number           VARCHAR(60)     NOT NULL UNIQUE,
    po_date             DATE            NOT NULL,
    validity_date       DATE,
    total_amount        NUMERIC(18,2)   NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    currency_code       CHAR(3)         NOT NULL DEFAULT 'USD',
    status              po_status_enum  NOT NULL DEFAULT 'PENDING',
    issued_by           VARCHAR(120),
    approved_by         VARCHAR(120),
    approval_date       DATE,
    amount_consumed     NUMERIC(18,2)   NOT NULL DEFAULT 0,
    amount_invoiced     NUMERIC(18,2)   NOT NULL DEFAULT 0,
    amount_collected    NUMERIC(18,2)   NOT NULL DEFAULT 0,
    notes               TEXT,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_po_dates CHECK (validity_date IS NULL OR validity_date >= po_date)
);

CREATE INDEX idx_po_project  ON purchase_order(project_id);
CREATE INDEX idx_po_status   ON purchase_order(status);
CREATE INDEX idx_po_date     ON purchase_order(po_date);
CREATE INDEX idx_po_validity ON purchase_order(validity_date);

CREATE TRIGGER trg_po_updated BEFORE UPDATE ON purchase_order
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 4.3 ACTIVITY (Done Activity) ─────────────────────────────
CREATE TABLE activity (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    po_id               UUID            NOT NULL REFERENCES purchase_order(id) ON DELETE RESTRICT,
    product_service_id  UUID            REFERENCES product_service(id) ON DELETE SET NULL,
    name                VARCHAR(250)    NOT NULL,
    description         TEXT,
    planned_start       DATE,
    planned_end         DATE,
    actual_start        DATE,
    actual_end          DATE,
    status              activity_status_enum NOT NULL DEFAULT 'PLANNED',
    completion_pct      NUMERIC(5,2)    NOT NULL DEFAULT 0 CHECK (completion_pct BETWEEN 0 AND 100),
    planned_value       NUMERIC(18,2)   NOT NULL DEFAULT 0,
    actual_value        NUMERIC(18,2)   NOT NULL DEFAULT 0,
    currency_code       CHAR(3)         NOT NULL DEFAULT 'USD',
    delivery_doc_ref    VARCHAR(200),
    accepted_by         VARCHAR(120),
    acceptance_date     DATE,
    -- Activity month-end (for Aging Type B billing-delay calculations)
    -- Maintained by trigger fn_set_activity_month_end (defined later) since
    -- date_trunc isn't immutable enough for a GENERATED column.
    activity_month_end  DATE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_activity_po       ON activity(po_id);
CREATE INDEX idx_activity_product  ON activity(product_service_id);
CREATE INDEX idx_activity_status   ON activity(status);
CREATE INDEX idx_activity_actual_end ON activity(actual_end);

CREATE TRIGGER trg_activity_updated BEFORE UPDATE ON activity
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 4.4 INVOICE ──────────────────────────────────────────────
CREATE TABLE invoice (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    activity_id         UUID            NOT NULL REFERENCES activity(id) ON DELETE RESTRICT,
    customer_id         UUID            NOT NULL REFERENCES customer(id) ON DELETE RESTRICT,  -- denormalized for billing clarity
    invoice_number      VARCHAR(60)     NOT NULL UNIQUE,
    invoice_date        DATE            NOT NULL,
    due_date            DATE            NOT NULL,
    subtotal_amount     NUMERIC(18,2)   NOT NULL DEFAULT 0 CHECK (subtotal_amount >= 0),
    tax_rate            NUMERIC(5,2)    NOT NULL DEFAULT 0,
    tax_amount          NUMERIC(18,2)   NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    discount_amount     NUMERIC(18,2)   NOT NULL DEFAULT 0,
    total_amount        NUMERIC(18,2)   NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    amount_paid         NUMERIC(18,2)   NOT NULL DEFAULT 0 CHECK (amount_paid >= 0),
    -- Deterministic generated columns (computed on read by Postgres for STORED)
    amount_outstanding  NUMERIC(18,2)   GENERATED ALWAYS AS (total_amount - amount_paid) STORED,
    currency_code       CHAR(3)         NOT NULL DEFAULT 'USD',
    status              invoice_status_enum NOT NULL DEFAULT 'DRAFT',
    payment_terms_days  INT             NOT NULL DEFAULT 30,
    po_reference        VARCHAR(60),
    notes               TEXT,
    issued_by           VARCHAR(120),
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_invoice_dates CHECK (due_date >= invoice_date)
);

CREATE INDEX idx_invoice_activity ON invoice(activity_id);
CREATE INDEX idx_invoice_customer ON invoice(customer_id);
CREATE INDEX idx_invoice_status   ON invoice(status);
CREATE INDEX idx_invoice_due_date ON invoice(due_date);
CREATE INDEX idx_invoice_date     ON invoice(invoice_date);
-- Partial index for the hot "open" set (status NOT IN paid/written_off)
CREATE INDEX idx_invoice_open ON invoice(due_date) WHERE status NOT IN ('PAID','WRITTEN_OFF');

CREATE TRIGGER trg_invoice_updated BEFORE UPDATE ON invoice
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ─── 4.5 COLLECTION (Cash Collection) ─────────────────────────
CREATE TABLE collection (
    id                  UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id          UUID                    NOT NULL REFERENCES invoice(id) ON DELETE RESTRICT,
    collection_date     DATE                    NOT NULL,
    amount_collected    NUMERIC(18,2)           NOT NULL CHECK (amount_collected > 0),
    currency_code       CHAR(3)                 NOT NULL DEFAULT 'USD',
    payment_method      payment_method_enum     NOT NULL,
    reference_number    VARCHAR(100),
    bank_account        VARCHAR(80),
    days_to_pay         INT,                    -- populated by trigger
    status              collection_status_enum  NOT NULL DEFAULT 'PENDING',
    notes               TEXT,
    recorded_by         VARCHAR(120),
    created_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_collection_invoice ON collection(invoice_id);
CREATE INDEX idx_collection_date    ON collection(collection_date);
CREATE INDEX idx_collection_status  ON collection(status);

CREATE TRIGGER trg_collection_updated BEFORE UPDATE ON collection
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ════════════════════════════════════════════════════════════════
-- 5. GOVERNANCE LAYER
-- ════════════════════════════════════════════════════════════════

-- ─── 5.1 ALERT DEFINITION (rule catalog) ──────────────────────
CREATE TABLE alert_definition (
    code            VARCHAR(40)         PRIMARY KEY,
    alert_type      VARCHAR(80)         NOT NULL,
    severity        alert_severity_enum NOT NULL,
    title_template  VARCHAR(200)        NOT NULL,
    description     TEXT,
    is_active       BOOLEAN             NOT NULL DEFAULT TRUE
);

INSERT INTO alert_definition VALUES
('INVOICE_OVERDUE_30',     'Revenue Risk',        'WARNING',  'Invoice overdue 30+ days',              'Invoice has passed due date by 30+ days.',                       TRUE),
('INVOICE_OVERDUE_60',     'Revenue Risk',        'HIGH',     'Invoice overdue 60+ days',              'Invoice has passed due date by 60+ days.',                       TRUE),
('INVOICE_OVERDUE_90',     'Revenue Risk',        'CRITICAL', 'Invoice overdue 90+ days',              'Invoice overdue 90+ days. Escalation required.',                 TRUE),
('PO_EXPIRED',             'Compliance',          'HIGH',     'Purchase Order has expired',            'PO validity date has passed with open activities.',              TRUE),
('PO_BUDGET_EXCEEDED',     'Compliance',          'CRITICAL', 'PO budget exceeded',                    'Total activity value exceeds PO amount.',                        TRUE),
('CUSTOMER_CREDIT_LIMIT',  'Credit Control',      'HIGH',     'Customer credit limit breached',        'Customer outstanding balance exceeds approved credit limit.',    TRUE),
('NO_INVOICE_POST_DONE',   'Revenue Risk',        'WARNING',  'Activity done but no invoice raised',   'Activity DONE for 7+ days with no linked invoice.',              TRUE),
('BLACKLISTED_CUSTOMER',   'Compliance',          'CRITICAL', 'Transaction with blacklisted customer', 'Project or invoice linked to a blacklisted customer.',           TRUE),
('ACTIVITY_BEFORE_PO',     'Compliance',          'CRITICAL', 'Activity started before PO issued',     'Activity actual_start precedes PO date — procurement breach.',   TRUE),
('INVOICE_BEFORE_DELIVERY','Revenue Recognition', 'HIGH',     'Invoice issued before activity DONE',   'Invoice date precedes activity DONE/acceptance date.',           TRUE),
('BILLING_DELAY_60',       'Working Capital',     'HIGH',     'Billing delay exceeds 60 days',         'Activity month-end to invoice date exceeds 60 days.',            TRUE);


-- ─── 5.2 COMPLIANCE ALERT (instances) ─────────────────────────
CREATE TABLE compliance_alert (
    id                  UUID                    PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type         entity_type_enum        NOT NULL,
    entity_id           UUID                    NOT NULL,
    alert_code          VARCHAR(40)             NOT NULL REFERENCES alert_definition(code),
    alert_type          VARCHAR(80)             NOT NULL,
    severity            alert_severity_enum     NOT NULL DEFAULT 'WARNING',
    title               VARCHAR(200)            NOT NULL,
    message             TEXT                    NOT NULL,
    threshold_value     NUMERIC(18,2),
    actual_value        NUMERIC(18,2),
    status              alert_status_enum       NOT NULL DEFAULT 'OPEN',
    triggered_at        TIMESTAMPTZ             NOT NULL DEFAULT NOW(),
    acknowledged_at     TIMESTAMPTZ,
    acknowledged_by     VARCHAR(120),
    resolved_at         TIMESTAMPTZ,
    resolved_by         VARCHAR(120),
    resolution_notes    TEXT,
    assigned_to         VARCHAR(120),
    branch_id           UUID                    REFERENCES branch(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ             NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_alert_entity   ON compliance_alert(entity_type, entity_id);
CREATE INDEX idx_alert_status   ON compliance_alert(status);
CREATE INDEX idx_alert_severity ON compliance_alert(severity);
CREATE INDEX idx_alert_branch   ON compliance_alert(branch_id);
CREATE INDEX idx_alert_code     ON compliance_alert(alert_code);
CREATE INDEX idx_alert_open     ON compliance_alert(triggered_at DESC) WHERE status = 'OPEN';


-- ─── 5.3 AI INSIGHT ───────────────────────────────────────────
CREATE TABLE ai_insight (
    id                  UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type         entity_type_enum    NOT NULL,
    entity_id           UUID                NOT NULL,
    insight_type        insight_type_enum   NOT NULL,
    title               VARCHAR(250)        NOT NULL,
    description         TEXT                NOT NULL,
    confidence_score    NUMERIC(5,4)        NOT NULL CHECK (confidence_score BETWEEN 0 AND 1),
    impact_score        NUMERIC(5,4)        CHECK (impact_score IS NULL OR impact_score BETWEEN 0 AND 1),
    estimated_impact    NUMERIC(18,2),
    recommended_action  TEXT,
    priority            priority_enum       NOT NULL DEFAULT 'MEDIUM',
    status              insight_status_enum NOT NULL DEFAULT 'NEW',
    reviewed_by         VARCHAR(120),
    reviewed_at         TIMESTAMPTZ,
    action_taken        TEXT,
    model_version       VARCHAR(40),
    feature_set         JSONB,
    expires_at          TIMESTAMPTZ,
    related_alert_id    UUID                REFERENCES compliance_alert(id) ON DELETE SET NULL,
    branch_id           UUID                REFERENCES branch(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ         NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ         NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_insight_entity   ON ai_insight(entity_type, entity_id);
CREATE INDEX idx_insight_type     ON ai_insight(insight_type);
CREATE INDEX idx_insight_status   ON ai_insight(status);
CREATE INDEX idx_insight_branch   ON ai_insight(branch_id);
CREATE INDEX idx_insight_priority ON ai_insight(priority);
CREATE INDEX idx_insight_feature_gin ON ai_insight USING gin (feature_set);          -- JSONB queries

CREATE TRIGGER trg_insight_updated BEFORE UPDATE ON ai_insight
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();


-- ════════════════════════════════════════════════════════════════
-- 6. ETL AUDIT LAYER (Excel ingestion)
-- ════════════════════════════════════════════════════════════════

-- ─── 6.1 UPLOAD BATCH ─────────────────────────────────────────
CREATE TABLE upload_batch (
    id                  UUID                PRIMARY KEY DEFAULT gen_random_uuid(),
    file_name           VARCHAR(255)        NOT NULL,
    file_size_bytes     BIGINT,
    file_hash           VARCHAR(64),                                            -- SHA-256 for dedup
    source_system       VARCHAR(60),                                            -- 'Kenya_Excel', 'Tanzania_SAP'
    target_table        VARCHAR(60),                                            -- which lifecycle table this feeds
    branch_id           UUID                REFERENCES branch(id) ON DELETE SET NULL,
    uploaded_by         VARCHAR(120)        NOT NULL,
    uploaded_at         TIMESTAMPTZ         NOT NULL DEFAULT NOW(),
    total_rows          INT                 NOT NULL DEFAULT 0,
    valid_rows          INT                 NOT NULL DEFAULT 0,
    invalid_rows        INT                 NOT NULL DEFAULT 0,
    skipped_rows        INT                 NOT NULL DEFAULT 0,
    status              upload_status_enum  NOT NULL DEFAULT 'PENDING',
    error_log           JSONB,                                                  -- structured row-level errors
    processed_at        TIMESTAMPTZ,
    processing_duration_ms INT
);

CREATE INDEX idx_upload_status ON upload_batch(status);
CREATE INDEX idx_upload_branch ON upload_batch(branch_id);
CREATE INDEX idx_upload_date   ON upload_batch(uploaded_at DESC);
CREATE INDEX idx_upload_hash   ON upload_batch(file_hash);


-- ─── 6.2 COLUMN MAPPING ───────────────────────────────────────
CREATE TABLE column_mapping (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    source_system       VARCHAR(60)     NOT NULL,
    target_table        VARCHAR(60)     NOT NULL,
    source_column       VARCHAR(120)    NOT NULL,                               -- "Invoice No." / "رقم الفاتورة"
    target_column       VARCHAR(60)     NOT NULL,                               -- "invoice_number"
    data_type           VARCHAR(40)     NOT NULL,                               -- 'NUMERIC(18,2)', 'DATE'
    is_required         BOOLEAN         NOT NULL DEFAULT FALSE,
    default_value       VARCHAR(200),
    transformation      TEXT,                                                   -- SQL expr or python lambda hint
    validation_regex    VARCHAR(500),
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_column_mapping UNIQUE (source_system, target_table, source_column)
);

CREATE INDEX idx_mapping_system ON column_mapping(source_system, target_table);


-- ════════════════════════════════════════════════════════════════
-- 7. BUSINESS-RULE TRIGGERS
-- ════════════════════════════════════════════════════════════════

-- ─── 7.0 Maintain activity.activity_month_end ─────────────────
-- Postgres rejects date_trunc/interval inside GENERATED STORED (non-immutable),
-- so we maintain it via trigger. Fires on INSERT/UPDATE of actual_end.
CREATE OR REPLACE FUNCTION fn_set_activity_month_end()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.actual_end IS NULL THEN
        NEW.activity_month_end := NULL;
    ELSE
        NEW.activity_month_end := (date_trunc('month', NEW.actual_end::timestamp)
                                   + interval '1 month - 1 day')::date;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_activity_month_end
    BEFORE INSERT OR UPDATE OF actual_end ON activity
    FOR EACH ROW EXECUTE FUNCTION fn_set_activity_month_end();


-- ─── 7.1 Populate days_to_pay on collection insert ────────────
CREATE OR REPLACE FUNCTION fn_set_days_to_pay()
RETURNS TRIGGER AS $$
DECLARE
    v_invoice_date DATE;
BEGIN
    SELECT invoice_date INTO v_invoice_date FROM invoice WHERE id = NEW.invoice_id;
    IF v_invoice_date IS NOT NULL THEN
        NEW.days_to_pay := (NEW.collection_date - v_invoice_date);
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_collection_days_to_pay
    BEFORE INSERT OR UPDATE OF collection_date, invoice_id ON collection
    FOR EACH ROW EXECUTE FUNCTION fn_set_days_to_pay();


-- ─── 7.2 Sync invoice.amount_paid after collection change ─────
CREATE OR REPLACE FUNCTION fn_sync_invoice_paid()
RETURNS TRIGGER AS $$
DECLARE
    v_invoice_id UUID;
BEGIN
    v_invoice_id := COALESCE(NEW.invoice_id, OLD.invoice_id);

    UPDATE invoice
    SET amount_paid = COALESCE((
        SELECT SUM(amount_collected)
        FROM   collection
        WHERE  invoice_id = v_invoice_id
          AND  status     = 'CLEARED'
    ), 0)
    WHERE id = v_invoice_id;

    -- Auto-promote status
    UPDATE invoice
    SET status = CASE
        WHEN amount_outstanding <= 0 THEN 'PAID'::invoice_status_enum
        WHEN amount_paid > 0         THEN 'PARTIALLY_PAID'::invoice_status_enum
        ELSE status
    END
    WHERE id = v_invoice_id;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_sync_invoice_paid
    AFTER INSERT OR UPDATE OR DELETE ON collection
    FOR EACH ROW EXECUTE FUNCTION fn_sync_invoice_paid();


-- ─── 7.3 Compliance: Activity before PO date ──────────────────
CREATE OR REPLACE FUNCTION fn_check_activity_before_po()
RETURNS TRIGGER AS $$
DECLARE
    v_po_date    DATE;
    v_po_number  VARCHAR(60);
    v_branch_id  UUID;
BEGIN
    IF NEW.actual_start IS NULL THEN
        RETURN NEW;
    END IF;

    SELECT po.po_date, po.po_number, p.branch_id
    INTO   v_po_date, v_po_number, v_branch_id
    FROM   purchase_order po
    JOIN   project p ON p.id = po.project_id
    WHERE  po.id = NEW.po_id;

    IF NEW.actual_start < v_po_date THEN
        INSERT INTO compliance_alert (
            entity_type, entity_id, alert_code, alert_type, severity,
            title, message, threshold_value, actual_value, status, branch_id
        )
        SELECT
            'ACTIVITY', NEW.id, 'ACTIVITY_BEFORE_PO', 'Compliance', 'CRITICAL',
            'Activity start date precedes PO date',
            format('Activity "%s" has actual_start (%s) BEFORE PO date (%s). PO: %s. Procurement compliance breach.',
                   NEW.name, NEW.actual_start, v_po_date, v_po_number),
            0,
            (NEW.actual_start - v_po_date),
            'OPEN',
            v_branch_id
        WHERE NOT EXISTS (
            SELECT 1 FROM compliance_alert
            WHERE entity_type = 'ACTIVITY'
              AND entity_id   = NEW.id
              AND alert_code  = 'ACTIVITY_BEFORE_PO'
              AND status IN ('OPEN','ACKNOWLEDGED')
        );
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_activity_po_compliance
    AFTER INSERT OR UPDATE OF actual_start, po_id ON activity
    FOR EACH ROW EXECUTE FUNCTION fn_check_activity_before_po();


-- ─── 7.4 Compliance: Invoice before activity DONE ─────────────
CREATE OR REPLACE FUNCTION fn_check_invoice_before_delivery()
RETURNS TRIGGER AS $$
DECLARE
    v_activity_status  activity_status_enum;
    v_acceptance_date  DATE;
    v_branch_id        UUID;
BEGIN
    IF NEW.status = 'DRAFT' OR NEW.status = 'WRITTEN_OFF' THEN
        RETURN NEW;
    END IF;

    SELECT a.status, a.acceptance_date, p.branch_id
    INTO   v_activity_status, v_acceptance_date, v_branch_id
    FROM   activity a
    JOIN   purchase_order po ON po.id = a.po_id
    JOIN   project p         ON p.id  = po.project_id
    WHERE  a.id = NEW.activity_id;

    IF v_activity_status <> 'DONE'
       OR (v_acceptance_date IS NOT NULL AND NEW.invoice_date < v_acceptance_date)
    THEN
        INSERT INTO compliance_alert (
            entity_type, entity_id, alert_code, alert_type, severity,
            title, message, status, branch_id
        )
        SELECT
            'INVOICE', NEW.id, 'INVOICE_BEFORE_DELIVERY', 'Revenue Recognition', 'HIGH',
            'Invoice issued before activity DONE/acceptance',
            format('Invoice %s dated %s issued before activity DONE or before acceptance date (%s).',
                   NEW.invoice_number, NEW.invoice_date,
                   COALESCE(v_acceptance_date::text, 'not set')),
            'OPEN', v_branch_id
        WHERE NOT EXISTS (
            SELECT 1 FROM compliance_alert
            WHERE entity_type = 'INVOICE'
              AND entity_id   = NEW.id
              AND alert_code  = 'INVOICE_BEFORE_DELIVERY'
              AND status IN ('OPEN','ACKNOWLEDGED')
        );
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_invoice_delivery_compliance
    AFTER INSERT OR UPDATE OF status, invoice_date, activity_id ON invoice
    FOR EACH ROW EXECUTE FUNCTION fn_check_invoice_before_delivery();


-- ─── 7.5 Compliance: PO Budget Exceeded ───────────────────────
CREATE OR REPLACE FUNCTION fn_check_po_budget()
RETURNS TRIGGER AS $$
DECLARE
    v_total_activity NUMERIC(18,2);
    v_po_total       NUMERIC(18,2);
    v_po_number      VARCHAR(60);
    v_branch_id      UUID;
BEGIN
    SELECT SUM(a.actual_value), po.total_amount, po.po_number, p.branch_id
    INTO   v_total_activity, v_po_total, v_po_number, v_branch_id
    FROM   activity a
    JOIN   purchase_order po ON po.id = a.po_id
    JOIN   project p         ON p.id  = po.project_id
    WHERE  a.po_id = NEW.po_id
    GROUP BY po.total_amount, po.po_number, p.branch_id;

    IF v_total_activity > v_po_total THEN
        INSERT INTO compliance_alert (
            entity_type, entity_id, alert_code, alert_type, severity,
            title, message, threshold_value, actual_value, status, branch_id
        )
        SELECT
            'PURCHASE_ORDER', NEW.po_id, 'PO_BUDGET_EXCEEDED', 'Compliance', 'CRITICAL',
            'PO budget exceeded',
            format('Total activity value (%s) exceeds PO %s amount (%s).',
                   v_total_activity, v_po_number, v_po_total),
            v_po_total, v_total_activity, 'OPEN', v_branch_id
        WHERE NOT EXISTS (
            SELECT 1 FROM compliance_alert
            WHERE entity_type = 'PURCHASE_ORDER'
              AND entity_id   = NEW.po_id
              AND alert_code  = 'PO_BUDGET_EXCEEDED'
              AND status IN ('OPEN','ACKNOWLEDGED')
        );
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_po_budget_check
    AFTER INSERT OR UPDATE OF actual_value, po_id ON activity
    FOR EACH ROW EXECUTE FUNCTION fn_check_po_budget();


-- ════════════════════════════════════════════════════════════════
-- 8. ANALYTICS VIEWS
-- ════════════════════════════════════════════════════════════════

-- ─── 8.1 vw_aging_analysis (Aging Type A: due_date → today) ───
CREATE OR REPLACE VIEW vw_aging_analysis AS
SELECT
    inv.id                              AS invoice_id,
    inv.invoice_number,
    inv.invoice_date,
    inv.due_date,
    inv.total_amount,
    inv.amount_paid,
    inv.amount_outstanding,
    CASE
        WHEN inv.status = 'PAID'                                  THEN 'PAID'
        WHEN inv.due_date >= CURRENT_DATE                         THEN 'CURRENT'
        WHEN (CURRENT_DATE - inv.due_date) BETWEEN 1  AND 30      THEN '1-30'
        WHEN (CURRENT_DATE - inv.due_date) BETWEEN 31 AND 60      THEN '31-60'
        WHEN (CURRENT_DATE - inv.due_date) BETWEEN 61 AND 90      THEN '61-90'
        ELSE '90+'
    END                                 AS aging_bucket,
    (CURRENT_DATE - inv.due_date)       AS days_overdue,
    inv.status                          AS invoice_status,
    c.id                                AS customer_id,
    c.name                              AS customer_name,
    c.risk_score                        AS customer_risk_score,
    p.id                                AS project_id,
    p.code                              AS project_code,
    p.name                              AS project_name,
    b.id                                AS branch_id,
    b.name                              AS branch_name,
    co.name                             AS country_name,
    pm.full_name                        AS pm_name,
    pm.email                            AS pm_email
FROM  invoice           inv
JOIN  activity          a   ON a.id   = inv.activity_id
JOIN  purchase_order    po  ON po.id  = a.po_id
JOIN  project           p   ON p.id   = po.project_id
JOIN  customer          c   ON c.id   = inv.customer_id
JOIN  branch            b   ON b.id   = p.branch_id
JOIN  country           co  ON co.id  = b.country_id
LEFT JOIN project_manager pm ON pm.id = p.pm_id
WHERE inv.status NOT IN ('PAID','WRITTEN_OFF');


-- ─── 8.2 vw_aging_type_b (Billing delay: activity → invoice) ──
CREATE OR REPLACE VIEW vw_aging_type_b AS
SELECT
    inv.id                              AS invoice_id,
    inv.invoice_number,
    inv.invoice_date,
    a.id                                AS activity_id,
    a.name                              AS activity_name,
    a.actual_end                        AS activity_actual_end,
    a.activity_month_end,
    a.acceptance_date,
    (inv.invoice_date - a.activity_month_end) AS billing_delay_days,
    CASE
        WHEN (inv.invoice_date - a.activity_month_end) <= 15  THEN '0-15 (On-Time)'
        WHEN (inv.invoice_date - a.activity_month_end) <= 30  THEN '16-30 (Acceptable)'
        WHEN (inv.invoice_date - a.activity_month_end) <= 60  THEN '31-60 (Late)'
        WHEN (inv.invoice_date - a.activity_month_end) <= 90  THEN '61-90 (Critical)'
        ELSE '90+ (Severe)'
    END                                 AS billing_delay_bucket,
    inv.total_amount                    AS invoice_amount,
    inv.currency_code,
    c.id                                AS customer_id,
    c.name                              AS customer_name,
    p.code                              AS project_code,
    p.name                              AS project_name,
    b.name                              AS branch_name,
    co.name                             AS country_name,
    pm.full_name                        AS pm_name
FROM invoice inv
JOIN activity a            ON a.id = inv.activity_id
JOIN purchase_order po     ON po.id = a.po_id
JOIN project p             ON p.id  = po.project_id
JOIN customer c            ON c.id  = inv.customer_id
JOIN branch b              ON b.id  = p.branch_id
JOIN country co            ON co.id = b.country_id
LEFT JOIN project_manager pm ON pm.id = p.pm_id
WHERE a.actual_end IS NOT NULL
  AND inv.status NOT IN ('DRAFT','WRITTEN_OFF');


-- ─── 8.3 vw_revenue_funnel (lifecycle leakage) ────────────────
CREATE OR REPLACE VIEW vw_revenue_funnel AS
SELECT
    b.id                                AS branch_id,
    b.name                              AS branch_name,
    co.name                             AS country_name,
    -- Stage values
    COALESCE(SUM(po.total_amount), 0)                                            AS stage1_po_value,
    COALESCE(SUM(CASE WHEN a.status = 'DONE' THEN a.actual_value END), 0)        AS stage2_done_value,
    COALESCE(SUM(inv.total_amount), 0)                                           AS stage3_invoiced_value,
    COALESCE(SUM(inv.amount_paid), 0)                                            AS stage4_collected_value,
    -- Leakages
    COALESCE(SUM(CASE WHEN a.id IS NULL THEN po.total_amount END), 0)            AS leak_po_no_activity,
    COALESCE(SUM(CASE WHEN a.status = 'DONE' AND inv.id IS NULL
                       THEN a.actual_value END), 0)                              AS leak_done_no_invoice,
    COALESCE(SUM(inv.amount_outstanding), 0)                                     AS leak_invoiced_uncollected,
    -- Conversion %
    ROUND(
      COALESCE(SUM(CASE WHEN a.status='DONE' THEN a.actual_value END),0)
      / NULLIF(SUM(po.total_amount),0) * 100, 2)                                 AS po_to_done_pct,
    ROUND(
      COALESCE(SUM(inv.total_amount),0)
      / NULLIF(SUM(CASE WHEN a.status='DONE' THEN a.actual_value END),0) * 100, 2) AS done_to_invoice_pct,
    ROUND(
      COALESCE(SUM(inv.amount_paid),0)
      / NULLIF(SUM(inv.total_amount),0) * 100, 2)                                AS invoice_to_cash_pct,
    ROUND(
      COALESCE(SUM(inv.amount_paid),0)
      / NULLIF(SUM(po.total_amount),0) * 100, 2)                                 AS overall_po_to_cash_pct
FROM branch b
JOIN country co            ON co.id = b.country_id
LEFT JOIN project p        ON p.branch_id = b.id
LEFT JOIN purchase_order po ON po.project_id = p.id
LEFT JOIN activity a       ON a.po_id = po.id
LEFT JOIN invoice inv      ON inv.activity_id = a.id
   AND inv.status NOT IN ('DRAFT','WRITTEN_OFF')
GROUP BY b.id, b.name, co.name;


-- ─── 8.4 vw_customer_payment_behavior ─────────────────────────
CREATE OR REPLACE VIEW vw_customer_payment_behavior AS
SELECT
    c.id                                AS customer_id,
    c.name                              AS customer_name,
    c.segment,
    c.payment_terms_days                AS contracted_terms_days,
    c.credit_limit,
    c.outstanding_balance,
    c.risk_score,
    c.churn_probability,
    c.blacklisted,
    COUNT(DISTINCT inv.id)              AS total_invoices,
    COALESCE(SUM(inv.total_amount), 0)  AS total_invoiced_value,
    COALESCE(SUM(inv.amount_paid), 0)   AS total_collected_value,
    COALESCE(SUM(inv.amount_outstanding), 0) AS total_outstanding,
    ROUND(
      COALESCE(SUM(inv.amount_paid),0)
      / NULLIF(SUM(inv.total_amount),0) * 100, 2)                                AS collection_rate_pct,
    -- Weighted-by-amount avg days to pay (Ibrahim's methodology rule)
    ROUND(
      SUM(CASE WHEN col.status='CLEARED' THEN col.days_to_pay * col.amount_collected ELSE 0 END)::numeric
      / NULLIF(SUM(CASE WHEN col.status='CLEARED' THEN col.amount_collected ELSE 0 END), 0), 1)
        AS weighted_avg_days_to_pay,
    ROUND(
      SUM(CASE WHEN col.days_to_pay <= c.payment_terms_days THEN 1 ELSE 0 END)::numeric * 100
      / NULLIF(COUNT(col.id), 0), 2)                                             AS sla_adherence_pct,
    COALESCE(SUM(CASE WHEN inv.due_date < CURRENT_DATE
                       AND inv.status NOT IN ('PAID','WRITTEN_OFF')
                       THEN inv.amount_outstanding END), 0)                      AS overdue_amount,
    ROUND(c.outstanding_balance / NULLIF(c.credit_limit, 0) * 100, 2)            AS credit_utilization_pct,
    CASE
        WHEN c.blacklisted                                                       THEN 'BLACKLISTED'
        WHEN COALESCE(SUM(inv.amount_outstanding), 0) = 0                        THEN 'NO_EXPOSURE'
        WHEN c.outstanding_balance > c.credit_limit                              THEN 'LIMIT_BREACH'
        WHEN SUM(CASE WHEN inv.due_date < CURRENT_DATE
                       AND inv.status NOT IN ('PAID','WRITTEN_OFF')
                       THEN 1 ELSE 0 END) > 0                                    THEN 'OVERDUE'
        ELSE 'CURRENT'
    END                                                                          AS behavior_status
FROM customer c
LEFT JOIN invoice inv    ON inv.customer_id = c.id
LEFT JOIN collection col ON col.invoice_id  = inv.id
GROUP BY c.id, c.name, c.segment, c.payment_terms_days,
         c.credit_limit, c.outstanding_balance, c.risk_score,
         c.churn_probability, c.blacklisted;


-- ─── 8.5 vw_branch_performance ────────────────────────────────
CREATE OR REPLACE VIEW vw_branch_performance AS
SELECT
    b.id                                AS branch_id,
    b.name                              AS branch_name,
    b.code                              AS branch_code,
    co.name                             AS country_name,
    co.region,
    COUNT(DISTINCT p.id)                AS total_projects,
    COUNT(DISTINCT CASE WHEN p.status='ACTIVE' THEN p.id END) AS active_projects,
    COUNT(DISTINCT c.id)                AS total_customers,
    COUNT(DISTINCT pm.id)               AS total_pms,
    COALESCE(SUM(p.total_contracted_value), 0)  AS total_contract_value,
    COALESCE(SUM(inv.total_amount), 0)          AS total_invoiced,
    COALESCE(SUM(inv.amount_paid), 0)           AS total_collected,
    COALESCE(SUM(inv.amount_outstanding), 0)    AS total_outstanding,
    ROUND(
      COALESCE(SUM(inv.amount_paid),0)
      / NULLIF(SUM(inv.total_amount),0) * 100, 2)                AS collection_rate_pct,
    ROUND(
      SUM(CASE WHEN col.status='CLEARED' THEN col.days_to_pay * col.amount_collected ELSE 0 END)::numeric
      / NULLIF(SUM(CASE WHEN col.status='CLEARED' THEN col.amount_collected ELSE 0 END), 0), 1)
        AS weighted_avg_dso,
    COUNT(DISTINCT CASE WHEN ca.status='OPEN' AND ca.severity='CRITICAL'
                        THEN ca.id END)         AS open_critical_alerts,
    COUNT(DISTINCT CASE WHEN ca.status='OPEN' AND ca.severity='HIGH'
                        THEN ca.id END)         AS open_high_alerts,
    COUNT(DISTINCT CASE WHEN ca.status='OPEN' AND ca.severity='WARNING'
                        THEN ca.id END)         AS open_warning_alerts,
    COUNT(DISTINCT CASE WHEN c.blacklisted THEN c.id END)              AS blacklisted_customers,
    COUNT(DISTINCT CASE WHEN c.risk_score >= 70 THEN c.id END)         AS high_risk_customers
FROM branch b
JOIN country co              ON co.id = b.country_id
LEFT JOIN project_manager pm ON pm.branch_id = b.id
LEFT JOIN project p          ON p.branch_id  = b.id
LEFT JOIN customer c         ON c.branch_id  = b.id
LEFT JOIN purchase_order po  ON po.project_id = p.id
LEFT JOIN activity a         ON a.po_id      = po.id
LEFT JOIN invoice inv        ON inv.activity_id = a.id
LEFT JOIN collection col     ON col.invoice_id  = inv.id
LEFT JOIN compliance_alert ca ON ca.branch_id   = b.id
GROUP BY b.id, b.name, b.code, co.name, co.region;


-- ─── 8.6 vw_pm_performance ────────────────────────────────────
CREATE OR REPLACE VIEW vw_pm_performance AS
SELECT
    pm.id,
    pm.full_name,
    pm.employee_id,
    b.name                                                  AS branch,
    COUNT(DISTINCT p.id)                                    AS total_projects,
    COUNT(DISTINCT CASE WHEN p.status='ACTIVE' THEN p.id END) AS active_projects,
    COALESCE(SUM(p.total_contracted_value), 0)              AS total_portfolio_value,
    COALESCE(SUM(inv.total_amount), 0)                      AS total_invoiced,
    COALESCE(SUM(inv.amount_paid), 0)                       AS total_collected,
    ROUND(AVG(col.days_to_pay)::numeric, 1)                 AS avg_days_to_pay,
    ROUND(
      SUM(CASE WHEN a.actual_end <= a.planned_end AND a.actual_end IS NOT NULL THEN 1 ELSE 0 END)::numeric
      * 100 / NULLIF(COUNT(a.id), 0), 2)                    AS on_time_delivery_pct,
    COUNT(DISTINCT CASE WHEN ca.status='OPEN' THEN ca.id END) AS open_compliance_alerts,
    pm.performance_score
FROM project_manager pm
JOIN branch b ON b.id = pm.branch_id
LEFT JOIN project           p   ON p.pm_id          = pm.id
LEFT JOIN purchase_order    po  ON po.project_id    = p.id
LEFT JOIN activity          a   ON a.po_id          = po.id
LEFT JOIN invoice           inv ON inv.activity_id  = a.id
LEFT JOIN collection        col ON col.invoice_id   = inv.id
LEFT JOIN compliance_alert  ca  ON ca.entity_id     = p.id
GROUP BY pm.id, pm.full_name, pm.employee_id, b.name, pm.performance_score;


-- ─── 8.7 vw_revenue_summary (per-project P&L view) ────────────
CREATE OR REPLACE VIEW vw_revenue_summary AS
SELECT
    p.id                                AS project_id,
    p.code                              AS project_code,
    p.name                              AS project_name,
    p.status                            AS project_status,
    b.id                                AS branch_id,
    b.name                              AS branch_name,
    co.iso_code                         AS country_code,
    co.name                             AS country_name,
    c.id                                AS customer_id,
    c.name                              AS customer_name,
    c.segment                           AS customer_segment,
    pm.full_name                        AS pm_name,
    p.total_contracted_value,
    p.currency_code,
    COALESCE(SUM(po.total_amount), 0)        AS total_po_value,
    COALESCE(SUM(a.actual_value), 0)         AS total_activity_value,
    COALESCE(SUM(inv.total_amount), 0)       AS total_invoiced,
    COALESCE(SUM(inv.amount_paid), 0)        AS total_collected,
    COALESCE(SUM(inv.amount_outstanding), 0) AS total_outstanding,
    COALESCE(SUM(CASE WHEN inv.due_date >= CURRENT_DATE
                       THEN inv.amount_outstanding END), 0)                       AS aging_current,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - inv.due_date) BETWEEN 1 AND 30
                       THEN inv.amount_outstanding END), 0)                       AS aging_1_30,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - inv.due_date) BETWEEN 31 AND 60
                       THEN inv.amount_outstanding END), 0)                       AS aging_31_60,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - inv.due_date) BETWEEN 61 AND 90
                       THEN inv.amount_outstanding END), 0)                       AS aging_61_90,
    COALESCE(SUM(CASE WHEN (CURRENT_DATE - inv.due_date) > 90
                       THEN inv.amount_outstanding END), 0)                       AS aging_90_plus,
    ROUND(SUM(inv.amount_paid) / NULLIF(SUM(inv.total_amount), 0) * 100, 2)       AS collection_rate_pct
FROM project p
JOIN branch              b   ON b.id   = p.branch_id
JOIN country             co  ON co.id  = b.country_id
JOIN customer            c   ON c.id   = p.customer_id
LEFT JOIN project_manager pm ON pm.id  = p.pm_id
LEFT JOIN purchase_order  po ON po.project_id   = p.id
LEFT JOIN activity        a  ON a.po_id         = po.id
LEFT JOIN invoice         inv ON inv.activity_id = a.id
GROUP BY p.id, p.code, p.name, p.status, b.id, b.name,
         co.iso_code, co.name, c.id, c.name, c.segment,
         pm.full_name, p.total_contracted_value, p.currency_code;


-- ════════════════════════════════════════════════════════════════
-- 9. MATERIALIZED VIEWS (for heavy dashboards — refresh on schedule)
-- ════════════════════════════════════════════════════════════════
-- Use a materialized view ONLY when the underlying calculation is heavy
-- AND the dashboard tolerates X-minute staleness. Refresh via cron/job.

CREATE MATERIALIZED VIEW mv_executive_kpis AS
SELECT
    CURRENT_DATE                                           AS snapshot_date,
    COUNT(DISTINCT b.id)                                   AS total_branches,
    COUNT(DISTINCT b.country_id)                           AS total_countries,
    COUNT(DISTINCT c.id)                                   AS total_customers,
    COUNT(DISTINCT p.id)                                   AS total_projects,
    COUNT(DISTINCT CASE WHEN p.status='ACTIVE' THEN p.id END) AS active_projects,
    COALESCE(SUM(po.total_amount), 0)                      AS total_po_value,
    COALESCE(SUM(inv.total_amount), 0)                     AS total_invoiced,
    COALESCE(SUM(inv.amount_paid), 0)                      AS total_collected,
    COALESCE(SUM(inv.amount_outstanding), 0)               AS total_outstanding,
    ROUND(
      COALESCE(SUM(inv.amount_paid),0)
      / NULLIF(SUM(inv.total_amount),0) * 100, 2)          AS global_collection_rate,
    COUNT(DISTINCT CASE WHEN ca.status='OPEN' AND ca.severity='CRITICAL'
                        THEN ca.id END)                    AS open_critical_alerts
FROM branch b
LEFT JOIN customer       c   ON c.branch_id   = b.id
LEFT JOIN project        p   ON p.branch_id   = b.id
LEFT JOIN purchase_order po  ON po.project_id = p.id
LEFT JOIN activity       a   ON a.po_id       = po.id
LEFT JOIN invoice        inv ON inv.activity_id = a.id
LEFT JOIN compliance_alert ca ON ca.branch_id = b.id;

CREATE UNIQUE INDEX idx_mv_executive_snapshot ON mv_executive_kpis(snapshot_date);

-- Refresh helper (call from APScheduler/cron):
--   REFRESH MATERIALIZED VIEW CONCURRENTLY mv_executive_kpis;


-- ════════════════════════════════════════════════════════════════
-- 10. SEED DATA — base reference rows
-- ════════════════════════════════════════════════════════════════
INSERT INTO country (name, iso_code, iso_code_3, currency_code, currency_symbol, timezone, region, phone_prefix, vat_rate) VALUES
('Egypt',         'EG', 'EGY', 'EGP', 'E£', 'Africa/Cairo',       'North Africa',  '+20',  14.00),
('Kenya',         'KE', 'KEN', 'KES', 'KSh','Africa/Nairobi',     'East Africa',   '+254', 16.00),
('Tanzania',      'TZ', 'TZA', 'TZS', 'TSh','Africa/Dar_es_Salaam','East Africa',  '+255', 18.00),
('Malawi',        'MW', 'MWI', 'MWK', 'MK', 'Africa/Blantyre',    'Southern Africa','+265', 16.50),
('Madagascar',    'MG', 'MDG', 'MGA', 'Ar', 'Indian/Antananarivo','East Africa',   '+261', 20.00),
('Mozambique',    'MZ', 'MOZ', 'MZN', 'MT', 'Africa/Maputo',      'Southern Africa','+258', 17.00),
('Comoros',       'KM', 'COM', 'KMF', 'CF', 'Indian/Comoro',      'East Africa',   '+269',  0.00),
('Tunisia',       'TN', 'TUN', 'TND', 'DT', 'Africa/Tunis',       'North Africa',  '+216', 19.00);


-- ════════════════════════════════════════════════════════════════
-- END OF SCHEMA
-- ════════════════════════════════════════════════════════════════
-- Smoke-test queries:
--   SELECT * FROM alert_definition;
--   SELECT * FROM country;
--   SELECT * FROM vw_aging_analysis LIMIT 5;
--   SELECT * FROM vw_revenue_funnel;
--   REFRESH MATERIALIZED VIEW mv_executive_kpis;
-- ================================================================
