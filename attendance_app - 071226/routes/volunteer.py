import streamlit as st
import urllib.parse
from datetime import datetime, timezone, timedelta
from config import supabase, DB_CONNECTED, load_activities, APP_URL
from utils import clean_phone_number, find_participant_by_phone, mask_phone
from services.attendance_service import AttendanceService
from services.registration_service import RegistrationService
from utils.qr_scanner_auto import qr_scanner_auto, is_qr_scanner_auto_ready

SGT = timezone(timedelta(hours=8))

def validate_volunteer_token(token):
    if not DB_CONNECTED or not token: return False, "Database not connected"
    try:
        r = supabase.table('volunteer_tokens').select("*").eq('token', token).eq('active', True).execute()
        if not r.data: return False, "Invalid or revoked link"
        record = r.data[0]
        
        expires_str = record['expires_at'].replace('Z', '+00:00')
        expires = datetime.fromisoformat(expires_str)
        if expires.tzinfo is None: expires = expires.replace(tzinfo=timezone.utc)
        
        if datetime.now(timezone.utc) > expires: 
            return False, "This volunteer link has expired"
            
        supabase.table('volunteer_tokens').update({
            "usage_count": record.get('usage_count', 0) + 1,
            "last_used": datetime.now(timezone.utc).isoformat()
        }).eq('token', token).execute()
        return True, "Valid"
    except Exception as e:
        return False, f"Validation error: {e}"

def route_volunteer(mode, params):
    token = params.get("tk")
    if not token:
        st.error("❌ Invalid link. No token provided.")
        st.stop()
        
    is_valid, msg = validate_volunteer_token(token)
    if not is_valid:
        st.error(f"❌ {msg}")
        st.stop()

    st.title("🤝 Volunteer Portal")
    st.caption("Fast & Easy Check-In System")
    st.divider()

    # Step 1 & 2: Activity and Session Selection
    acts = load_activities()
    act_names = [a['name'] for a in acts] if acts else ["Cardio Drumming"]
    activity = st.selectbox("📅 Select Activity", act_names, key="vol_act")
    
    act_config = next((a for a in acts if a['name'] == activity), None)
    session_labels = []
    if act_config:
        for i in range(1, 5):
            lbl = (act_config.get(f'session_{i}_label') or '').strip()
            if lbl: session_labels.append(lbl)
    if not session_labels: session_labels = ['Session 1']

    if len(session_labels) == 1:
        st.info(f"ℹ️ This activity has only one session: {session_labels[0]}")
        s1, s2, s3, s4 = True, False, False, False
    else:
        session_choice = st.radio("⏰ Select Session(s):", ["All Sessions"] + session_labels, horizontal=True, key="vol_sess")
        flags = [(session_choice == "All Sessions") or (session_choice == lbl) for lbl in session_labels]
        flags = (flags + [False, False, False, False])[:4]
        s1, s2, s3, s4 = flags

    selected_date = st.date_input("Date", value=datetime.now().date(), key="vol_date")
    st.divider()

    # Step 3: Method
    method = st.radio("📱 Choose Check-In Method", ["📸 Real-Time QR Scanner", "⌨️ Phone / Name Search", "📝 Register New Resident"], key="vol_method")

    if method == "📸 Real-Time QR Scanner":
        if not is_qr_scanner_auto_ready():
            st.error("⚠️ QR Scanner component not found.")
        else:
            scan_result = qr_scanner_auto(height=500, key="vol_qr_scanner")
            if scan_result and isinstance(scan_result, dict):
                raw_value = str(scan_result.get("value", "")).strip()
                scan_ts = int(scan_result.get("ts", 0))
                
                # Simple debounce
                if 'last_scan_ts' not in st.session_state: st.session_state.last_scan_ts = 0
                if raw_value and scan_ts > st.session_state.last_scan_ts:
                    st.session_state.last_scan_ts = scan_ts
                    
                    pid = raw_value
                    if 'pid=' in raw_value:
                        try:
                            parsed = urllib.parse.urlparse(raw_value)
                            pid = urllib.parse.parse_qs(parsed.query).get('pid', [None])[0] or raw_value
                        except: pass
                    
                    if pid:
                        success, message, resident = AttendanceService.process_checkin(pid, selected_date, activity, s1, s2, s3, s4, checkin_method="qr_volunteer")
                        if success:
                            st.success(f"✅ {resident['name']} checked in!")
                            st.rerun()
                        else:
                            st.info(message)

    elif method == "⌨️ Phone / Name Search":
        phone = st.text_input("Enter 8-digit mobile number", placeholder="e.g., 91234567", key="vol_phone")
        if phone and len(clean_phone_number(phone)) >= 8:
            resident = find_participant_by_phone(clean_phone_number(phone))
            if resident:
                st.success(f"✅ Found: {resident['name']}")
                if st.button("Confirm Check-In", type="primary", use_container_width=True):
                    success, message, _ = AttendanceService.process_checkin(resident['id'], selected_date, activity, s1, s2, s3, s4, checkin_method="manual_volunteer")
                    if success: st.rerun()
                    else: st.error(message)
            else:
                st.warning("❓ Phone not found. Try searching by name.")
                
        st.markdown("---")
        st.markdown("**Search by Name:**")
        p_name = st.text_input("Type name...", key="vol_name_search")
        if p_name:
            participants = supabase.table('participants').select("*").eq('active', True).ilike('name', f'%{p_name}%').limit(10).execute().data
            for p in participants:
                c1, c2 = st.columns([3, 1])
                with c1: st.write(f"**{p['name']}**")
                with c2:
                    if st.button("Check In", key=f"btn_{p['id']}"):
                        success, message, _ = AttendanceService.process_checkin(p['id'], selected_date, activity, s1, s2, s3, s4, checkin_method="manual_volunteer")
                        if success: st.rerun()
                        else: st.error(message)

    elif method == "📝 Register New Resident":
        name = st.text_input("Full Name *", key="vol_reg_name")
        contact = st.text_input("Contact Number", key="vol_reg_contact")
        no_phone = st.checkbox("👴 No mobile phone", key="vol_reg_nophone")
        block_no = st.text_input("Block No. (Optional)", key="vol_reg_block")
        
        if st.button("Register & Check In", type="primary", use_container_width=True):
            if not name.strip() or (not no_phone and not contact.strip()):
                st.error("Name and Contact are required.")
            else:
                success, msg, new_id = RegistrationService.register_resident(
                    name=name, contact=contact, no_phone=no_phone, member_type="Resident", block_no=block_no
                )
                if success:
                    AttendanceService.process_checkin(new_id, selected_date, activity, s1, s2, s3, s4, checkin_method="manual_volunteer")
                    st.success("✅ Registered & Checked In!")
                    st.rerun()
                else:
                    st.error(msg)