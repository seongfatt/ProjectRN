import streamlit as st
import time
import urllib.parse
import base64
import os
import re
import json
from datetime import datetime, timezone, timedelta
from PIL import Image
import io

from config import supabase, DB_CONNECTED, load_activities, APP_URL
from utils import (
    verify_token, clean_phone_number, find_participant_by_phone, 
    validate_checkin_time
)
from services.attendance_service import AttendanceService
# Note: RegistrationService is lazy-loaded inside the self-registration function

SGT = timezone(timedelta(hours=8))

def _now_sgt():
    return datetime.now(SGT)

def _get_logo_base64(logo_path="logo.png"):
    try:
        if os.path.exists(logo_path):
            with open(logo_path, "rb") as f:
                data = f.read()
            ext = os.path.splitext(logo_path)[1].lower().replace(".", "")
            if ext == "svg": ext = "svg+xml"
            return f"data:image/{ext};base64,{base64.b64encode(data).decode()}"
    except Exception: pass
    return "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjAiIGhlaWdodD0iNjAiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PHJlY3Qgd2lkdGg9IjYwIiBoZWlnaHQ9IjYwIiBmaWxsPSIjNjY3ZWVhIiByeD0iMTAiLz48dGV4dCB4PSI1MCUiIHk9IjUwJSIgZG9taW5hbnQtYmFzZWxpbmU9Im1pZGRsZSIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZmlsbD0id2hpdGUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxNCIgZm9udC13ZWlnaHQ9ImJvbGQiPldaNjwvdGV4dD48L3N2Zz4="

# ==========================================
# MAIN ROUTER
# ==========================================
def route_self_checkin(mode, params):
    """Handles all public-facing token and self-service routes."""
    if mode == "auto":
        _handle_auto_checkin(params)
    elif mode == "checkin":
        _handle_legacy_checkin(params)
    elif mode == "rsvp":
        _handle_rsvp(params)
    else:
        _handle_resident_qr(params)

# ==========================================
# 1. AUTO CHECK-IN (QR Link from WhatsApp)
# ==========================================
def _handle_auto_checkin(params):
    pid = params.get("pid")
    date_str = params.get("date", _now_sgt().strftime("%Y%m%d"))
    token = params.get("tk")
    act = params.get("act", "Cardio Drumming")
    session_param = params.get("session", "both")

    if not verify_token(pid, date_str, token):
        st.title("Woodlands Zone 6 Community Hub")
        st.markdown("""
        <div style="background: #e3f2fd; border-left: 5px solid #2196f3; padding: 20px; border-radius: 8px; margin: 20px 0;">
            <h3 style="margin-top:0; color: #0d47a1;">Hello!</h3>
            <p style="font-size: 18px; color: #1a1a1a;">Please present this QR code to the <strong>Volunteer at the entrance</strong> to check in.</p>
            <p style="color: #666;">Self check-in from home is not allowed to ensure accurate attendance.</p>
        </div>""", unsafe_allow_html=True)
        st.stop()

    formatted_date = datetime.strptime(date_str, "%Y%m%d").strftime("%Y-%m-%d")
    s1 = session_param in ['1', 'both']
    s2 = session_param in ['2', 'both']
    s3, s4 = False, False # Auto-checkin defaults to max 2 sessions

    success, message, resident = AttendanceService.process_checkin(
        pid=pid, date=formatted_date, activity=act, s1=s1, s2=s2, s3=s3, s4=s4, checkin_method="qr_link"
    )

    if success:
        st.title(f"{act}")
        st.success(f"Welcome {resident['name']}!")
        st.info(f"Attendance confirmed for {formatted_date}")
        if s1 and s2: st.markdown("### Both sessions auto-registered!")
        elif s1: st.markdown("### Session 1 confirmed!")
        elif s2: st.markdown("### Session 2 confirmed!")
        st.caption("Thank you for joining! See you at Woodlands Zone 6!")
    else:
        st.warning(message)
    st.stop()

