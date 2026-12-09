import streamlit as st
import pandas as pd
import logging
import io
import urllib.parse
from datetime import datetime
from PIL import Image

from config import supabase, DB_CONNECTED, load_activities
from utils import clean_phone_number, find_participant_by_phone
from services.attendance_service import AttendanceService

logger = logging.getLogger("community_hub.staff")

# ==========================================
# MAIN ENTRY POINT
# ==========================================
def show_staff_checkin():
    st.title("🏘️ Community Check-In Hub")
    
    role = st.session_state.get('user_role', 'Staff').upper()
    st.markdown(f"""
    <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 15px; border-radius: 10px; text-align: center; margin-bottom: 20px; font-weight: 600;">
        🔐 Logged in as: {role} | All scans are recorded under this session.
    </div>
    """, unsafe_allow_html=True)

    if not DB_CONNECTED:
        st.error("Database not connected.")
        return

    # ── Shared Context (Date, Activity, Session) ──
    c1, c2 = st.columns([1, 1])
    with c1:
        selected_date = st.date_input("📅 Date", value=datetime.now().date(), key="staff_date")
    with c2:
        acts = load_activities()
        act_names = [a['name'] for a in acts] if acts else ["Cardio Drumming"]
        activity = st.selectbox("🎯 Activity", act_names, key="staff_activity")

    act_config = next((a for a in acts if a['name'] == activity), None)
    
    session_labels = []
    if act_config:
        for i in range(1, 5):
            lbl = (act_config.get(f'session_{i}_label') or '').strip()
            if lbl: session_labels.append(lbl)
    if not session_labels: session_labels = ['Session 1']

    if len(session_labels) == 1:
        st.info(f"ℹ️ Only one session: {session_labels[0]}")
        s1, s2, s3, s4 = True, False, False, False
    else:
        choice = st.radio("🕐 Select Session", ["All Sessions"] + session_labels, horizontal=True, key="staff_session")
        flags = [(choice == "All Sessions") or (choice == lbl) for lbl in session_labels]
        flags = (flags + [False, False, False, False])[:4]
        s1, s2, s3, s4 = flags

    st.divider()

    # ── Mode Selector (Prevents Face ID from loading on Manual mode) ──
    mode = st.radio("Select Check-In Mode:", ["🎟️ Manual / QR Scan", "📸 Face Recognition"], horizontal=True, key="staff_mode")

    if mode == "🎟️ Manual / QR Scan":
        _render_manual_checkin(selected_date, activity, s1, s2, s3, s4)
    else:
        _render_face_checkin(selected_date, activity, s1, s2, s3, s4)

