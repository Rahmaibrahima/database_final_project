# Entity-Relationship Diagram

## Core Lifecycle

```
COUNTRY (1) ──< BRANCH (1) ──< PROJECT_MANAGER
                     │
                     ├──< CUSTOMER ──< PROJECT
                     │                    │
                     └──< PROJECT ────────┘
                              │
                              ├──< PURCHASE_ORDER (1) ──< ACTIVITY (1) ──< INVOICE (1) ──< COLLECTION
                              │
                              (Project ←── PM)
                              
PRODUCT_SERVICE (catalog) ──< ACTIVITY
```

## Governance & Intelligence

```
ALERT_DEFINITION ──< COMPLIANCE_ALERT >── (any entity: invoice, PO, customer, activity, project)
                              │
                              └── branch_id ──> BRANCH

AI_INSIGHT >── (any entity: customer, project, branch)
                              │
                              └── branch_id ──> BRANCH
```

## ETL Audit

```
UPLOAD_BATCH (one per Excel upload)
       │
       └── COLUMN_MAPPING (per-source-column rules — overrides built-in mappings)

APP_USER ──> BRANCH (optional scope)
```

---

## Mermaid Diagram

```mermaid
erDiagram
    COUNTRY ||--o{ BRANCH : has
    BRANCH ||--o{ PROJECT_MANAGER : employs
    BRANCH ||--o{ CUSTOMER : serves
    BRANCH ||--o{ PROJECT : owns
    CUSTOMER ||--o{ PROJECT : contracts
    PROJECT_MANAGER ||--o{ PROJECT : manages
    PROJECT ||--o{ PURCHASE_ORDER : has
    PURCHASE_ORDER ||--o{ ACTIVITY : authorizes
    PRODUCT_SERVICE ||--o{ ACTIVITY : delivers
    ACTIVITY ||--o{ INVOICE : bills
    CUSTOMER ||--o{ INVOICE : owes
    INVOICE ||--o{ COLLECTION : paid_by
    
    ALERT_DEFINITION ||--o{ COMPLIANCE_ALERT : triggers
    BRANCH ||--o{ COMPLIANCE_ALERT : scoped_to
    BRANCH ||--o{ AI_INSIGHT : scoped_to
    BRANCH ||--o{ APP_USER : scoped_to
    
    UPLOAD_BATCH ||--o{ COLUMN_MAPPING : uses

    COUNTRY {
        uuid id PK
        text iso_code
        text name
        text currency_code
        text region
    }
    BRANCH {
        uuid id PK
        uuid country_id FK
        text name
        text code
        text city
    }
    CUSTOMER {
        uuid id PK
        uuid branch_id FK
        text name
        text code
        numeric credit_limit
        numeric outstanding_balance
        numeric risk_score
        boolean blacklisted
    }
    PROJECT {
        uuid id PK
        uuid branch_id FK
        uuid customer_id FK
        uuid pm_id FK
        text code
        project_status_enum status
        numeric total_contracted_value
    }
    PURCHASE_ORDER {
        uuid id PK
        uuid project_id FK
        text po_number
        date po_date
        date validity_date
        numeric total_amount
        po_status_enum status
    }
    ACTIVITY {
        uuid id PK
        uuid po_id FK
        uuid product_service_id FK
        activity_status_enum status
        date actual_start
        date actual_end
        date activity_month_end "trigger-maintained"
        numeric actual_value
    }
    INVOICE {
        uuid id PK
        uuid activity_id FK
        uuid customer_id FK
        text invoice_number
        date invoice_date
        date due_date
        numeric total_amount
        numeric amount_paid "synced by trigger"
        numeric amount_outstanding "GENERATED"
        invoice_status_enum status
    }
    COLLECTION {
        uuid id PK
        uuid invoice_id FK
        date collection_date
        numeric amount_collected
        integer days_to_pay "set by trigger"
        collection_status_enum status
    }
    COMPLIANCE_ALERT {
        uuid id PK
        text entity_type
        uuid entity_id
        text alert_code
        alert_severity_enum severity
        alert_status_enum status
    }
    AI_INSIGHT {
        uuid id PK
        text entity_type
        uuid entity_id
        insight_type_enum insight_type
        numeric confidence_score
        priority_enum priority
    }
```

---

## Database Constraints Enforced

| Rule | Enforcement |
|---|---|
| Activity must not start before PO date | Trigger → CRITICAL alert |
| Invoice must not be issued before activity DONE/acceptance | Trigger → HIGH alert |
| Sum of activity values must not exceed PO total | Trigger → CRITICAL alert |
| Invoice `amount_paid` always reflects CLEARED collections | Trigger `trg_sync_invoice_paid` |
| Invoice `amount_outstanding` always correct | GENERATED STORED column |
| Collection `days_to_pay` calculated on insert | Trigger `trg_collection_days_to_pay` |
| Activity `activity_month_end` calculated on insert/update | Trigger `trg_activity_month_end` |
| All numeric amounts non-negative | CHECK constraint |
| All enums constrained at type level | Native ENUM types |