# ==========================================
# 2. LEGACY CHECK-IN (Checkbox Form)
# ==========================================
def _handle_legacy_checkin(params):
    pid = params.get("pid")
    date_str = params.get("date", _now_sgt().strftime("%Y%m%d"))
    token = params.get("tk")
    act = params.get("act", "Cardio Drumming")

    if not verify_token(pid, date_str, token):
        st.error("Invalid or expired link.")
        st.stop()

    res = supabase.table('participants').select("*").eq('id', pid).execute()
    if not res.data:
        st.error("Participant not found")
        st.stop()
    p = res.data[0]

    st.title(f"{act}")
    st.markdown(f"<h2 style='text-align:center;color:#0066CC;'>Hello {p['name']}!</h2>", unsafe_allow_html=True)
    st.subheader(f"{datetime.strptime(date_str, '%Y%m%d').strftime('%d %B %Y')}")
    st.divider()

    acts = load_activities()
    act_data = next((a for a in acts if a['name'] == act), None)
    s1_label = act_data.get('session_1_label', 'Session 1') if act_data else "Session 1"
    s2_label = act_data.get('session_2_label', 'Session 2') if act_data else "Session 2"

    s1 = st.checkbox(f"{s1_label}", key="s1_mobile")
    s2 = st.checkbox(f"{s2_label}", key="s2_mobile")

    if st.button("CONFIRM MY ATTENDANCE", type="primary", use_container_width=True):
        if not s1 and not s2:
            st.warning("Please select at least one session")
        else:
            success, message, _ = AttendanceService.process_checkin(
                pid=pid, date=date_str, activity=act, s1=s1, s2=s2, s3=False, s4=False, checkin_method="legacy_link"
            )
            if success:
                st.success("Thank You!")
                st.info("Attendance confirmed!")
            else:
                st.error(message)
    st.stop()