# ==========================================
# MANUAL / QR CHECK-IN
# ==========================================
def _render_manual_checkin(selected_date, activity, s1, s2, s3, s4):
    # State management for scanner
    if 'clear_scanner' not in st.session_state: st.session_state.clear_scanner = False
    if st.session_state.get('clear_scanner'):
        st.session_state['scanner_input_main'] = ""
        st.session_state.clear_scanner = False
    if 'processing_checkin' not in st.session_state: st.session_state.processing_checkin = False

    # ── QR / USB Scanner ──
    st.subheader("📱 Scan QR Code or Enter ID")
    st.caption("💡 Tip: If using a USB scanner, click the box below and scan.")
    
    scanned_input = st.text_input("Scan QR code or enter ID...", key="scanner_input_main", placeholder="e.g., 2026080316562190", label_visibility="collapsed")

    if scanned_input and len(scanned_input.strip()) > 5 and not st.session_state.processing_checkin:
        input_text = scanned_input.strip()
        extracted_pid = input_text
        
        if 'pid=' in input_text or input_text.startswith('http'):
            try:
                parsed_url = urllib.parse.urlparse(input_text)
                query_params = urllib.parse.parse_qs(parsed_url.query)
                extracted_pid = query_params.get('pid', [None])[0] or input_text
            except Exception: pass

        st.session_state.processing_checkin = True
        success, message, _ = AttendanceService.process_checkin(extracted_pid, selected_date, activity, s1, s2, s3, s4, checkin_method="qr_scan")
        
        if success:
            st.success(message)
            st.session_state.clear_scanner = True
            st.rerun()
        else:
            st.error(message)
        st.session_state.processing_checkin = False

    st.divider()

    # ── Phone Search ──
    st.subheader("📱 Quick Check-In by Phone")
    phone_input = st.text_input("Enter 8-digit mobile number", placeholder="e.g., 91234567", key="checkin_phone")

    if phone_input and len(clean_phone_number(phone_input)) >= 8:
        resident = find_participant_by_phone(clean_phone_number(phone_input))
        if resident:
            st.markdown(f"""
            <div style="background: #e8f5e9; border: 2px solid #4CAF50; padding: 15px; border-radius: 10px; margin: 10px 0; color: #1a1a1a;">
                <h3 style="margin:0;">✅ {resident['name']}</h3>
                <p style="margin:5px 0 0 0; color:#666;">ID: {resident['id'][:12]}... | Block: {resident.get('block_no', 'N/A')}</p>
            </div>
            """, unsafe_allow_html=True)
            if st.button("Confirm Check-In", type="primary", key=f"phone_{resident['id']}", use_container_width=True):
                success, message, _ = AttendanceService.process_checkin(resident['id'], selected_date, activity, s1, s2, s3, s4, checkin_method="manual")
                if success: st.rerun()
                else: st.error(message)
        else:
            st.warning("❓ Phone not found.")

    st.divider()

    # ── Name List ──
    st.subheader("🔍 Find by Name")
    
    # Fetch participants directly from DB
    try:
        active_participants = supabase.table('participants').select("*").eq('active', True).execute().data
    except:
        active_participants = []

    # Get today's attendees for sorting
    try:
        att_data = supabase.table('attendance').select('participant_id').eq('source', activity).eq('date', str(selected_date)).execute().data
        attendees_today = {rec['participant_id'] for rec in att_data}
    except: 
        attendees_today = set()

    # Default sort: regulars first, then alphabetically
    active_participants.sort(key=lambda p: (p['id'] not in attendees_today, p['name'].lower()))

    name_search = st.text_input("Type name to search...", key="checkin_name_search")
    
    import math
    
    if name_search:
        # If searching, filter the list and disable pagination
        filtered_participants = [p for p in active_participants if name_search.lower() in p['name'].lower()]
        paginated_participants = filtered_participants
        total_pages = 1
        current_page = 0
    else:
        # If not searching, enable pagination
        items_per_page = 30
        total_pages = math.ceil(len(active_participants) / items_per_page)
        if total_pages == 0: total_pages = 1
        
        # Initialize page state
        if 'staff_page' not in st.session_state:
            st.session_state.staff_page = 0
            
        # Ensure page doesn't exceed total pages (e.g. if someone deactivates a participant)
        if st.session_state.staff_page >= total_pages:
            st.session_state.staff_page = total_pages - 1
            
        current_page = st.session_state.staff_page
        start_idx = current_page * items_per_page
        end_idx = start_idx + items_per_page
        paginated_participants = active_participants[start_idx:end_idx]

    st.caption(f"Showing {len(paginated_participants)} participant(s)")
    
    if paginated_participants:
        cols = st.columns(3)
        for i, p in enumerate(paginated_participants):
            with cols[i % 3]:
                # Quick check if they are already in
                try:
                    rec = supabase.table('attendance').select("*").eq('participant_id', p['id']).eq('date', str(selected_date)).eq('source', activity).execute().data
                    is_in = bool(rec)
                except: 
                    is_in = False
                
                badge = "⭐ Regular" if p['id'] in attendees_today else "🆕 New"
                
                st.markdown(f"""
                <div style="background: #f8f9fa; border: 1px solid #ddd; border-radius: 8px; padding: 10px; margin-bottom: 5px; text-align: center;">
                    <div style="font-weight: bold; color: #1a1a1a;">{p['name']}</div>
                    <div style="font-size: 12px; color: #666;">{badge}</div>
                </div>
                """, unsafe_allow_html=True)
                
                if is_in:
                    st.button("✅ Checked In", key=f"btn_{p['id']}", disabled=True, use_container_width=True)
                else:
                    if st.button("Check In", key=f"btn_{p['id']}", type="primary", use_container_width=True):
                        success, message, _ = AttendanceService.process_checkin(p['id'], selected_date, activity, s1, s2, s3, s4, checkin_method="manual")
                        if success: 
                            st.rerun()
                        else: 
                            st.error(message)

        # ── Pagination Controls ──
        if not name_search and total_pages > 1:
            st.divider()
            c1, c2, c3 = st.columns([1, 2, 1])
            with c1:
                if st.button("⬅️ Previous", use_container_width=True, disabled=(current_page == 0)):
                    st.session_state.staff_page -= 1
                    st.rerun()
            with c2:
                st.markdown(f"<div style='text-align: center; padding-top: 10px; font-weight: bold;'>Page {current_page + 1} of {total_pages}</div>", unsafe_allow_html=True)
            with c3:
                if st.button("Next ➡️", use_container_width=True, disabled=(current_page >= total_pages - 1)):
                    st.session_state.staff_page += 1
                    st.rerun()

