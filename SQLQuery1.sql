-- ============================================================
-- TELECOM REVENUE INTELLIGENCE PLATFORM — SCHEMA UPGRADE v2
-- Adds: compliance triggers, funnel analytics, aging type B,
--       customer payment behavior, branch performance,
--       optional ETL audit layer.
-- Target: SQL Server (T-SQL)
-- ============================================================
-- Apply AFTER the original schema is in place.
-- Each section is GO-separated; can be applied incrementally.
-- ============================================================


-- ════════════════════════════════════════════════════════════
-- 1. COMPLIANCE TRIGGER — PO Date must precede Activity Date
-- ════════════════════════════════════════════════════════════
-- Business Rule: An activity cannot start before its PO is issued.
-- If violated → auto-insert compliance_alert (CRITICAL severity).
-- This is the single most important governance rule in the system.

IF OBJECT_ID('trg_activity_po_date_compliance','TR') IS NOT NULL
    DROP TRIGGER trg_activity_po_date_compliance;
GO

CREATE TRIGGER trg_activity_po_date_compliance
ON activity
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Insert CRITICAL alerts for any activity starting before its PO date
    INSERT INTO compliance_alert (
        entity_type, entity_id, alert_code, alert_type,
        severity, title, message,
        threshold_value, actual_value, status, branch_id
    )
    SELECT
        'ACTIVITY',
        i.id,
        'ACTIVITY_BEFORE_PO',
        'Compliance',
        'CRITICAL',
        'Activity start date precedes PO date',
        CONCAT(
            'Activity "', i.name, '" has actual_start (', CONVERT(VARCHAR(10), i.actual_start, 120),
            ') BEFORE PO date (', CONVERT(VARCHAR(10), po.po_date, 120),
            '). PO: ', po.po_number, '. This violates the procurement compliance rule.'
        ),
        DATEDIFF(DAY, po.po_date, i.actual_start),  -- negative number = severity of breach
        0,
        'OPEN',
        p.branch_id
    FROM inserted i
    JOIN purchase_order po ON po.id = i.po_id
    JOIN project p         ON p.id  = po.project_id
    WHERE i.actual_start IS NOT NULL
      AND i.actual_start < po.po_date
      -- Avoid duplicate alerts for the same activity
      AND NOT EXISTS (
          SELECT 1 FROM compliance_alert ca
          WHERE ca.entity_type = 'ACTIVITY'
            AND ca.entity_id   = i.id
            AND ca.alert_code  = 'ACTIVITY_BEFORE_PO'
            AND ca.status IN ('OPEN','ACKNOWLEDGED')
      );
END
GO

-- Register the new alert definition
IF NOT EXISTS (SELECT 1 FROM alert_definition WHERE code = 'ACTIVITY_BEFORE_PO')
    INSERT INTO alert_definition VALUES
    ('ACTIVITY_BEFORE_PO', 'Compliance', 'CRITICAL',
     'Activity started before PO issued',
     'Activity actual_start date is earlier than the associated PO date. Violates procurement compliance.',
     1);
GO


-- ════════════════════════════════════════════════════════════
-- 2. COMPLIANCE TRIGGER — Invoice cannot precede Activity completion
-- ════════════════════════════════════════════════════════════
-- Business Rule: You cannot invoice an activity before it's DONE.
-- Telecom managed services: revenue recognition tied to delivery acceptance.

IF OBJECT_ID('trg_invoice_activity_compliance','TR') IS NOT NULL
    DROP TRIGGER trg_invoice_activity_compliance;
GO

CREATE TRIGGER trg_invoice_activity_compliance
ON invoice
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO compliance_alert (
        entity_type, entity_id, alert_code, alert_type,
        severity, title, message, status, branch_id
    )
    SELECT
        'INVOICE',
        i.id,
        'INVOICE_BEFORE_DELIVERY',
        'Revenue Recognition',
        'HIGH',
        'Invoice issued before activity completion',
        CONCAT(
            'Invoice ', i.invoice_number, ' dated ', CONVERT(VARCHAR(10), i.invoice_date, 120),
            ' was issued before linked activity reached DONE status or its acceptance date (',
            ISNULL(CONVERT(VARCHAR(10), a.acceptance_date, 120), 'not set'), ').'
        ),
        'OPEN',
        p.branch_id
    FROM inserted i
    JOIN activity a        ON a.id = i.activity_id
    JOIN purchase_order po ON po.id = a.po_id
    JOIN project p         ON p.id  = po.project_id
    WHERE i.status NOT IN ('DRAFT','WRITTEN_OFF')
      AND (
          a.status <> 'DONE'
          OR (a.acceptance_date IS NOT NULL AND i.invoice_date < a.acceptance_date)
      )
      AND NOT EXISTS (
          SELECT 1 FROM compliance_alert ca
          WHERE ca.entity_type = 'INVOICE'
            AND ca.entity_id   = i.id
            AND ca.alert_code  = 'INVOICE_BEFORE_DELIVERY'
            AND ca.status IN ('OPEN','ACKNOWLEDGED')
      );