# ==========================================
# 3. PUBLIC RSVP (Session Link)
# ==========================================
def _handle_rsvp(params):
    token = params.get("tk")
    if not token:
        st.error("❌ Invalid RSVP link.")
        st.stop()

    try:
        sess = supabase.table('sessions').select("*").eq('rsvp_link_token', token).single().execute().data
    except:
        sess = None
        
    if not sess:
        st.error("❌ Session not found or link is invalid.")
        st.stop()

    # Check lock/expiry
    is_locked = sess.get('status') in ['closed', 'cancelled']
    try:
        date_str = sess.get('session_date')
        time_str = sess.get('session_time', '23:59')
        start_time_str = time_str.split('-')[0].strip()
        try: start_time = datetime.strptime(start_time_str, "%I:%M %p").time()
        except: start_time = datetime.strptime(start_time_str, "%H:%M").time()
        
        session_dt = datetime.combine(datetime.strptime(date_str, "%Y-%m-%d").date(), start_time).replace(tzinfo=SGT)
        if _now_sgt() > session_dt + timedelta(hours=2): is_locked = True
    except: pass

    if is_locked:
        st.markdown("""<div style="background: #ffebee; border-left: 4px solid #f44336; padding: 20px; border-radius: 8px; text-align: center;">
            <h3>⏰ Session Closed / Expired</h3><p>This session has already ended or been closed by the admin.</p></div>""", unsafe_allow_html=True)
        st.stop()

    st.title(f"📅 {sess['activity_name']}")
    st.markdown(f"<h3 style='text-align:center;'>{sess['session_date']}</h3>", unsafe_allow_html=True)
    st.markdown(f"<h4 style='text-align:center;color:#888;'>{sess['session_time']}</h4>", unsafe_allow_html=True)
    st.divider()

    st.subheader("📱 Please confirm your attendance")
    rsvp_phone = st.text_input("Enter 8-digit mobile number", placeholder="e.g., 91234567", key="rsvp_phone")

    if rsvp_phone and len(clean_phone_number(rsvp_phone)) >= 8:
        clean_phone = clean_phone_number(rsvp_phone)
        resident = find_participant_by_phone(clean_phone)

        if resident:
            st.success(f"✅ Welcome back, {resident['name']}!")
            with st.form("rsvp_form_found"):
                response = st.radio("Will you be attending?", ["👍 Attending", "👎 Not Attending", "⏳ Maybe"], horizontal=True)
                
                acts = load_activities()
                act_config = next((a for a in acts if a['name'] == sess['activity_name']), None)
                s1_label = act_config.get('session_1_label', 'Session 1') if act_config else 'Session 1'
                s2_label = act_config.get('session_2_label', 'Session 2') if act_config else 'Session 2'
                has_s2 = bool(s2_label and s2_label.strip())
                
                s1_attend, s2_attend = True, False
                if has_s2:
                    session_choice = st.radio("Which session(s)?", ["Both", s1_label, s2_label], horizontal=True)
                    s1_attend = session_choice in ["Both", s1_label]
                    s2_attend = session_choice in ["Both", s2_label]

                if st.form_submit_button("Confirm RSVP", type="primary", use_container_width=True):
                    import uuid
                    resp_map = {"👍 Attending": "attending", "👎 Not Attending": "not_attending", "⏳ Maybe": "maybe"}
                    existing = supabase.table('session_rsvp').select("*").eq('session_id', sess['id']).eq('name', resident['name']).execute().data
                    
                    data = {
                        "response": resp_map[response], "checked_in": False, 
                        "session_1": s1_attend, "session_2": s2_attend, 
                        "phone": clean_phone, "updated_at": _now_sgt().isoformat()
                    }
                    if existing:
                        supabase.table('session_rsvp').update(data).eq('id', existing[0]['id']).execute()
                    else:
                        data.update({"id": str(uuid.uuid4()), "session_id": sess['id'], "name": resident['name'], "is_walk_in": False, "created_at": _now_sgt().isoformat()})
                        supabase.table('session_rsvp').insert(data).execute()
                        
                    st.success(f"✅ RSVP updated: {response}")
                    st.balloons()
        else:
            st.warning("❓ Phone number not found. Please enter your details to RSVP.")
            with st.form("rsvp_form_new"):
                new_name = st.text_input("Your Name *", placeholder="e.g., Tan Ah Kow")
                response = st.radio("Will you be attending?", ["👍 Attending", "👎 Not Attending", "⏳ Maybe"], horizontal=True)
                
                if st.form_submit_button("Submit RSVP", type="primary", use_container_width=True):
                    if not new_name.strip(): st.error("Name is required")
                    else:
                        import uuid
                        resp_map = {"👍 Attending": "attending", "👎 Not Attending": "not_attending", "⏳ Maybe": "maybe"}
                        supabase.table('session_rsvp').insert({
                            "id": str(uuid.uuid4()), "session_id": sess['id'], "name": new_name.strip().upper(), 
                            "phone": clean_phone, "response": resp_map[response], "checked_in": False, 
                            "is_walk_in": True, "session_1": True, "session_2": False, "created_at": _now_sgt().isoformat()
                        }).execute()
                        st.success(f"✅ RSVP submitted: {response}")
                        st.balloons()
    else:
        st.info("📱 Enter your 8-digit mobile number to continue.")
        st.divider()
        with st.expander("👴 I do not have a mobile phone"):
            with st.form("no_phone_rsvp_form"):
                np_name = st.text_input("Full Name", placeholder="e.g., TAN AH KOW")
                response = st.radio("Will you be attending?", ["👍 Attending", "👎 Not Attending", "⏳ Maybe"], horizontal=True)
                if st.form_submit_button("Submit RSVP", type="primary", use_container_width=True):
                    if not np_name.strip(): st.error("Name is required")
                    else:
                        import uuid
                        resp_map = {"👍 Attending": "attending", "👎 Not Attending": "not_attending", "⏳ Maybe": "maybe"}
                        existing = supabase.table('session_rsvp').select("*").eq('session_id', sess['id']).eq('name', np_name.strip().upper()).execute().data
                        rsvp_data = {
                            "session_id": sess['id'], "name": np_name.strip().upper(), "phone": "NO_PHONE", 
                            "response": resp_map[response], "checked_in": False, "is_walk_in": False, 
                            "session_1": True, "session_2": False, "updated_at": _now_sgt().isoformat()
                        }
                        if existing:
                            supabase.table('session_rsvp').update(rsvp_data).eq('id', existing[0]['id']).execute()
                        else:
                            rsvp_data.update({"id": str(uuid.uuid4()), "created_at": _now_sgt().isoformat()})
                            supabase.table('session_rsvp').insert(rsvp_data).execute()
                        st.success(f"✅ RSVP submitted: {response}")
                        st.balloons()
    st.stop()

