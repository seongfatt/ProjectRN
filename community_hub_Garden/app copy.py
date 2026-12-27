# import streamlit as st
# import pandas as pd
# from datetime import datetime, timedelta, timezone
# import urllib.parse
# import config

# # 1. Page config (MUST be the very first Streamlit command)
# st.set_page_config(
#     page_title="Rooftop Garden Hub",
#     page_icon="logo.png",
#     layout="wide",
#     initial_sidebar_state="expanded",
# )

# # 2. Hide sidebar with CSS (Optional, keep if you prefer top-nav)
# st.markdown("""
# <style>
# [data-testid="stSidebar"] { display: none !important; }
# [data-testid="stSidebarCollapseButton"] { display: none !important; }
# [data-testid="collapsedControl"] { display: none !important; }
# .st-emotion-cache-1y4p8pa { display: none !important; }
# .st-emotion-cache-1l268km { display: none !important; }
# .st-emotion-cache-1v0mbdj { max-width: 100% !important; padding-left: 1rem !important; padding-right: 1rem !important; }
# </style>
# """, unsafe_allow_html=True)

# # 3. COLD-START / CONNECTION WARMUP GATE
# if not config.DB_CONNECTED:
#     st.markdown("""
#     <div style="background:#fff3cd;border-left:5px solid #ffc107;padding:30px;margin:50px auto;max-width:600px;border-radius:10px;text-align:center;color:#1a1a1a;">
#         <h2 style="color:#856404;margin-top:0;">⏳ System is Starting</h2>
#         <p style="font-size:16px;"><strong>This page will reload automatically in a few seconds.</strong><br>Our server is waking up — please wait 30–60 seconds.</p>
#         <div style="font-size:48px;margin:20px 0;">🌱</div>
#     </div>
#     """, unsafe_allow_html=True)
#     from streamlit.components.v1 import html
#     html("<script>setTimeout(function(){window.parent.location.reload();},6000);</script>", height=0)
#     st.stop()

# # 4. Connection is GOOD → now bind app-level names
# from config import (
#     CHAIRMAN_PASSWORD, supabase, DB_CONNECTED, MOBILE_CSS,
#     ADMIN_PASSWORD, CHECKER_PASSWORD, APP_URL, load_activities,
#     PLOT_TYPES, TOTAL_PLOTS, TYPE_MAP, refresh_data,
#     make_session_token, read_session_token,
# )
import streamlit as st

