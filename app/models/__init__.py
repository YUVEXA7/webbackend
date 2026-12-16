"""SQLAlchemy models for all application tables.

Importing this package registers every table on ``Base.metadata`` so Alembic
can compare migrations against the complete model set.
"""

from app.models.audit import AuditLog
from app.models.contact import ContactSubmission
from app.models.course import Course, Module
from app.models.enrollment import Enrollment, ModuleProgress
from app.models.payment import Order, Payment, PaymentEvent, Refund
from app.models.profile import Profile

__all__ = [
    "AuditLog",
    "ContactSubmission",
    "Course",
    "Enrollment",
    "Module",
    "ModuleProgress",
    "Order",
    "Payment",
    "PaymentEvent",
    "Profile",
    "Refund",
]