# ==========================================
# 4. RESIDENT QR (Self-Service & TV Mode)
# ==========================================
def _handle_resident_qr(params):
    # TV Mode Check
    tv_param = params.get("tv")
    if tv_param and str(tv_param).lower() not in ("0", "false", "no", ""):
        _render_tv_display(params)
        st.stop()

    st.markdown("<h2 style='text-align:center;'>📱 Your QR Code</h2>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:#666;'>Enter your 8-digit mobile number to view your personal QR code.</p>", unsafe_allow_html=True)

    # Flash message for newly registered users
    if st.session_state.get('self_reg_flash'):
        flash = st.session_state.pop('self_reg_flash')
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,#d4edda,#a5d6a7); border-left:6px solid #28a745; border-radius:14px; padding:22px; margin:10px 0 20px 0; text-align:center;">
            <div style="font-size:44px; line-height:1;">🎉</div>
            <div style="font-size:24px; font-weight:800; color:#1b5e20; margin-top:10px;">Welcome, {flash['name']}!</div>
            <div style="font-size:15px; color:#2e7d32; margin-top:8px;">You're now registered. Your QR code is ready below 👇</div>
        </div>
        """, unsafe_allow_html=True)

    default_phone = params.get("phone", "").strip()
    phone_input = st.text_input("Enter your 8-digit mobile number", value=default_phone, placeholder="e.g., 91234567", key="resident_phone_input", label_visibility="collapsed")

    if phone_input:
        cleaned = clean_phone_number(phone_input)
        if len(cleaned) >= 8:
            with st.spinner("🔍 Looking up your record..."):
                resident = find_participant_by_phone(cleaned)
            
            if resident:
                st.success("✅ Found your QR code!")
                _render_live_sessions(resident)
                _display_resident_qr_card(resident)
                
                full_link = f"{APP_URL}/resident_qr?phone={cleaned}"
                st.markdown(f"<div style='padding:12px; border-radius:8px; margin-top:16px; text-align:center; font-size:14px; border:1px solid #444;'><strong style='color: #ffffff;'>Your Personal Link</strong><br><code style='font-size:13px; color:#4a6cf7;'>{full_link}</code></div>", unsafe_allow_html=True)
            else:
                _render_self_registration(cleaned)
        else:
            st.warning("⚠️ Please enter a valid 8-digit mobile number.")
    else:
        st.info("👉 Enter your phone number above to get your QR code.")

# ── Sub-components for Resident QR ──

def _parse_time_from_label(label):
    if not label: return None, None
    text = label.upper().replace("–", "-").replace("—", "-").replace("~", "-")
    text = re.sub(r'\s+TO\s+', '-', text)
    tok = r'(?:\d{1,2}:\d{2}\s*(?:AM|PM)?|\d{1,2}\s*(?:AM|PM))'
    m = re.search(rf'({tok})\s*-\s*({tok})', text)
    if not m: return None, None
    
    def _parse_single(s):
        s = s.strip()
        for fmt in ("%I:%M %p", "%I %p", "%H:%M"):
            try: return datetime.strptime(s, fmt).time()
            except ValueError: pass
        return None
    
    start, end = _parse_single(m.group(1)), _parse_single(m.group(2))
    if start and end:
        if ('AM' not in m.group(1) and 'PM' not in m.group(1)) and ('PM' in m.group(2) and start.hour < 12):
            start = start.replace(hour=start.hour + 12)
    return start, end

def _in_window(now, start, end):
    if start <= end: return start <= now <= end
    return now >= start or now <= end

def _render_live_sessions(resident):
    now_sgt = _now_sgt()
    now_t = now_sgt.time()
    weekday = now_sgt.isoweekday() # 1=Mon ... 7=Sun
    
    try: acts = load_activities() or []
    except: acts = []
    
    live, upcoming = [], []
    for act in acts:
        if act.get('active') is False: continue
        
        # Availability filter
        mode = (act.get('availability_mode') or 'always').lower()
        if mode == 'hidden': continue
        if mode == 'days':
            days_raw = act.get('available_days')
            days = []
            if isinstance(days_raw, list): days = [int(x) for x in days_raw]
            elif isinstance(days_raw, str):
                try: days = [int(x) for x in json.loads(days_raw)]
                except: pass
            if weekday not in days: continue

        live_idx, live_lbl, live_start, live_end = None, None, None, None
        for i in range(1, 5):
            lbl = (act.get(f'session_{i}_label') or '').strip()
            if not lbl: continue
            
            start_str = act.get(f'session_{i}_start_time')
            end_str = act.get(f'session_{i}_end_time')
            s_t, e_t = None, None
            
            if start_str and end_str:
                try:
                    s_t = datetime.strptime(str(start_str)[:5], "%H:%M").time()
                    e_t = datetime.strptime(str(end_str)[:5], "%H:%M").time()
                except: pass
            if not s_t: s_t, e_t = _parse_time_from_label(lbl)
            
            if s_t and e_t and _in_window(now_t, s_t, e_t):
                live_idx, live_lbl, live_start, live_end = i, lbl, s_t, e_t
                break
                
        if live_idx:
            flags = [False, False, False, False]
            flags[live_idx - 1] = True
            live.append({'name': act['name'], 'session_label': live_lbl, 'start': live_start, 'end': live_end, 'flags': flags})

    if not live:
        st.markdown("""<div style="background:#f5f5f5; border-left:6px solid #9e9e9e; border-radius:12px; padding:22px; margin:10px 0 22px 0; text-align:center; color:#424242;">
            <div style="font-size:38px; line-height:1;">📅</div>
            <div style="font-size:22px; font-weight:700; margin-top:8px;">No events happening right now</div>
            <div style="font-size:16px; color:#616161; margin-top:8px;">Please show your QR code to the volunteer below.</div>
        </div>""", unsafe_allow_html=True)
        return

    # Check-in UI
    for activity in live:
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,#e8f5e9,#c8e6c9); border-left:6px solid #28a745; border-radius:14px; padding:24px; margin:10px 0 14px 0; text-align:center;">
            <div style="display:inline-block; background:#28a745; color:white; font-size:14px; font-weight:700; padding:5px 14px; border-radius:20px;">🟢 HAPPENING NOW</div>
            <div style="font-size:26px; font-weight:800; color:#1a1a1a; margin-top:14px;">{activity['name']}</div>
            <div style="font-size:18px; color:#2e7d32; margin-top:8px; font-weight:700;">{activity['session_label']}</div>
        </div>
        """, unsafe_allow_html=True)

        # Check if already checked in
        try:
            rec = supabase.table('attendance').select("*").eq('participant_id', resident['id']).eq('date', now_sgt.strftime('%Y-%m-%d')).eq('source', activity['name']).execute().data
            already = False
            if rec:
                r = rec[0]
                already = all(r.get(f'session_{i+1}', False) for i, f in enumerate(activity['flags']) if f)
        except: already = False

        if already:
            st.success("✅ You are already checked in for this session.")
        else:
            if st.button("✅ CHECK IN NOW", key=f"self_btn_{activity['name']}", type="primary", use_container_width=True):
                with st.spinner("Checking you in..."):
                    success, message, _ = AttendanceService.process_checkin(
                        resident['id'], now_sgt.date(), activity['name'], 
                        *activity['flags'], checkin_method="self_kiosk"
                    )
                if success:
                    st.success("✅ Checked in successfully!")
                    time.sleep(1.5)
                    st.rerun()
                else:
                    st.error(message)