# ==========================================
# FACE RECOGNITION CHECK-IN
# ==========================================
def _render_face_checkin(selected_date, activity, s1, s2, s3, s4):
    # Lazy import — loads ML libraries ONLY when this function is called
    from services.face_service import get_face_service
    face_service = get_face_service()

    if not face_service.is_available():
        st.error("⚠️ Face recognition is not available on this server.")
        return

    enrolled_count = face_service.get_enrolled_count()
    if enrolled_count == 0:
        st.warning("⚠️ No faces enrolled yet. Please enroll residents first in the Face Enrollment page.")
        return

    st.success(f"✅ **{enrolled_count}** residents enrolled for face recognition")
    
    st.subheader("📷 Upload or Take Photo")
    uploaded_file = st.file_uploader("Choose a group photo", type=["jpg", "jpeg", "png"], key="face_upload")
    use_camera = st.checkbox("📸 Use device camera instead", key="face_use_camera")
    camera_photo = st.camera_input("Take a photo now", key="face_camera") if use_camera else None

    image_bytes = None
    if camera_photo: image_bytes = camera_photo.getvalue()
    elif uploaded_file: image_bytes = uploaded_file.getvalue()

    if image_bytes:
        st.image(Image.open(io.BytesIO(image_bytes)), caption="📷 Selected Photo", use_column_width=True)

    detect_clicked = st.button("🔍 Detect & Check In Residents", type="primary", use_container_width=True)

    if detect_clicked:
        st.session_state['face_results'] = None
        st.session_state['face_annotated_bytes'] = None
        st.session_state['face_checked_in'] = False

    if image_bytes and detect_clicked:
        with st.spinner("🔍 Analyzing photo and matching faces..."):
            face_locations, face_encodings, rgb_img = face_service.detect_faces(image_bytes)

            if not face_encodings:
                st.error("❌ No faces detected in the photo. Please try again with a clearer image.")
                return

            matches = face_service.identify_faces(face_encodings)
            annotated_bytes = _draw_annotations(rgb_img, face_locations, matches)

            st.session_state['face_results'] = {
                'matches': matches,
                'recognized_count': sum(1 for m in matches if m is not None),
            }
            st.session_state['face_annotated_bytes'] = annotated_bytes

    results_state = st.session_state.get('face_results')
    if results_state:
        st.subheader("📋 Recognition Results")
        
        annotated_bytes = st.session_state.get('face_annotated_bytes')
        if annotated_bytes:
            st.image(annotated_bytes, caption="📸 Annotated Photo (Green = Recognized, Red = Unknown)", use_column_width=True)

        # 🔥 Build an interactive DataFrame
        data = []
        for match in results_state['matches']:
            if match:
                data.append({
                    "Select": True,  # Default to checked
                    "id": match["id"],
                    "status": "✅ Recognized",
                    "name": match["name"],
                    "confidence": f"{match['confidence']:.0%}"
                })
            else:
                data.append({
                    "Select": False, # Unknown faces cannot be checked
                    "id": None,
                    "status": "❌ Unknown",
                    "name": "Not recognized",
                    "confidence": "-"
                })
                
        df = pd.DataFrame(data)
        
        # 🔥 Render the interactive table
        st.write("**Review the matches below.** Uncheck anyone who was incorrectly matched:")
        edited_df = st.data_editor(
            df,
            column_config={
                "Select": st.column_config.CheckboxColumn("Check In?", default=True, width="small"),
                "id": None, # Hide the raw ID
                "status": st.column_config.TextColumn("Status", disabled=True, width="small"),
                "name": st.column_config.TextColumn("Name", disabled=True),
                "confidence": st.column_config.TextColumn("Confidence", disabled=True, width="small"),
            },
            hide_index=True,
            use_container_width=True,
            key="face_editor"
        )

        recognized_count = results_state['recognized_count']
        already_done = st.session_state.get('face_checked_in', False)

        if recognized_count > 0:
            if not already_done:
                # Filter only the rows the user left checked
                selected_rows = edited_df[edited_df["Select"] == True]
                
                if len(selected_rows) > 0:
                    if st.button(f"✅ Check In {len(selected_rows)} Selected Resident(s)", type="primary", use_container_width=True):
                        with st.spinner("Processing check-ins..."):
                            matches_to_check = [{"id": row["id"], "name": row["name"]} for _, row in selected_rows.iterrows() if row["id"]]
                            # Get the results back
                            successes, errors = _batch_checkin(matches_to_check, activity, selected_date, s1, s2, s3, s4)
                            
                            # Save results to session state so they survive the rerun
                            st.session_state['face_checkin_results'] = {
                                'successes': successes,
                                'errors': errors
                            }
                        st.session_state['face_checked_in'] = True
                        st.rerun()
                else:
                    st.warning("⚠️ You have unchecked all residents. No one will be checked in.")
            else:
                # 🔥 Display the saved results after the rerun
                if st.session_state.get('face_checkin_results'):
                    res = st.session_state['face_checkin_results']
                    if res['successes'] > 0:
                        st.success(f"✅ Successfully checked in {res['successes']} resident(s)!")
                    if res['errors']:
                        st.error("⚠️ Some residents could not be checked in:")
                        for err in res['errors']:
                            st.write(f"- {err}")
                            
                st.info("✅ Check-in process complete. Take a new photo to continue.")

        # Results Table
        rows = []
        for match in results_state['matches']:
            if match: rows.append({"status": "✅ Recognized", "name": match["name"], "confidence": f"{match['confidence']:.0%}"})
            else: rows.append({"status": "❌ Unknown", "name": "Not recognized", "confidence": "-"})
        if rows: st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

        recognized_count = results_state['recognized_count']
        already_done = st.session_state.get('face_checked_in', False)

        if recognized_count > 0:
            if not already_done:
                if st.button("✅ Check In All Recognized Residents", type="primary", use_container_width=True):
                    with st.spinner("Processing check-ins..."):
                        _batch_checkin(results_state['matches'], activity, selected_date, s1, s2, s3, s4)
                    st.session_state['face_checked_in'] = True
                    st.rerun()
            else:
                st.success("✅ Check-in complete for all recognized residents.")

    st.divider()
    
    # Stats
    st.subheader("📊 Today's Face Recognition Stats")
    stats = _get_face_stats(selected_date.strftime("%Y-%m-%d"), activity, enrolled_count)
    c1, c2, c3 = st.columns(3)
    c1.metric("👤 Face Check-Ins", stats['face_today'])
    c2.metric("📋 Total Check-Ins", stats['total_today'])
    c3.metric("📸 Enrolled Faces", stats['enrolled'])

