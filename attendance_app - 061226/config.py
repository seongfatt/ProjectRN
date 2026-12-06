"""
config.py — Optimized for Attendance App
"""
import os
import streamlit as st
import logging
import time
import hmac
import hashlib
import base64
from supabase import create_client
from datetime import timezone, timedelta, datetime

logger = logging.getLogger("community_hub.config")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

def get_secret(key, default=None):
    env_value = os.environ.get(key)
    if env_value is not None:
        return env_value
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return default

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_KEY = get_secret("SUPABASE_KEY")
ADMIN_PASSWORD = get_secret("ADMIN_PASSWORD", "admin123")
CHECKER_PASSWORD = get_secret("CHECKER_PASSWORD", "checker123")
CHAIRMAN_PASSWORD = get_secret("CHAIRMAN_PASSWORD", "chairman123")
APP_URL = get_secret("APP_URL", "https://woodlands-community-hub.onrender.com")
SESSION_SECRET = get_secret("SESSION_SECRET", "woodlands-hub-dev-secret-change-me")

supabase = None
DB_CONNECTED = False

if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
        DB_CONNECTED = True
    except Exception as e:
        logger.error(f"Supabase client creation failed: {e}")

# ========== TIMEZONE ==========
SGT = timezone(timedelta(hours=8))
def now_sgt():
    return datetime.now(SGT)

# ========== PERSISTENT LOGIN ==========
def make_session_token(role: str, ttl_hours: int = 12) -> str:
    payload = f"{role}|{int(time.time()) + ttl_hours * 3600}"
    sig = hmac.new(SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(f"{payload}|{sig}".encode()).decode()

def read_session_token(token: str):
    if not token:
        return None
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        role, exp, sig = raw.split("|")
        expected = hmac.new(SESSION_SECRET.encode(), f"{role}|{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(sig, expected) or int(exp) < int(time.time()):
            return None
        return role
    except Exception:
        return None

# ========== CACHE ==========
def refresh_data():
    try:
        st.cache_data.clear()
        st.cache_resource.clear()
    except Exception:
        pass

DEFAULT_ACTIVITIES = [
    {"id": 1, "name": "Cardio Drumming", "session_1_label": "Session 1 (7PM-8PM)", "session_2_label": "Session 2 (8PM-9PM)", "active": True},
]

@st.cache_data(ttl=300, show_spinner=False)
def load_activities():
    if not DB_CONNECTED or supabase is None:
        return DEFAULT_ACTIVITIES
    try:
        r = supabase.table("activities").select("*").eq("active", True).order("id").execute()
        return r.data if r.data else DEFAULT_ACTIVITIES
    except Exception as e:
        logger.warning(f"load_activities failed: {e}")
        return DEFAULT_ACTIVITIES