def _render_self_registration(phone_clean):
    from services.registration_service import RegistrationService # Lazy import
    
    st.markdown(f"""<div style="background:linear-gradient(135deg,#e3f2fd,#bbdefb); border-left:6px solid #2196f3; border-radius:14px; padding:24px; margin:10px 0 20px 0; text-align:center;">
        <div style="font-size:42px; line-height:1;">👋</div>
        <div style="font-size:24px; font-weight:800; color:#0d47a1; margin-top:10px;">We don't know you yet</div>
        <div style="font-size:16px; color:#1565c0; margin-top:8px;">📞 Phone: <b>{phone_clean}</b></div>
        <div style="font-size:15px; color:#1976d2; margin-top:12px;">New here? Register in 10 seconds 👇</div>
    </div>""", unsafe_allow_html=True)

    if "self_reg_version" not in st.session_state: st.session_state.self_reg_version = 0
    v = st.session_state.self_reg_version

    name = st.text_input("Your Full Name *", placeholder="e.g., AHMAD BIN ISMAIL", key=f"self_reg_name_{v}")
    block_consent = st.checkbox("🏢 I agree to share my block information (Optional)", key=f"self_reg_block_consent_{v}")
    block_no = st.text_input("Block No.", placeholder="e.g., 622, 624A", key=f"self_reg_block_{v}").strip().upper() if block_consent else ""
    indemnity = st.checkbox("📝 I have signed the indemnity form (Optional)", value=False, key=f"self_reg_indemnity_{v}")

    if st.button("✅ REGISTER ME", type="primary", use_container_width=True, key=f"self_reg_submit_{v}"):
        if not name.strip():
            st.error("❌ Please enter your full name.")
            return
            
        success, message, new_id = RegistrationService.register_resident(
            name=name.strip().upper(), contact=phone_clean, no_phone=False, indemnity=indemnity, member_type="Resident", block_no=block_no
        )
        
        if success:
            try: supabase.table('participants').update({'self_registered': True}).eq('id', new_id).execute()
            except: pass
            
            st.session_state['self_reg_flash'] = {'name': name.strip().upper(), 'phone': phone_clean}
            st.session_state.self_reg_version += 1
            st.cache_data.clear()
            st.rerun()
        else:
            st.error(f"❌ Registration failed: {message}")