def _draw_annotations(rgb_img, face_locations, matches):
    if rgb_img is None: return None
    try:
        import cv2, numpy as np
        img = rgb_img.copy()
        for location, match in zip(face_locations, matches):
            top, right, bottom, left = location
            color = (0, 255, 0) if match else (0, 0, 255)
            label = f"{match['name']} ({match['confidence']:.0%})" if match else "Unknown"
            
            cv2.rectangle(img, (left, top), (right, bottom), color, 2)
            cv2.rectangle(img, (left, bottom - 25), (right, bottom), color, -1)
            cv2.putText(img, label, (left + 6, bottom - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
        ok, buf = cv2.imencode('.jpg', cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
        return buf.tobytes() if ok else None
    except Exception as e:
        logger.warning(f"Annotation error: {e}")
        return None

def _batch_checkin(matches, activity, selected_date, s1, s2, s3, s4):
    checked_in = 0
    errors = []
    for match in matches:
        if not match: continue
        try:
            success, message, _ = AttendanceService.process_checkin(
                pid=match["id"], date=selected_date, activity=activity, 
                s1=s1, s2=s2, s3=s3, s4=s4, checkin_method="face_recognition"
            )
            if success: 
                checked_in += 1
            else: 
                errors.append(f"{match['name']}: {message}")
        except Exception as e:
            errors.append(f"{match['name']}: {e}")
            
    return checked_in, errors

    if checked_in > 0: st.success(f"✅ Successfully checked in {checked_in} resident(s)!")
    if errors:
        st.warning("⚠️ Some residents could not be checked in:")
        for err in errors: st.caption(f"• {err}")

@st.cache_data(ttl=60, show_spinner=False)
def _get_face_stats(today_str, activity, enrolled_count):
    if not DB_CONNECTED: return {'face_today': 0, 'total_today': 0, 'enrolled': enrolled_count}
    try:
        face_checkins = supabase.table("attendance").select("*", count="exact").eq("date", today_str).eq("checkin_method", "face_recognition").execute()
        total_face = face_checkins.count if face_checkins else 0
    except: total_face = 0
    try:
        total_checkins = supabase.table("attendance").select("*", count="exact").eq("date", today_str).eq("source", activity).execute()
        total_count = total_checkins.count if total_checkins else 0
    except: total_count = 0
    return {'face_today': total_face, 'total_today': total_count, 'enrolled': enrolled_count}