END
GO

IF NOT EXISTS (SELECT 1 FROM alert_definition WHERE code = 'INVOICE_BEFORE_DELIVERY')
    INSERT INTO alert_definition VALUES
    ('INVOICE_BEFORE_DELIVERY', 'Revenue Recognition', 'HIGH',
     'Invoice issued before activity completion',
     'Invoice date precedes activity DONE status or acceptance date. Violates revenue recognition policy.',
     1);
GO


-- ════════════════════════════════════════════════════════════
-- 3. VIEW — Revenue Funnel (lifecycle leakage analysis)
-- ════════════════════════════════════════════════════════════
-- Shows where revenue gets stuck in the pipeline:
--   PO issued → Activity done → Invoice raised → Cash collected
-- Each "gap" represents a leakage point.

IF OBJECT_ID('vw_revenue_funnel','V') IS NOT NULL DROP VIEW vw_revenue_funnel;
GO

CREATE VIEW vw_revenue_funnel AS
WITH funnel AS (
    SELECT
        b.id                            AS branch_id,
        b.name                          AS branch_name,
        co.name                         AS country_name,

        -- Stage 1: PO Value (signed contracts)
        SUM(po.total_amount)            AS stage1_po_value,
        COUNT(DISTINCT po.id)           AS stage1_po_count,

        -- Stage 2: Activity completed (DONE)
        SUM(CASE WHEN a.status = 'DONE' THEN a.actual_value ELSE 0 END) AS stage2_done_value,
        COUNT(DISTINCT CASE WHEN a.status = 'DONE' THEN a.id END)       AS stage2_done_count,

        -- Stage 3: Invoiced
        SUM(ISNULL(inv.total_amount, 0))             AS stage3_invoiced_value,
        COUNT(DISTINCT inv.id)                       AS stage3_invoiced_count,

        -- Stage 4: Collected (cleared)
        SUM(ISNULL(inv.amount_paid, 0))              AS stage4_collected_value,

        -- LEAKAGE 1: PO with no activity
        SUM(CASE WHEN a.id IS NULL THEN po.total_amount ELSE 0 END) AS leak_po_no_activity,

        -- LEAKAGE 2: Activity DONE but no invoice
        SUM(CASE WHEN a.status = 'DONE' AND inv.id IS NULL THEN a.actual_value ELSE 0 END)
            AS leak_done_no_invoice,

        -- LEAKAGE 3: Invoice issued but unpaid (outstanding)
        SUM(ISNULL(inv.amount_outstanding, 0))       AS leak_invoiced_uncollected
    FROM branch b
    JOIN country co            ON co.id = b.country_id
    LEFT JOIN project p        ON p.branch_id = b.id
    LEFT JOIN purchase_order po ON po.project_id = p.id
    LEFT JOIN activity a       ON a.po_id = po.id
    LEFT JOIN invoice inv      ON inv.activity_id = a.id
        AND inv.status NOT IN ('DRAFT','WRITTEN_OFF')
    GROUP BY b.id, b.name, co.name
)
SELECT
    branch_id,
    branch_name,
    country_name,
    stage1_po_value,
    stage2_done_value,
    stage3_invoiced_value,
    stage4_collected_value,
    -- Conversion rates between stages
    CASE WHEN stage1_po_value > 0
         THEN ROUND(stage2_done_value * 100.0 / stage1_po_value, 2) ELSE 0 END  AS po_to_done_pct,
    CASE WHEN stage2_done_value > 0
         THEN ROUND(stage3_invoiced_value * 100.0 / stage2_done_value, 2) ELSE 0 END AS done_to_invoice_pct,
    CASE WHEN stage3_invoiced_value > 0
         THEN ROUND(stage4_collected_value * 100.0 / stage3_invoiced_value, 2) ELSE 0 END AS invoice_to_cash_pct,
    -- Leakage amounts (the money stuck at each stage)
    leak_po_no_activity,
    leak_done_no_invoice,
    leak_invoiced_uncollected,
    -- Overall PO → Cash conversion (the headline KPI)
    CASE WHEN stage1_po_value > 0
         THEN ROUND(stage4_collected_value * 100.0 / stage1_po_value, 2) ELSE 0 END AS overall_po_to_cash_pct