# 🚨 CRITICAL: st.set_page_config MUST be the very first Streamlit command.
# It must come BEFORE importing config, because config.py uses st.secrets and st.cache_data.
st.set_page_config(
    page_title="Rooftop Garden Hub",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

import os
import pandas as pd
from datetime import datetime, timedelta, timezone
import urllib.parse
import time

# NOW it is safe to import config
import config

# Hide sidebar with CSS
st.markdown("""
<style>
[data-testid="stSidebar"] { display: none !important; }
[data-testid="stSidebarCollapseButton"] { display: none !important; }
[data-testid="collapsedControl"] { display: none !important; }
.st-emotion-cache-1y4p8pa { display: none !important; }
.st-emotion-cache-1l268km { display: none !important; }
.st-emotion-cache-1v0mbdj { max-width: 100% !important; padding-left: 1rem !important; padding-right: 1rem !important; }
</style>
""", unsafe_allow_html=True)

# COLD-START / CONNECTION WARMUP GATE
if not config.DB_CONNECTED:
    st.markdown("""
    <div style="background:#fff3cd;border-left:5px solid #ffc107;padding:30px;margin:50px auto;max-width:600px;border-radius:10px;text-align:center;color:#1a1a1a;">
        <h2 style="color:#856404;margin-top:0;">⏳ System is Starting</h2>
        <p style="font-size:16px;"><strong>This page will reload automatically in a few seconds.</strong><br>Our server is waking up — please wait 30–60 seconds.</p>
        <div style="font-size:48px;margin:20px 0;">🌱</div>
    </div>
    """, unsafe_allow_html=True)
    from streamlit.components.v1 import html
    html("<script>setTimeout(function(){window.parent.location.reload();},6000);</script>", height=0)
    st.stop()

# Connection is GOOD → now bind app-level names
from config import (
    CHAIRMAN_PASSWORD, supabase, DB_CONNECTED, MOBILE_CSS,
    ADMIN_PASSWORD, CHECKER_PASSWORD, APP_URL, load_activities,
    PLOT_TYPES, TOTAL_PLOTS, TYPE_MAP, refresh_data,
    make_session_token, read_session_token,
)

# ... (Keep the rest of your app.py exactly as it was from here on down)

# 5. Import ONLY Garden & Core Pages
from utils import (
    mask_phone, load_participants, load_plots, refresh_data
)
from pages.dashboard import show_dashboard
from pages.garden import show_garden
from pages.residents import show_residents
from pages.reports import show_reports
from pages.manage import show_manage
from pages.meeting import show_meeting
from pages.settings import show_settings

# 6. Apply Mobile CSS
st.markdown(MOBILE_CSS, unsafe_allow_html=True)

def inject_responsive_css():
    st.markdown("""
    <style>
    section.main .block-container { max-width: 1500px; padding-top: 2rem; }
    section.main div[data-testid="stButton"] button:not(.map-grid-container button) {
        min-height: 44px; border-radius: 10px; transition: all .15s ease;
    }
    @media (max-width: 640px) {
        section.main .block-container { padding-left: .7rem; padding-right: .7rem; }
        h1 { font-size: 1.55rem !important; }
        h2 { font-size: 1.3rem !important; }
        section.main div[data-testid="stButton"] button { min-height: 52px; font-size: 17px; }
    }
    </style>
    """, unsafe_allow_html=True)
inject_responsive_css()

# 7. Initialize session state
for k in ['is_authenticated', 'user_role', 'show_login', 'participants', 'plots', 'activities', 'today_date', 'active_page', 'chairman_tc_accepted']:
    if k not in st.session_state:
        st.session_state[k] = None if k in ['user_role', 'active_page'] else (False if k in ['is_authenticated', 'chairman_tc_accepted'] else ([] if k in ['participants', 'plots', 'activities'] else datetime.now(timezone(timedelta(hours=8))).date()))

def verify_password(pwd, role):
    if role == "admin": return pwd == ADMIN_PASSWORD
    elif role == "chairman": return pwd == CHAIRMAN_PASSWORD
    elif role == "checker": return pwd == CHECKER_PASSWORD
    return False

# ===== PERSISTENT LOGIN ACROSS BROWSER REFRESH =====
params = st.query_params
_st_token = params.get("st")
if _st_token:
    _restored = read_session_token(_st_token)
    if _restored and not st.session_state.get("is_authenticated"):
        st.session_state.is_authenticated = True
        st.session_state.user_role = _restored
        st.session_state.show_login = False

# ===== MAIN APP LOGIC =====
if st.session_state.is_authenticated:
    col1, col2 = st.columns([3, 1])
    with col1: st.subheader("🌱 Rooftop Garden Management")
    with col2:
        now = datetime.now(timezone(timedelta(hours=8)))
        st.caption(f"{now.strftime('%a, %d %b %Y, %I:%M %p')}")
        if st.button("Logout", use_container_width=True):
            st.session_state.is_authenticated = False
            st.session_state.user_role = None
            st.session_state.show_login = False
            st.session_state.active_page = None
            st.query_params.clear()
            st.rerun()

    if st.session_state.user_role == "chairman" and not st.session_state.get("chairman_tc_accepted"):
        st.title("📜 System Usage Policy")
        st.markdown("Welcome, Chairman. By proceeding, you agree to maintain strict PDPA compliance and use this system solely for community garden management.")
        if st.checkbox("I have read and agree to the Terms of Use"):
            if st.button("Accept & Continue", type="primary", use_container_width=True):
                st.session_state.chairman_tc_accepted = True
                st.rerun()
        st.stop()

    st.divider()
    
    # ===== GARDEN-FOCUSED NAVIGATION =====
    nav_items = [
        {"id": "dashboard", "icon": "📊", "title": "Dashboard"},
        {"id": "garden", "icon": "🌱", "title": "Garden Map"},
        {"id": "residents", "icon": "🏡", "title": "Residents"},
        {"id": "reports", "icon": "📑", "title": "Reports"},
        {"id": "settings", "icon": "⚙️", "title": "Settings"}
    ]
    
    if st.session_state.active_page is None:
        st.session_state.active_page = nav_items[0]["id"]
        
    cols_per_row = 5 if len(nav_items) >= 5 else len(nav_items)
    cols = st.columns(cols_per_row)
    for i, item in enumerate(nav_items):
        with cols[i % cols_per_row]:
            is_active = st.session_state.active_page == item["id"]
            if st.button(f"{item['icon']}\n{item['title']}", key=f"nav_{item['id']}", use_container_width=True, type="primary" if is_active else "secondary"):
                st.session_state.active_page = item["id"]
                st.rerun()
    st.divider()

    # ===== PAGE ROUTING =====
    page = st.session_state.active_page

    if page == "dashboard": 
        show_dashboard()
    elif page == "garden": 
        show_garden()
    elif page == "residents": 
        show_residents()
    elif page == "reports": 
        show_reports()
    elif page == "settings": 
        show_settings()
    else:
        st.session_state.active_page = "dashboard"
        st.rerun()

else:
    # ===== LOGIN SCREEN =====
    st.divider()
    st.subheader("🔐 Admin Dashboard Login")
    st.caption(f"{datetime.now(timezone(timedelta(hours=8))).strftime('%d %b %Y')}")
    
    if st.session_state.show_login:
        st.divider()
        c1, c2 = st.columns([2, 1])
        with c1:
            pwd = st.text_input("Password", type="password", key="login_pwd")
            st.caption("Welcome to the Rooftop Garden Management System. Please enter your password to access the admin dashboard.")
        with c2:
            st.write(" "); st.write(" ")
            if st.button("Login", type="primary", use_container_width=True):
                if verify_password(pwd, "admin"):
                    st.session_state.is_authenticated = True
                    st.session_state.user_role = "admin"
                elif verify_password(pwd, "chairman"):
                    st.session_state.is_authenticated = True
                    st.session_state.user_role = "chairman"
                elif verify_password(pwd, "checker"):
                    st.session_state.is_authenticated = True
                    st.session_state.user_role = "checker"
                else:
                    st.error("Invalid password")
                
                if st.session_state.is_authenticated:
                    st.session_state.show_login = False
                    st.query_params["st"] = make_session_token(st.session_state.user_role)
                    st.rerun()
    else:
        st.info("Please login to access garden management features")
        if st.button("Login", type="primary", use_container_width=True):
            st.session_state.show_login = True
            st.rerun()
            
    st.divider()
    st.caption("Woodlands Zone 6 Community Hub | Rooftop Garden | PDPA Compliant")