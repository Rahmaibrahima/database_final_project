"""Smoke tests — verify modules import without DB connectivity."""
import pytest


def test_config_loads():
    from app.core.config import settings

    assert settings.APP_NAME
    assert settings.DATABASE_URL.startswith("postgresql")


def test_models_register_on_base():
    from app.db.session import Base
    from app.models import (  # noqa: F401
        Activity, AIInsight, AlertDefinition, AppUser, Branch, Collection,
        ColumnMapping, ComplianceAlert, Country, Customer, Invoice,
        ProductService, Project, ProjectManager, PurchaseOrder, UploadBatch,
    )

    table_names = {t.name for t in Base.metadata.tables.values()}
    expected = {
        "country", "branch", "project_manager", "customer", "product_service",
        "project", "purchase_order", "activity", "invoice", "collection",
        "alert_definition", "compliance_alert", "ai_insight",
        "upload_batch", "column_mapping", "app_user",
    }
    missing = expected - table_names
    assert not missing, f"Missing tables: {missing}"


def test_enum_values_match_schema():
    """Python enum values must match the SQL ENUM type definitions."""
    from pathlib import Path
    from app.models.enums import (
        ActivityStatus, AlertSeverity, AlertStatus, CollectionStatus,
        EntityType, InsightStatus, InsightType, InvoiceStatus,
        PaymentMethod, POStatus, Priority, ProductType, ProjectStatus,
        UploadStatus,
    )

    schema = (Path(__file__).resolve().parents[1] / "app" / "db" / "schema.sql").read_text()

    checks = {
        "project_status_enum":  ProjectStatus,
        "po_status_enum":       POStatus,
        "activity_status_enum": ActivityStatus,
        "invoice_status_enum":  InvoiceStatus,
        "collection_status_enum": CollectionStatus,
        "payment_method_enum":  PaymentMethod,
        "alert_severity_enum":  AlertSeverity,
        "alert_status_enum":    AlertStatus,
        "entity_type_enum":     EntityType,
        "insight_type_enum":    InsightType,
        "insight_status_enum":  InsightStatus,
        "priority_enum":        Priority,
        "product_type_enum":    ProductType,
        "upload_status_enum":   UploadStatus,
    }
    for sql_name, py_enum in checks.items():
        for value in py_enum:
            assert f"'{value.value}'" in schema, (
                f"{py_enum.__name__}.{value.name} not in schema {sql_name}"
            )


def test_etl_mapping_resolves():
    from app.services.etl.mapping import resolve_mapping

    mapping, unmapped = resolve_mapping(
        "invoice",
        ["Invoice No.", "Invoice Date", "Due Date", "Total Amount", "Customer Code", "Random Garbage"],
    )
    assert mapping["Invoice No."] == "invoice_number"
    assert mapping["Invoice Date"] == "invoice_date"
    assert mapping["Due Date"] == "due_date"
    assert mapping["Total Amount"] == "total_amount"
    assert mapping["Customer Code"] == "customer_code"
    assert "Random Garbage" in unmapped


def test_data_cleaner():
    from decimal import Decimal
    from app.services.etl.cleaner import clean_date, clean_numeric, clean_string

    assert clean_numeric("$1,234.56") == Decimal("1234.56")
    assert clean_numeric("(500)") == Decimal("-500")
    assert clean_numeric("  ") is None
    assert clean_string("  Hello  ") == "Hello"
    assert clean_string("") is None
    assert clean_date("2024-01-15") is not None
    assert clean_date("garbage") is None


def test_llm_factory_returns_mock_when_unset(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    # Reset cached singleton
    from app.services.ai import llm
    llm._provider = None
    provider = llm.get_llm()
    assert provider.__class__.__name__ == "MockProvider"
    assert "MOCK" in provider.complete("test", "test")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
