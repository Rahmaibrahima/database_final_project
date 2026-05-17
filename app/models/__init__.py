"""Import all models so SQLAlchemy sees them on Base.metadata."""
from app.models.audit import AppUser, ColumnMapping, UploadBatch
from app.models.governance import AIInsight, AlertDefinition, ComplianceAlert
from app.models.lifecycle import Activity, Collection, Invoice, Project, PurchaseOrder
from app.models.reference import Branch, Country, Customer, ProductService, ProjectManager

__all__ = [
    "Country", "Branch", "ProjectManager", "Customer", "ProductService",
    "Project", "PurchaseOrder", "Activity", "Invoice", "Collection",
    "AlertDefinition", "ComplianceAlert", "AIInsight",
    "UploadBatch", "ColumnMapping", "AppUser",
]