def _render_tv_display(params):
    target_url = params.get("url") or f"{APP_URL}/resident_qr"
    title_text = params.get("title") or "📱 Scan to Get Your QR Code"
    
    qr_api_url = f"https://api.qrserver.com/v1/create-qr-code/?size=1000x1000&margin=10&ecc=M&data={urllib.parse.quote(str(target_url))}"

    st.markdown("""<style>.block-container { max-width: 100% !important; padding: 0 !important; } body { overflow-x: hidden; }</style>""", unsafe_allow_html=True)
    
    st.markdown(f"""
    <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:100vh;padding:4vmin 3vmin;gap:3.5vmin;text-align:center;background:radial-gradient(ellipse at top,#1e3a8a 0%,#0f172a 60%,#020617 100%);color:white;font-family:'Segoe UI',sans-serif;overflow:hidden;">
        <div style="font-size:clamp(24px,4.5vmin,60px);font-weight:800;letter-spacing:0.05em;color:#ffffff;text-shadow:0 0 30px rgba(96,165,250,0.5);">{title_text}</div>
        <div style="background:white;padding:3vmin;border-radius:3vmin;box-shadow:0 30px 80px rgba(0,0,0,0.6), 0 0 100px rgba(96,165,250,0.3);">
            <img src="{qr_api_url}" alt="QR Code" style="display:block;width:clamp(240px,55vmin,600px);height:clamp(240px,55vmin,600px);image-rendering:pixelated;" />
        </div>
        <div style="font-size:clamp(16px,2.3vmin,30px);line-height:1.9;color:#cbd5e1;max-width:80vw;font-weight:500;">
            <strong style="color:#60a5fa;font-weight:700;">1.</strong> Open your phone camera 📷<br>
            <strong style="color:#60a5fa;font-weight:700;">2.</strong> Point it at the QR code<br>
            <strong style="color:#60a5fa;font-weight:700;">3.</strong> Tap the link that pops up<br>
            <strong style="color:#60a5fa;font-weight:700;">4.</strong> Enter your 8-digit phone number
        </div>
        <div style="font-size:clamp(10px,1.2vmin,14px);color:#64748b;letter-spacing:0.5em;text-transform:uppercase;font-weight:600;margin-top:1vmin;">Woodlands Zone 6 Community Hub</div>
    </div>
    """, unsafe_allow_html=True)