FROM funnel;
GO


-- ════════════════════════════════════════════════════════════
-- 4. VIEW — Aging Type B (Activity Month-End → Invoice Date)
-- ════════════════════════════════════════════════════════════
-- Telecom managed services KPI:
--   How fast does the BU convert delivered work into invoices?
-- Aging Type A (existing) = invoice → cash (collection delay)
-- Aging Type B (new)      = activity → invoice (billing delay)
-- Both delays destroy working capital. B is usually the hidden one.

IF OBJECT_ID('vw_aging_type_b_billing_delay','V') IS NOT NULL
    DROP VIEW vw_aging_type_b_billing_delay;
GO

CREATE VIEW vw_aging_type_b_billing_delay AS
SELECT
    inv.id                              AS invoice_id,
    inv.invoice_number,
    inv.invoice_date,
    a.id                                AS activity_id,
    a.name                              AS activity_name,
    a.actual_end                        AS activity_actual_end,
    EOMONTH(a.actual_end)               AS activity_month_end,
    a.acceptance_date,
    -- Type B billing delay: month-end of activity → invoice date
    DATEDIFF(DAY, EOMONTH(a.actual_end), inv.invoice_date) AS billing_delay_days,
    CASE
        WHEN DATEDIFF(DAY, EOMONTH(a.actual_end), inv.invoice_date) <= 15  THEN '0-15 (On-Time)'
        WHEN DATEDIFF(DAY, EOMONTH(a.actual_end), inv.invoice_date) <= 30  THEN '16-30 (Acceptable)'
        WHEN DATEDIFF(DAY, EOMONTH(a.actual_end), inv.invoice_date) <= 60  THEN '31-60 (Late)'
        WHEN DATEDIFF(DAY, EOMONTH(a.actual_end), inv.invoice_date) <= 90  THEN '61-90 (Critical)'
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
GO


-- ════════════════════════════════════════════════════════════
-- 5. VIEW — Customer Payment Behavior
-- ════════════════════════════════════════════════════════════
-- Per-customer scoreboard: how do they actually pay?
-- Feeds risk scoring, credit limit reviews, and collection prioritization.

IF OBJECT_ID('vw_customer_payment_behavior','V') IS NOT NULL
    DROP VIEW vw_customer_payment_behavior;
GO

