import streamlit as st
import config
from datetime import datetime, timezone, timedelta
import config
st.write("🔍 SUPABASE_URL:", repr(config.SUPABASE_URL))
st.write("🔍 SUPABASE_KEY:", "present" if config.SUPABASE_KEY else "MISSING")
st.write("🔍 DB_CONNECTED:", config.DB_CONNECTED)
st.write("🔍 supabase object:", type(config.supabase).__name__ if config.supabase else "None")
st.stop()  # ← remove this after debugging
# 1. Page config MUST be first
st.set_page_config(page_title="WZ6 Attendance", page_icon="logo.png", layout="wide", initial_sidebar_state="collapsed")

# 2. Hide Streamlit UI
st.markdown("""
<style>
[data-testid="stSidebar"] { display: none !important; }
[data-testid="stSidebarCollapseButton"] { display: none !important; }
[data-testid="collapsedControl"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

# 3. DB Connection Gate (Skip for active kiosk modes)
params = st.query_params
mode = params.get("mode", "")
ACTIVE_MODES = {"auto", "checkin", "rsvp", "volunteer", "volunteer_portal", "register"}

if not config.DB_CONNECTED and mode not in ACTIVE_MODES:
    st.markdown("""
    <div style="background:#fff3cd;border-left:5px solid #ffc107;padding:30px;margin:50px auto;max-width:600px;border-radius:10px;text-align:center;">
        <h2 style="color:#856404;margin-top:0;">⏳ System is Starting</h2>
        <p>This page will reload in a few seconds.</p>
    </div>
    """, unsafe_allow_html=True)
    from streamlit.components.v1 import html
    html("<script>setTimeout(function(){window.parent.location.reload();},6000);</script>", height=0)
    st.stop()

# 4. Init Session State
if 'is_authenticated' not in st.session_state:
    st.session_state.is_authenticated = False
    st.session_state.user_role = None

# ─── PERSISTENT LOGIN RESTORE ───
_st_token = params.get("st")
if _st_token and not st.session_state.is_authenticated:
    _role = config.read_session_token(_st_token)
    if _role:
        st.session_state.is_authenticated = True
        st.session_state.user_role = _role

# ─── ROUTING ───

# A. Token-based Routes (No login required)
if mode in ["auto", "checkin", "rsvp"] or params.get("path") == "resident_qr":
    from routes.self_checkin import route_self_checkin
    route_self_checkin(mode, params)
    st.stop()

elif mode in ["volunteer", "volunteer_portal"]:
    from routes.volunteer import route_volunteer
    route_volunteer(mode, params)
    st.stop()

elif mode == "register":
    from routes.volunteer import route_register
    route_register(params)
    st.stop()

# B. Authenticated Routes
if st.session_state.is_authenticated:
    # Top Bar
    c1, c2 = st.columns([4, 1])
    with c1: st.title("🏘️ Zone 6 Attendance Hub")
    with c2:
        if st.button("Logout", use_container_width=True):
            st.session_state.is_authenticated = False
            st.query_params.clear()
            st.rerun()

    # Navigation
    role = st.session_state.user_role
    nav_options = ["🎟️ Manual Check-In", "📅 Sessions & RSVP", "👤 Face Enrollment", "🔗 Volunteer Links"]
    if role == "admin":
        nav_options.append("🔐 Access Control")
    
    page = st.radio("Navigate", nav_options, horizontal=True, label_visibility="collapsed")

    if page == "🎟️ Manual Check-In":
        from routes.staff import show_staff_checkin
        show_staff_checkin()
    elif page == "📅 Sessions & RSVP":
        from routes.admin_sessions import show_sessions
        show_sessions()
    elif page == "👤 Face Enrollment":
        from routes.admin_face_enroll import show_face_enrollment
        show_face_enrollment()
    elif page == "🔗 Volunteer Links":
        from routes.admin_tokens import show_volunteer_access
        show_volunteer_access()
    st.stop()

# C. Login Screen
st.title("🏘️ Zone 6 Admin Login")
st.caption("Enter your password to access attendance tools.")
pwd = st.text_input("Password", type="password")
if st.button("Login", type="primary"):
    if pwd == config.ADMIN_PASSWORD:
        st.session_state.is_authenticated = True
        st.session_state.user_role = "admin"
    elif pwd == config.CHECKER_PASSWORD:
        st.session_state.is_authenticated = True
        st.session_state.user_role = "checker"
    elif pwd == config.CHAIRMAN_PASSWORD:
        st.session_state.is_authenticated = True
        st.session_state.user_role = "chairman"
    else:
        st.error("Invalid password")

    if st.session_state.is_authenticated:
        st.query_params["st"] = config.make_session_token(st.session_state.user_role)
        st.rerun()