def _display_resident_qr_card(resident):
    resident_id = str(resident.get('id', 'UNKNOWN')).strip()
    resident_name = str(resident.get('name', 'Unknown')).strip()
    resident_block = str(resident.get('block_no', 'N/A')).strip()
    logo_src = _get_logo_base64()
    
    qr_api_url = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(resident_id)}"
    try:
        import requests
        res = requests.get(qr_api_url)
        qr_src = f"data:image/png;base64,{base64.b64encode(res.content).decode()}" if res.status_code == 200 else qr_api_url
    except: qr_src = qr_api_url

    clean_phone = clean_phone_number(resident.get("contact"))
    wa_phone = f"65{clean_phone}" if clean_phone else ""
    wa_text = urllib.parse.quote(f"Here is my QR code for Woodlands Zone 6: {APP_URL}/?mode=resident_qr&phone={clean_phone}")
    whatsapp_link = f"https://wa.me/{wa_phone}?text={wa_text}" if wa_phone else "#"

    card_html = f"""
    <!DOCTYPE html><html><head><meta charset="UTF-8">
    <script src="https://cdnjs.cloudflare.com/ajax/libs/html-to-image/1.11.11/html-to-image.min.js"></script>
    <style>
        body {{ margin:0; padding:20px; font-family:'Segoe UI',sans-serif; background:transparent; display:flex; flex-direction:column; justify-content:center; align-items:center; min-height:100vh; }}
        .badge {{ width:340px; background:#ffffff; border-radius:16px; overflow:hidden; box-shadow:0 10px 30px rgba(0,0,0,0.3); border:1px solid #e0e0e0; text-align:center; color:#1a1a1a; }}
        .badge-header {{ background:linear-gradient(135deg,#4a6cf7,#3b5bdb); color:white; padding:20px 15px; display:flex; flex-direction:column; align-items:center; gap:8px; }}
        .badge-header img {{ width:50px; height:50px; object-fit:contain; background:white; border-radius:50%; padding:5px; }}
        .badge-header h2 {{ margin:0; font-size:18px; font-weight:700; letter-spacing:1px; }}
        .badge-header p {{ margin:0; font-size:10px; text-transform:uppercase; letter-spacing:2px; opacity:0.8; }}
        .badge-body {{ padding:20px; }}
        .resident-name {{ font-size:24px; font-weight:bold; margin:0 0 5px 0; color:#1a1a1a; word-break:break-word; }}
        .resident-block {{ font-size:16px; color:#666; margin:0 0 15px 0; font-weight:500; }}
        .qr-container {{ display:inline-block; padding:10px; border:2px dashed #4a6cf7; border-radius:12px; background:#fff; margin-bottom:10px; }}
        .qr-container img {{ width:180px; height:180px; display:block; }}
        .scan-hint {{ font-size:11px; color:#888; text-transform:uppercase; letter-spacing:1px; margin:0 0 15px 0; }}
        .id-box {{ background:#f8f9fa; padding:10px; border-radius:8px; font-family:'Courier New',monospace; font-size:16px; font-weight:bold; color:#333; letter-spacing:1px; border:1px solid #eee; }}
        .badge-footer {{ background:#f8f9fa; padding:12px; border-top:1px solid #eee; font-size:11px; color:#4a6cf7; font-weight:bold; text-transform:uppercase; letter-spacing:1px; }}
        .actions {{ margin-top:20px; display:flex; gap:15px; justify-content:center; width:100%; }}
        .btn {{ background:#4a6cf7; color:white; border:none; padding:12px 24px; border-radius:8px; font-size:15px; cursor:pointer; font-weight:bold; transition:0.2s; }}
        .btn:hover {{ background:#3b5bdb; }}
        .btn-outline {{ background:transparent; color:#4a6cf7; border:2px solid #4a6cf7; }}
        @media print {{ body {{ margin:0; padding:0; background:white; }} .badge {{ box-shadow:none; border:1px solid #ccc; width:100%; max-width:350px; margin:0 auto; }} .actions {{ display:none !important; }} }}
    </style></head><body>
        <div class="badge" id="badge">
            <div class="badge-header"><img src="{logo_src}"><h2>WOODLANDS ZONE 6</h2><p>Community Hub</p></div>
            <div class="badge-body">
                <h1 class="resident-name">{resident_name}</h1>
                <p class="resident-block">Block: {resident_block}</p>
                <div class="qr-container"><img src="{qr_src}" id="qr-img"></div>
                <p class="scan-hint">Scan at Kiosk</p>
                <div class="id-box">ID: {resident_id}</div>
            </div>
            <div class="badge-footer">COMMUNITY ACTIVITIES</div>
        </div>
        <div class="actions">
            <button class="btn" onclick="downloadCard()">📥 Download PNG</button>
            <button class="btn btn-outline" onclick="window.print()">🖨️ Print Badge</button>
        </div>
        <script>
            function downloadCard() {{
                htmlToImage.toPng(document.getElementById('badge'), {{ quality:1.0, pixelRatio:2, backgroundColor:'#ffffff' }})
                .then(function(dataUrl) {{
                    const link = document.createElement('a'); link.download = 'Badge_{resident_name.replace(" ", "_")}.png'; link.href = dataUrl; link.click();
                }}).catch(function(error) {{ alert('Could not download image.'); }});
            }}
        </script>
    </body></html>
    """
    from streamlit.components.v1 import html
    html(card_html, height=780, scrolling=True)

    st.markdown(f"<div style='text-align:center; margin-top:10px;'><a href='{whatsapp_link}' target='_blank' style='background:#128C7E; color:white; padding:12px 24px; text-decoration:none; border-radius:8px; font-weight:bold; display:inline-block; font-size:16px;'>📲 Share via WhatsApp</a></div>", unsafe_allow_html=True)