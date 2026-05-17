"""Python enum mirrors of the PostgreSQL ENUM types.

Names + values match schema.sql exactly so SQLAlchemy can map them.
"""
import enum


class ProjectStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    ON_HOLD = "ON_HOLD"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class POStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class ActivityStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    CANCELLED = "CANCELLED"


class InvoiceStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ISSUED = "ISSUED"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    PAID = "PAID"
    OVERDUE = "OVERDUE"
    DISPUTED = "DISPUTED"
    WRITTEN_OFF = "WRITTEN_OFF"


class CollectionStatus(str, enum.Enum):
    PENDING = "PENDING"
    CLEARED = "CLEARED"
    BOUNCED = "BOUNCED"
    REVERSED = "REVERSED"


class PaymentMethod(str, enum.Enum):
    BANK_TRANSFER = "BANK_TRANSFER"
    CHEQUE = "CHEQUE"
    CASH = "CASH"
    CREDIT_CARD = "CREDIT_CARD"
    ONLINE = "ONLINE"


class AlertSeverity(str, enum.Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    SUPPRESSED = "SUPPRESSED"


class EntityType(str, enum.Enum):
    PROJECT = "PROJECT"
    PURCHASE_ORDER = "PURCHASE_ORDER"
    INVOICE = "INVOICE"
    COLLECTION = "COLLECTION"
    CUSTOMER = "CUSTOMER"
    ACTIVITY = "ACTIVITY"


class InsightType(str, enum.Enum):
    REVENUE_RISK = "REVENUE_RISK"
    CHURN_RISK = "CHURN_RISK"
    PAYMENT_PATTERN = "PAYMENT_PATTERN"
    ANOMALY = "ANOMALY"
    FORECAST = "FORECAST"
    RECOMMENDATION = "RECOMMENDATION"


class InsightStatus(str, enum.Enum):
    NEW = "NEW"
    REVIEWED = "REVIEWED"
    ACTIONED = "ACTIONED"
    DISMISSED = "DISMISSED"


class Priority(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ProductType(str, enum.Enum):
    PRODUCT = "PRODUCT"
    SERVICE = "SERVICE"
    SUBSCRIPTION = "SUBSCRIPTION"
    MAINTENANCE = "MAINTENANCE"


class UploadStatus(str, enum.Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    PM = "PM"
    VIEWER = "VIEWER"
