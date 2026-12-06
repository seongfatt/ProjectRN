import streamlit as st
import pandas as pd
import uuid
import json
from datetime import datetime
from config import supabase, DB_CONNECTED, load_activities
from utils import clean_phone_number

def _parse_available_days(raw):
    """Helper to parse the JSON string or list of days from the DB."""
    if raw is None: return []
    if isinstance(raw, list): return [int(x) for x in raw if str(x).isdigit()]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list): return [int(x) for x in parsed if str(x).isdigit()]
        except: pass
    return []

def show_manage():
    st.header("🛠️ Manage System Data")
    st.caption("Edit residents, fix attendance mistakes, and manage sessions.")

    tab1, tab2, tab3, tab4 = st.tabs(["👤 Participants", "📊 Attendance Records", "📅 Events/Sessions", "⚙️ Activity Config"])

    # ==========================================
    # TAB 1: PARTICIPANTS
    # ==========================================
    with tab1:
        st.subheader("Edit / Remove Participant")
        search = st.text_input("Search by Name, ID, or Phone", key="m_p_search")
        
        if search:
            s = search.strip()
            clean_p = clean_phone_number(s)
            try:
                res_id = supabase.table('participants').select("*").eq('id', s).execute().data
                res_phone = supabase.table('participants').select("*").eq('contact', clean_p).execute().data if clean_p else []
                res_name = supabase.table('participants').select("*").ilike('name', f'%{s}%').limit(10).execute().data
                
                all_matches = {p['id']: p for p in res_id + res_phone + res_name}
                matches = list(all_matches.values())
            except Exception as e:
                st.error(f"Search error: {e}")
                matches = []

            if not matches:
                st.warning("No participants found.")
            
            for p in matches[:10]:
                with st.expander(f"{'🟢' if p.get('active') else '🔴'} {p['name']} | ID: {p['id']}"):
                    with st.form(f"edit_p_{p['id']}"):
                        new_name = st.text_input("Name", value=p.get('name', ''))
                        new_phone = st.text_input("Phone", value=p.get('contact', ''))
                        new_block = st.text_input("Block", value=p.get('block_no', ''))
                        new_active = st.checkbox("Active", value=p.get('active', True))
                        
                        c1, c2 = st.columns(2)
                        if c1.form_submit_button("💾 Save Changes", type="primary", use_container_width=True):
                            try:
                                supabase.table('participants').update({
                                    "name": new_name.strip().upper(),
                                    "contact": clean_phone_number(new_phone) if new_phone != 'NO_PHONE' else 'NO_PHONE',
                                    "block_no": new_block.strip().upper(),
                                    "active": new_active
                                }).eq('id', p['id']).execute()
                                st.success("Updated successfully!")
                                st.cache_data.clear()
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {e}")
                                
                        if c2.form_submit_button("🗑️ Delete Completely", type="secondary", use_container_width=True):
                            try:
                                supabase.table('participants').delete().eq('id', p['id']).execute()
                                st.success("Participant deleted.")
                                st.cache_data.clear()
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error deleting: {e}")

    # ==========================================
    # TAB 2: ATTENDANCE RECORDS
    # ==========================================
    with tab2:
        st.subheader("Manage Attendance")
        col1, col2 = st.columns(2)
        with col1:
            att_date = st.date_input("Select Date", value=datetime.now().date(), key="m_att_date")
        with col2:
            search_att = st.text_input("Filter by Name (Optional)", key="m_att_search")
            
        try:
            query = supabase.table('attendance').select("*").eq('date', str(att_date))
            if search_att:
                query = query.ilike('name', f'%{search_att}%')
            records = query.execute().data
            
            if not records:
                st.info("No records found for this date.")
            else:
                df = pd.DataFrame(records)
                cols = ['id', 'name', 'source', 'session_1', 'session_2', 'session_3', 'session_4', 'checkin_method']
                cols = [c for c in cols if c in df.columns]
                st.dataframe(df[cols], use_container_width=True, hide_index=True)
                
                st.divider()
                st.write("**Delete a record (correction):**")
                delete_id = st.selectbox("Select Record to Delete", df['id'].tolist(), format_func=lambda x: f"{df[df['id']==x]['name'].values[0]} - {df[df['id']==x]['source'].values[0]}")
                if st.button("🗑️ Delete Record", type="primary"):
                    supabase.table('attendance').delete().eq('id', delete_id).execute()
                    st.success("Record deleted.")
                    st.cache_data.clear()
                    st.rerun()
        except Exception as e:
            st.error(f"Error loading attendance: {e}")

    # ==========================================
    # TAB 3: EVENTS / SESSIONS
    # ==========================================
    with tab3:
        st.subheader("Create New Event Date")
        with st.form("create_session_m"):
            acts = load_activities()
            activity = st.selectbox("Activity", [a['name'] for a in acts] if acts else ["Cardio Drumming"])
            s_date = st.date_input("Session Date", value=datetime.now().date())
            s_time = st.text_input("Time", value="7:00 PM - 9:00 PM")
            
            if st.form_submit_button("Create Event", type="primary"):
                supabase.table("sessions").insert({
                    "id": str(uuid.uuid4()), 
                    "activity_name": activity,
                    "session_date": s_date.strftime("%Y-%m-%d"), 
                    "session_time": s_time,
                    "location": "Woodlands Zone 6", 
                    "status": "open",
                    "rsvp_link_token": str(uuid.uuid4())[:8],
                    "created_at": datetime.now().isoformat()
                }).execute()
                st.success("Event created!")
                st.cache_data.clear()
                st.rerun()

        st.divider()
        st.subheader("Edit / Delete Existing Events")
        try:
            sessions = supabase.table("sessions").select("*").order("session_date", desc=True).limit(50).execute().data
        except:
            sessions = []

        if not sessions:
            st.info("No events found.")
        else:
            sess_options = {f"{s['activity_name']} | {s['session_date']} ({s['status'].upper()})": s for s in sessions}
            selected_label = st.selectbox("Select an event to edit:", list(sess_options.keys()))
            
            if selected_label:
                sess = sess_options[selected_label]
                with st.form(f"edit_sess_{sess['id']}"):
                    e_act = st.text_input("Activity Name", value=sess.get('activity_name', ''))
                    try: parsed_date = datetime.strptime(sess['session_date'], "%Y-%m-%d").date()
                    except: parsed_date = datetime.now().date()
                        
                    e_date = st.date_input("Date", value=parsed_date)
                    e_time = st.text_input("Time", value=sess.get('session_time', ''))
                    e_status = st.selectbox("Status", ["open", "closed", "cancelled"], index=["open", "closed", "cancelled"].index(sess.get('status', 'open')))
                    
                    c1, c2 = st.columns(2)
                    if c1.form_submit_button("💾 Save Changes", type="primary", use_container_width=True):
                        supabase.table("sessions").update({
                            "activity_name": e_act, "session_date": e_date.strftime("%Y-%m-%d"),
                            "session_time": e_time, "status": e_status
                        }).eq('id', sess['id']).execute()
                        st.success("Event updated!")
                        st.cache_data.clear()
                        st.rerun()
                        
                    if c2.form_submit_button("🗑️ Delete Event", type="secondary", use_container_width=True):
                        supabase.table("sessions").delete().eq('id', sess['id']).execute()
                        st.success("Event deleted!")
                        st.cache_data.clear()
                        st.rerun()

        # ==========================================
    # TAB 4: ACTIVITY CONFIG
    # ==========================================
    with tab4:
        st.subheader("Configure Activity Sessions")
        st.caption("Set up session labels, times, and days for each activity.")
        
        acts = load_activities()
        if not acts:
            st.info("No activities found in the database.")
        else:
            act_names = [a['name'] for a in acts]
            selected_act_name = st.selectbox("Select Activity to Edit", act_names, key="edit_act_select")
            act_data = next((a for a in acts if a['name'] == selected_act_name), None)
            
            if act_data:
                # 🔥 FIX: Added act_data['id'] to the form and widget keys
                # This forces Streamlit to load a completely fresh form when you switch activities.
                form_key = f"edit_activity_form_{act_data['id']}"
                
                with st.form(form_key):
                    st.markdown(f"**Global Settings for {selected_act_name}**")
                    
                    # Global Settings
                    col1, col2 = st.columns(2)
                    is_active = col1.checkbox("Active (Shows in dropdowns)", value=act_data.get('active', True), key=f"act_{act_data['id']}")
                    time_validation = col2.checkbox("Enable Time Validation (blocks early/late check-ins)", value=act_data.get('enable_time_validation', False), key=f"time_val_{act_data['id']}")
                    
                    st.divider()
                    st.markdown("**📅 Weekly Availability**")
                    
                    avail_mode = act_data.get('availability_mode', 'always')
                    mode_options = ["Always Available", "Specific Days Only", "Hidden"]
                    mode_idx = 0 if avail_mode == 'always' else (1 if avail_mode == 'days' else 2)
                    
                    selected_mode = st.radio("When should this activity appear on the self check-in page?", mode_options, index=mode_idx, horizontal=True, key=f"mode_{act_data['id']}")
                    
                    # Days selection
                    days_mapping = {1: "Monday", 2: "Tuesday", 3: "Wednesday", 4: "Thursday", 5: "Friday", 6: "Saturday", 7: "Sunday"}
                    
                    # Safe parsing of available_days
                    current_days = _parse_available_days(act_data.get('available_days'))
                    default_days = [days_mapping[d] for d in current_days if d in days_mapping]
                    
                    selected_days_labels = st.multiselect("Select Available Days", list(days_mapping.values()), default=default_days, key=f"days_{act_data['id']}")
                    selected_days_ints = [k for k, v in days_mapping.items() if v in selected_days_labels]
                    
                    st.divider()
                    st.markdown("**⏰ Session Setup** (Leave label AND times blank if not used)")
                    
                    updates = {
                        "active": is_active, 
                        "enable_time_validation": time_validation,
                        "availability_mode": "always" if selected_mode == "Always Available" else ("days" if selected_mode == "Specific Days Only" else "hidden"),
                        "available_days": json.dumps(selected_days_ints)
                    }
                    
                    for i in range(1, 5):
                        st.markdown(f"**Session {i}**")
                        col1, col2, col3 = st.columns([2, 1, 1])
                        
                        lbl = act_data.get(f'session_{i}_label', '')
                        start_str = act_data.get(f'session_{i}_start_time', '')
                        end_str = act_data.get(f'session_{i}_end_time', '')
                        
                        # 🔥 FIX: Unique keys for every activity ID
                        new_lbl = col1.text_input(f"Label {i}", value=lbl or "", key=f"lbl_{i}_{act_data['id']}", placeholder="e.g., Session 1")
                        new_start = col2.text_input(f"Start Time {i} (HH:MM)", value=str(start_str)[:5] if start_str else "", key=f"st_{i}_{act_data['id']}", placeholder="19:00")
                        new_end = col3.text_input(f"End Time {i} (HH:MM)", value=str(end_str)[:5] if end_str else "", key=f"et_{i}_{act_data['id']}", placeholder="20:00")
                        
                        updates[f'session_{i}_label'] = new_lbl.strip() if new_lbl.strip() else None
                        
                        # Send None to Supabase if blank (prevents Postgres time errors)
                        updates[f'session_{i}_start_time'] = new_start.strip() if new_start.strip() else None
                        updates[f'session_{i}_end_time'] = new_end.strip() if new_end.strip() else None
                        
                    if st.form_submit_button("💾 Save Activity Settings", type="primary"):
                        try:
                            supabase.table('activities').update(updates).eq('id', act_data['id']).execute()
                            st.success(f"Settings saved for {selected_act_name}!")
                            st.cache_data.clear()
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error saving: {e}")