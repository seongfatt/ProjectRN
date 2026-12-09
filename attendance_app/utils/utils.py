import streamlit as st
import hashlib
import hmac
import base64
import logging
import threading
from datetime import datetime, timedelta
from config import supabase, DB_CONNECTED, SGT

logger = logging.getLogger("community_hub.utils")

# ============================================
# TOKEN GENERATION (needed by self_checkin.py)
# ============================================

def _token_secret():
    import os
    env_secret = os.environ.get("TOKEN_SECRET")
    if env_secret:
        return env_secret
    try:
        from config import SUPABASE_KEY
        if SUPABASE_KEY:
            return SUPABASE_KEY
    except Exception:
        pass
    logger.warning("TOKEN_SECRET not set — using insecure fallback.")
    return "community-hub-insecure-fallback"

def generate_token(pid, date_str):
    msg = f"{pid}|{date_str}".encode("utf-8")
    secret = _token_secret().encode("utf-8")
    digest = hmac.new(secret, msg, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")

def verify_token(pid, date_str, token):
    if not token:
        return False
    expected = generate_token(pid, date_str)
    return hmac.compare_digest(expected, str(token))

# ============================================
# GENERAL HELPERS
# ============================================

def mask_phone(phone):
    if not phone: return "N/A"
    p = str(phone).strip().replace(" ", "").replace("-", "")
    if len(p) >= 8: return "••••••" + p[-2:]
    return p

def clean_phone_number(phone):
    if not phone: return ""
    p = str(phone).strip().replace(" ", "").replace("-", "").replace("+", "")
    if p.startswith("65") and len(p) == 10:
        p = p[2:]
    return p

def find_participant_by_phone(phone):
    if not DB_CONNECTED: return None
    clean = clean_phone_number(phone)
    if len(clean) < 4: return None
    try:
        res = supabase.table('participants').select("*").eq('contact', clean).execute()
        if res.data: return res.data[0]
        res2 = supabase.table('participants').select("*").ilike('contact', f'%{clean[-4:]}%').execute()
        for p in res2.data:
            if clean_phone_number(p.get('contact', '')) == clean:
                return p
    except Exception as e:
        logger.warning(f"find_participant_by_phone failed: {e}")
    return None

def find_participant_by_id(pid):
    if not DB_CONNECTED or not pid: return None
    pid_clean = str(pid).strip()
    try:
        res = supabase.table('participants').select("*").eq('id', pid_clean).execute()
        if res.data: return res.data[0]
        res2 = supabase.table('participants').select("*").ilike('id', pid_clean).execute()
        for p in res2.data:
            if str(p.get('id', '')).strip() == pid_clean:
                return p
    except Exception as e:
        logger.warning(f"find_participant_by_id failed: {e}")
    return None

# ============================================
# TIME VALIDATION
# ============================================

def _parse_time_string(time_str):
    if not time_str: return None
    time_str = str(time_str).strip()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p"):
        try: return datetime.strptime(time_str, fmt).time()
        except ValueError: continue
    return None

@st.cache_data(ttl=120, show_spinner=False)
def _get_activity_config(activity_name):
    if not DB_CONNECTED: return None
    try:
        r = supabase.table('activities').select("*").eq('name', activity_name).single().execute()
        return r.data
    except Exception:
        return None

def validate_checkin_time(activity_name, session_number=1, checkin_date=None):
    if not DB_CONNECTED: return True, "OK"
    try:
        activity = _get_activity_config(activity_name)
        if not activity or not activity.get('enable_time_validation', False):
            return True, "OK"
        
        n = int(session_number) if str(session_number).isdigit() else 1
        start_str = activity.get(f'session_{n}_start_time')
        end_str = activity.get(f'session_{n}_end_time')
        session_label = activity.get(f'session_{n}_label') or f'Session {n}'
        
        if not start_str or not end_str: return True, "OK"
        start_time, end_time = _parse_time_string(start_str), _parse_time_string(end_str)
        if not start_time or not end_time: return True, "OK"

        now = datetime.now(SGT)
        
        # 🔥 FIX: If a check-in date is provided and it's not today, bypass time validation
        if checkin_date:
            target_date = checkin_date.date() if isinstance(checkin_date, datetime) else checkin_date
            if isinstance(target_date, str):
                try:
                    target_date = datetime.strptime(target_date[:10], "%Y-%m-%d").date()
                except Exception:
                    target_date = now.date()
            
            if target_date != now.date():
                return True, "OK" # Allow backdating/future dating without time limits

        # 🔥 FIX: Corrected variable name from start_dt to start_datetime
        start_datetime = datetime.combine(now.date(), start_time).replace(tzinfo=SGT)
        end_dt = datetime.combine(now.date(), end_time).replace(tzinfo=SGT)
        
        if end_dt < start_datetime: 
            end_dt += timedelta(days=1)

        if now < start_datetime:
            return False, f"Check-in for {session_label} opens at {start_time.strftime('%I:%M %p')}."
        elif now > end_dt:
            return False, f"Check-in for {session_label} closed at {end_time.strftime('%I:%M %p')}."
        return True, "OK"
    except Exception as e:
        logger.warning(f"Time validation error: {e}")
        return True, "OK"

# ============================================
# SESSION ATTENDANCE SYNC
# ============================================

def _record_session_attendance(pid, name, activity, formatted_date, role):
    try:
        sess_records = supabase.table('sessions').select("id, status").eq('activity_name', activity).eq('session_date', formatted_date).execute().data
        if not sess_records: return
        open_sessions = [s for s in sess_records if s.get('status') != 'closed']
        if not open_sessions: return

        session_ids = [s['id'] for s in open_sessions]
        existing = supabase.table('session_attendance').select("id, session_id").eq('participant_id', pid).in_('session_id', session_ids).execute()
        existing_map = {row['session_id']: row['id'] for row in (existing.data or [])}
        now_iso = datetime.now(SGT).isoformat()

        for sess in open_sessions:
            sid = sess['id']
            if sid in existing_map:
                supabase.table('session_attendance').update({"status": "checked_in", "marked_at": now_iso}).eq('id', existing_map[sid]).execute()
            else:
                supabase.table('session_attendance').insert({
                    "session_id": sid, "participant_id": pid, "name": name,
                    "status": "checked_in", "marked_at": now_iso, "marked_by": role
                }).execute()
    except Exception as e:
        logger.warning(f"session_attendance sync skipped: {e}")

def sync_session_attendance_async(pid, name, activity, formatted_date, role="system"):
    if not DB_CONNECTED: return
    threading.Thread(target=_record_session_attendance, args=(pid, name, activity, formatted_date, role), daemon=True).start()