CREATE VIEW vw_customer_payment_behavior AS
SELECT
    c.id                                AS customer_id,
    c.name                              AS customer_name,
    c.segment,
    c.payment_terms_days                AS contracted_terms_days,
    c.credit_limit,
    c.outstanding_balance,
    c.risk_score,
    c.churn_probability,
    -- Invoicing volume
    COUNT(DISTINCT inv.id)              AS total_invoices,
    SUM(inv.total_amount)               AS total_invoiced_value,
    SUM(inv.amount_paid)                AS total_collected_value,
    SUM(inv.amount_outstanding)         AS total_outstanding,
    -- Collection efficiency
    CASE WHEN SUM(inv.total_amount) > 0
         THEN ROUND(SUM(inv.amount_paid) * 100.0 / SUM(inv.total_amount), 2)
         ELSE 0 END                     AS collection_rate_pct,
    -- Actual payment delay (weighted by amount — Ibrahim's rule)
    CASE WHEN SUM(CASE WHEN col.status = 'CLEARED' THEN col.amount_collected ELSE 0 END) > 0
         THEN ROUND(
              SUM(CASE WHEN col.status = 'CLEARED'
                       THEN col.days_to_pay * col.amount_collected
                       ELSE 0 END)
              * 1.0 /
              SUM(CASE WHEN col.status = 'CLEARED'
                       THEN col.amount_collected
                       ELSE 0 END), 1)
         ELSE NULL END                  AS weighted_avg_days_to_pay,
    -- SLA adherence: payments made within contracted terms
    CASE WHEN COUNT(col.id) > 0
         THEN ROUND(
              SUM(CASE WHEN col.days_to_pay <= c.payment_terms_days THEN 1.0 ELSE 0 END)
              * 100.0 / COUNT(col.id), 2)
         ELSE NULL END                  AS sla_adherence_pct,
    -- Overdue exposure
    SUM(CASE WHEN inv.due_date < CAST(GETDATE() AS DATE)
              AND inv.status NOT IN ('PAID','WRITTEN_OFF')
              THEN inv.amount_outstanding ELSE 0 END) AS overdue_amount,
    -- Credit utilization
    CASE WHEN c.credit_limit > 0
         THEN ROUND(c.outstanding_balance * 100.0 / c.credit_limit, 2)
         ELSE NULL END                  AS credit_utilization_pct,
    -- Behavior classification
    CASE
        WHEN c.blacklisted = 1                                            THEN 'BLACKLISTED'
        WHEN SUM(inv.amount_outstanding) = 0                              THEN 'NO_EXPOSURE'
        WHEN c.outstanding_balance > c.credit_limit                       THEN 'LIMIT_BREACH'
        WHEN SUM(CASE WHEN inv.due_date < CAST(GETDATE() AS DATE)
                       AND inv.status NOT IN ('PAID','WRITTEN_OFF')
                       THEN 1 ELSE 0 END) > 0                             THEN 'OVERDUE'
        ELSE 'CURRENT'
    END                                 AS behavior_status
FROM customer c
LEFT JOIN invoice inv ON inv.customer_id = c.id
LEFT JOIN collection col ON col.invoice_id = inv.id
GROUP BY
    c.id, c.name, c.segment, c.payment_terms_days,
    c.credit_limit, c.outstanding_balance, c.risk_score,
    c.churn_probability, c.blacklisted;
GO


-- ════════════════════════════════════════════════════════════
-- 6. VIEW — Branch Performance Scorecard
-- ════════════════════════════════════════════════════════════
-- Per-branch consolidated KPIs — for Area MD / Country MD reviews.
-- Uses WEIGHTED averages (sum/sum), not simple avg of percentages.

IF OBJECT_ID('vw_branch_performance','V') IS NOT NULL DROP VIEW vw_branch_performance;
GO

CREATE VIEW vw_branch_performance AS
SELECT
    b.id                                AS branch_id,
    b.name                              AS branch_name,
    b.code                              AS branch_code,
    co.name                             AS country_name,
    co.region,
    -- Portfolio scale
    COUNT(DISTINCT p.id)                AS total_projects,
    COUNT(DISTINCT CASE WHEN p.status = 'ACTIVE' THEN p.id END) AS active_projects,
    COUNT(DISTINCT c.id)                AS total_customers,
    COUNT(DISTINCT pm.id)               AS total_pms,
    -- Financial KPIs
    ISNULL(SUM(p.total_contracted_value), 0)        AS total_contract_value,
    ISNULL(SUM(inv.total_amount), 0)                AS total_invoiced,
    ISNULL(SUM(inv.amount_paid), 0)                 AS total_collected,
    ISNULL(SUM(inv.amount_outstanding), 0)          AS total_outstanding,
    -- WEIGHTED collection rate (numerator / denominator)
    CASE WHEN SUM(inv.total_amount) > 0
         THEN ROUND(SUM(inv.amount_paid) * 100.0 / SUM(inv.total_amount), 2)
         ELSE 0 END                                 AS collection_rate_pct,
    -- WEIGHTED avg days to pay
    CASE WHEN SUM(CASE WHEN col.status = 'CLEARED' THEN col.amount_collected ELSE 0 END) > 0
         THEN ROUND(
              SUM(CASE WHEN col.status = 'CLEARED'
                       THEN col.days_to_pay * col.amount_collected ELSE 0 END)
              * 1.0 /
              SUM(CASE WHEN col.status = 'CLEARED'
                       THEN col.amount_collected ELSE 0 END), 1)
         ELSE NULL END                              AS weighted_avg_dso,
    -- Compliance posture
    COUNT(DISTINCT CASE WHEN ca.status = 'OPEN' AND ca.severity = 'CRITICAL'
                        THEN ca.id END)             AS open_critical_alerts,
    COUNT(DISTINCT CASE WHEN ca.status = 'OPEN' AND ca.severity = 'HIGH'
                        THEN ca.id END)             AS open_high_alerts,
    COUNT(DISTINCT CASE WHEN ca.status = 'OPEN' AND ca.severity = 'WARNING'
                        THEN ca.id END)             AS open_warning_alerts,
    -- Customer risk concentration
    SUM(CASE WHEN c.blacklisted = 1 THEN 1 ELSE 0 END) AS blacklisted_customers,
    SUM(CASE WHEN c.risk_score >= 70 THEN 1 ELSE 0 END) AS high_risk_customers
FROM branch b
JOIN country co ON co.id = b.country_id
LEFT JOIN project_manager pm ON pm.branch_id = b.id
LEFT JOIN project p          ON p.branch_id  = b.id
LEFT JOIN customer c         ON c.branch_id  = b.id
LEFT JOIN purchase_order po  ON po.project_id = p.id
LEFT JOIN activity a         ON a.po_id      = po.id
LEFT JOIN invoice inv        ON inv.activity_id = a.id
LEFT JOIN collection col     ON col.invoice_id = inv.id
LEFT JOIN compliance_alert ca ON ca.branch_id  = b.id
GROUP BY b.id, b.name, b.code, co.name, co.region;
GO


-- ════════════════════════════════════════════════════════════
-- 7. (OPTIONAL) ETL AUDIT LAYER — only if Excel ingestion is in scope
-- ════════════════════════════════════════════════════════════
-- Comment this section out if your project doesn't include
-- bulk Excel uploads from country branches.

CREATE TABLE upload_batch (
    id                  UNIQUEIDENTIFIER    PRIMARY KEY DEFAULT NEWID(),
    file_name           NVARCHAR(255)       NOT NULL,
    file_size_bytes     BIGINT              NULL,
    source_system       NVARCHAR(60)        NULL,   -- 'Kenya_Excel', 'Tanzania_SAP', etc.
    branch_id           UNIQUEIDENTIFIER    NULL,
    uploaded_by         NVARCHAR(120)       NOT NULL,
    uploaded_at         DATETIMEOFFSET(7)   NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    total_rows          INT                 NOT NULL DEFAULT 0,
    valid_rows          INT                 NOT NULL DEFAULT 0,
    invalid_rows        INT                 NOT NULL DEFAULT 0,
    skipped_rows        INT                 NOT NULL DEFAULT 0,
    status              NVARCHAR(20)        NOT NULL DEFAULT 'PENDING',
    error_log           NVARCHAR(MAX)       NULL,
    processed_at        DATETIMEOFFSET(7)   NULL,
    CONSTRAINT chk_upload_status  CHECK (status IN ('PENDING','PROCESSING','COMPLETED','FAILED','PARTIAL')),
    CONSTRAINT fk_upload_branch   FOREIGN KEY (branch_id) REFERENCES branch(id)
);
GO

CREATE INDEX idx_upload_status ON upload_batch(status);
CREATE INDEX idx_upload_branch ON upload_batch(branch_id);
GO

CREATE TABLE column_mapping (
    id                  UNIQUEIDENTIFIER    PRIMARY KEY DEFAULT NEWID(),
    source_system       NVARCHAR(60)        NOT NULL,   -- which Excel template
    target_table        NVARCHAR(60)        NOT NULL,   -- which schema table
    source_column       NVARCHAR(120)       NOT NULL,   -- "Invoice No." / "رقم الفاتورة"
    target_column       NVARCHAR(60)        NOT NULL,   -- "invoice_number"
    data_type           NVARCHAR(40)        NOT NULL,   -- "DECIMAL(18,2)", "DATE", etc.
    is_required         BIT                 NOT NULL DEFAULT 0,
    transformation      NVARCHAR(MAX)       NULL,       -- optional SQL expression / regex
    is_active           BIT                 NOT NULL DEFAULT 1,
    created_at          DATETIMEOFFSET(7)   NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    CONSTRAINT uq_column_mapping UNIQUE (source_system, target_table, source_column)
);
GO


-- ════════════════════════════════════════════════════════════
-- END OF UPGRADE
-- ════════════════════════════════════════════════════════════
-- Validation queries (run after applying):
--   SELECT * FROM vw_revenue_funnel;
--   SELECT * FROM vw_aging_type_b_billing_delay ORDER BY billing_delay_days DESC;
--   SELECT * FROM vw_customer_payment_behavior  ORDER BY overdue_amount DESC;
--   SELECT * FROM vw_branch_performance         ORDER BY collection_rate_pct;
--   SELECT * FROM compliance_alert WHERE alert_code IN ('ACTIVITY_BEFORE_PO','INVOICE_BEFORE_DELIVERY');
-- ============================================================