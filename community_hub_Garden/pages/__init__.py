# pages/__init__.py
# This file makes the 'pages' directory a Python package.
# We ONLY import the modules that are still part of the Garden app.

from .dashboard import show_dashboard
from .garden import show_garden
from .residents import show_residents
from .reports import show_reports
from .manage import show_manage
from .meeting import show_meeting
from .settings import show_settings