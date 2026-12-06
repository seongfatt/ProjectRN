# services/__init__.py
"""Services module — Business logic layer"""

from .attendance_service import AttendanceService
from .registration_service import RegistrationService
# AnalyticsService intentionally removed — not used in attendance app
# FaceService is imported lazily via `from services.face_service import get_face_service`