# utils/__init__.py
"""Utils module — exports helper functions for Rooftop Garden"""

# Import garden and resident management functions from utils.py
from .utils import (
    mask_phone,                    # PDPA compliance - mask phone numbers
    load_participants,             # Load resident data
    load_plots,                    # Load garden plot data
    get_plot,                      # Get specific plot info
    update_plot,                   # Update plot status
    get_user_plot,                 # Get user's plot
    get_user_plots,                # Get all user's plots
    get_occupied_count,            # Count occupied plots
    clean_phone_number,            # Clean phone input
    find_participant_by_phone,     # Find resident by phone
    find_participant_by_id,        # Find resident by ID
    log_action,                    # Audit trail logging
)

# Also export refresh_data from config for convenience
from config import refresh_data