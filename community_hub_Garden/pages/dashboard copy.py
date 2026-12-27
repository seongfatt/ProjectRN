import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, timezone
from config import supabase, DB_CONNECTED
from services import AnalyticsService

def show_dashboard():
    # ===== MODERN CSS (Kept identical for consistency) =====
    st.markdown("""
    <style>
        .metric-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px; padding: 20px; color: white; text-align: center; box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3); transition: transform 0.3s ease; margin: 10px 0; min-height: 120px; display: flex; flex-direction: column; justify-content: center; }
        .metric-card:hover { transform: translateY(-5px); }
        .metric-card .number { font-size: 36px; font-weight: 800; margin: 5px 0; }
        .metric-card .label { font-size: 13px; opacity: 0.9; text-transform: uppercase; letter-spacing: 1px; }
        .metric-card .trend { font-size: 12px; opacity: 0.8; margin-top: 5px; }
        .metric-green { background: linear-gradient(135deg, #11998e, #38ef7d); }
        .metric-orange { background: linear-gradient(135deg, #f093fb, #f5576c); }
        .metric-blue { background: linear-gradient(135deg, #4facfe, #00f2fe); }
        .status-card { border-radius: 10px; padding: 15px; text-align: center; border-left: 4px solid #4CAF50; background: #f8f9fa; }
        .status-card .status-label { font-size: 11px; color: #666; text-transform: uppercase; }
        .status-card .status-value { font-size: 16px; font-weight: 700; margin-top: 4px; }
        .greeting-banner { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 15px; padding: 25px 30px; color: white; margin: 15px 0 25px 0; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; }
        .greeting-banner .greeting-text { font-size: 24px; font-weight: 700; }
        .greeting-banner .greeting-sub { font-size: 14px; opacity: 0.85; margin-top: 4px; }
        .greeting-banner .greeting-date { font-size: 14px; opacity: 0.85; text-align: right; }
    </style>
    """, unsafe_allow_html=True)

    # ===== GREETING BANNER =====
    now = datetime.now(timezone(timedelta(hours=8)))
    hour = now.hour
    greeting = "🌅 Good Morning" if hour < 12 else ("☀️ Good Afternoon" if hour < 17 else "🌙 Good Evening")
    role = st.session_state.get('user_role', 'Admin').capitalize()
    
    st.markdown(f"""
    <div class="greeting-banner">
        <div>
            <div class="greeting-text">{greeting}, {role}!</div>
            <div class="greeting-sub">🌱 Welcome to the Rooftop Garden Management Hub.</div>
        </div>
        <div class="greeting-date">
            {now.strftime('%A, %d %B %Y')}<br>
            <span style="font-size: 12px; opacity: 0.7;">{now.strftime('%I:%M %p')}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if not DB_CONNECTED:
        st.error("Database not connected")
        return

    # ===== FETCH GARDEN DATA ONLY =====
    try:
        participants = supabase.table('participants').select("*").eq('active', True).execute().data
        garden_plots = supabase.table('garden_plots').select("*").execute().data
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return

    # ===== QUICK ACTION BUTTONS (Attendance Removed) =====
    st.markdown("### ⚡ Quick Actions")
    q1, q2, q3, q4 = st.columns(4)
    with q1:
        if st.button("🌱 Garden Map", use_container_width=True, type="primary"):
            st.session_state.active_page = "garden"
            st.rerun()
    with q2:
        if st.button("👤 New Resident", use_container_width=True):
            st.session_state.active_page = "manage" # Or residents.py
            st.rerun()
    with q3:
        if st.button("📊 Garden Reports", use_container_width=True):
            st.session_state.active_page = "reports"
            st.rerun()
    with q4:
        if st.button("🤝 Volunteers", use_container_width=True):
            st.session_state.active_page = "volunteer"
            st.rerun()

    st.divider()

    # ===== ROW 1: KEY GARDEN METRICS =====
    st.subheader("📈 Garden Overview")
    total_residents = len(participants)
    total_plots = len(garden_plots)
    occupied_plots = len([p for p in garden_plots if p.get('occupied')])
    unpaid_plots = len([p for p in garden_plots if p.get('occupied') and not p.get('paid')])
    available_plots = total_plots - occupied_plots
    occupancy_pct = (occupied_plots / total_plots * 100) if total_plots > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""<div class="metric-card"><div class="label">👥 Total Residents</div><div class="number">{total_residents}</div><div class="trend">Active members</div></div>""", unsafe_allow_html=True)
    with col2:
        st.markdown(f"""<div class="metric-card metric-green"><div class="label">🌱 Plots Occupied</div><div class="number">{occupied_plots}/{total_plots}</div><div class="trend">{occupancy_pct:.1f}% Capacity</div></div>""", unsafe_allow_html=True)
    with col3:
        st.markdown(f"""<div class="metric-card metric-orange"><div class="label">🤝 Pending Payment</div><div class="number">{unpaid_plots}</div><div class="trend">Requires follow-up</div></div>""", unsafe_allow_html=True)
    with col4:
        st.markdown(f"""<div class="metric-card metric-blue"><div class="label">🟩 Available Plots</div><div class="number">{available_plots}</div><div class="trend">Ready for assignment</div></div>""", unsafe_allow_html=True)

    st.divider()

    # ===== ROW 2: SYSTEM STATUS =====
    st.subheader("🔋 System Status")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown("""<div class="status-card"><div class="status-label">Database</div><div class="status-value" style="color:#4CAF50">🟢 Connected</div></div>""", unsafe_allow_html=True)
    with s2:
        st.markdown("""<div class="status-card"><div class="status-label">Server</div><div class="status-value" style="color:#4CAF50">🟢 Running</div></div>""", unsafe_allow_html=True)
    with s3:
        st.markdown("""<div class="status-card"><div class="status-label">Session</div><div class="status-value" style="color:#4CAF50">🟢 Active</div></div>""", unsafe_allow_html=True)

    st.divider()

    # ===== ROW 3: COMMUNITY MEMBERSHIP BREAKDOWN =====
    st.subheader("👥 Community Membership Breakdown")
    breakdown = AnalyticsService.get_member_breakdown(participants)
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Members", breakdown['total'])
    c2.metric("🏠 Residents", breakdown['resident'], f"{breakdown['resident_pct']:.1f}%")
    c3.metric("🏘️ RN Members", breakdown['rn'], f"{breakdown['rn_pct']:.1f}%")
    c4.metric("🤝 Volunteers", breakdown['volunteer'], f"{breakdown['volunteer_pct']:.1f}%")
    
    st.html(AnalyticsService.render_member_breakdown_html(breakdown))
    st.caption("📊 Dashboard auto-refreshes when you navigate away and back")