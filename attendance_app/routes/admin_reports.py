import streamlit as st
import pandas as pd
from datetime import datetime
from config import supabase, DB_CONNECTED, load_activities

@st.cache_data(ttl=30, show_spinner=False)
def _fetch_attendance_for_date(date_str, activity):
    """Fetch attendance records safely, limited to 1000 rows to protect memory."""
    try:
        query = supabase.table('attendance').select("*").eq('date', date_str)
        if activity != "All Activities":
            query = query.eq('source', activity)
            
        # Limit to 1000 rows to prevent memory crashes on Render free tier
        records = query.order('timestamp', desc=True).limit(1000).execute().data
        return records
    except Exception as e:
        st.error(f"Error fetching data: {e}")
        return []

def show_reports():
    st.header("📊 Reports & History")
    st.caption("View live attendance or select a past date to view historical records.")

    if not DB_CONNECTED:
        st.error("Database not connected")
        return

    # ─── 1. FILTER BAR ───
    col1, col2, col3 = st.columns([1, 1, 2])
    with col1:
        selected_date = st.date_input("📅 Select Date", value=datetime.now().date())
    with col2:
        acts = load_activities()
        act_names = ["All Activities"] + [a['name'] for a in acts]
        selected_activity = st.selectbox("🎯 Activity", act_names)
    with col3:
        st.write("") # Spacer
        st.write("") # Spacer
        if st.button("🔄 Refresh Data", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

    st.divider()

    # ─── 2. FETCH DATA ───
    date_str = selected_date.strftime("%Y-%m-%d")
    
    with st.spinner("Loading records..."):
        records = _fetch_attendance_for_date(date_str, selected_activity)

    if not records:
        st.info(f"No attendance records found for {date_str} ({selected_activity}).")
        return

    # ─── 3. KPI METRICS ───
    total_checkins = len(records)
    session_1_count = sum(1 for r in records if r.get('session_1'))
    session_2_count = sum(1 for r in records if r.get('session_2'))
    face_id_count = sum(1 for r in records if r.get('checkin_method') == 'face_recognition')

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Check-Ins", total_checkins)
    c2.metric("Session 1", session_1_count)
    c3.metric("Session 2", session_2_count)
    c4.metric("Face ID Used", face_id_count)

    st.divider()

    # ─── 4. DATA TABLE ───
    st.subheader(f"📋 Attendance Log ({date_str})")
    st.caption(f"Showing up to 1,000 most recent records.")

    display_data = []
    for r in records:
        s1 = "✅" if r.get('session_1') else "❌"
        s2 = "✅" if r.get('session_2') else "❌"
        
        ts = r.get('timestamp', '')
        if ts:
            try:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                time_str = dt.astimezone().strftime("%I:%M %p")
            except:
                time_str = "-"
        else:
            time_str = "-"

        method = str(r.get('checkin_method', 'Manual')).replace('_', ' ').title()

        display_data.append({
            "Time": time_str,
            "Name": r.get('name', 'Unknown'),
            "Activity": r.get('source', 'Unknown'),
            "S1": s1,
            "S2": s2,
            "Method": method
        })

    df = pd.DataFrame(display_data)
    
    st.dataframe(
        df, 
        use_container_width=True, 
        hide_index=True,
        column_config={
            "Time": st.column_config.TextColumn(width="small"),
            "Name": st.column_config.TextColumn(width="medium"),
            "Activity": st.column_config.TextColumn(width="medium"),
            "S1": st.column_config.TextColumn(width="small"),
            "S2": st.column_config.TextColumn(width="small"),
            "Method": st.column_config.TextColumn(width="small"),
        }
    )

    st.info("💡 Tip: Click the column headers in the table to sort by Name, Time, or Activity.")