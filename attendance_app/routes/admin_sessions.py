import streamlit as st
import pandas as pd
import uuid
import urllib.parse
from datetime import datetime, timezone, timedelta
from config import supabase, DB_CONNECTED, APP_URL, load_activities
from utils import mask_phone

SGT = timezone(timedelta(hours=8))

def show_sessions():
    st.header("📅 Sessions & RSVP Management")
    
    if not DB_CONNECTED:
        st.error("Database not connected")
        return

    tabs = st.tabs(["📋 All Sessions", "➕ Create Session", "🔴 Live Check-In Desk"])
    
    with tabs[0]:
        sessions = supabase.table("sessions").select("*").order("session_date", desc=True).limit(20).execute().data
        if not sessions:
            st.info("No sessions found.")
        for s in sessions:
            with st.expander(f"{s['activity_name']} — {s['session_date']} ({s['status'].upper()})"):
                st.write(f"⏰ Time: {s['session_time']}")
                st.write(f"📍 Location: {s.get('location', 'N/A')}")
                
                # RSVP Link
                if s.get('rsvp_link_token'):
                    rsvp_url = f"{APP_URL}/?mode=rsvp&tk={s['rsvp_link_token']}"
                    st.code(rsvp_url, language="text")
                    wa_msg = urllib.parse.quote(f"Hi! Confirm your attendance for {s['activity_name']} on {s['session_date']}:\n{rsvp_url}")
                    st.markdown(f"[📱 Share via WhatsApp](https://wa.me/?text={wa_msg})")

    with tabs[1]:
        with st.form("create_session"):
            acts = load_activities()
            activity = st.selectbox("Activity", [a['name'] for a in acts])
            date = st.date_input("Date", value=datetime.now().date())
            time_str = st.text_input("Time", value="7:00 PM - 9:00 PM")
            location = st.text_input("Location", value="Woodlands Zone 6")
            
            if st.form_submit_button("Create Session", type="primary"):
                data = {
                    "id": str(uuid.uuid4()), "activity_name": activity,
                    "session_date": date.strftime("%Y-%m-%d"), "session_time": time_str,
                    "location": location, "status": "open",
                    "rsvp_link_token": str(uuid.uuid4())[:8],
                    "created_at": datetime.now(SGT).isoformat()
                }
                supabase.table("sessions").insert(data).execute()
                st.success("✅ Session created!")
                st.rerun()

    with tabs[2]:
        open_sessions = supabase.table("sessions").select("*").eq("status", "open").execute().data
        if not open_sessions:
            st.info("No open sessions.")
        else:
            sel_sess = st.selectbox("Select Active Session", open_sessions, format_func=lambda x: f"{x['activity_name']} - {x['session_date']}")
            if sel_sess:
                st.subheader(f"Roster: {sel_sess['activity_name']}")
                rsvps = supabase.table("session_rsvp").select("*").eq("session_id", sel_sess['id']).execute().data
                
                attending = [r for r in rsvps if r.get('response') == 'attending']
                st.write(f"**Attending:** {len(attending)}")
                
                for r in attending:
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        st.write(f"{'✅' if r.get('checked_in') else '⏳'} **{r['name']}** ({mask_phone(r.get('phone'))})")
                    with c2:
                        if not r.get('checked_in'):
                            if st.button("Mark Present", key=f"pres_{r['id']}"):
                                supabase.table("session_rsvp").update({"checked_in": True}).eq("id", r['id']).execute()
                                st.rerun()