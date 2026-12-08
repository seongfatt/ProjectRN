import streamlit as st
import config
from datetime import datetime, timezone, timedelta
import extra_streamlit_components as stx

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

# 4. Init Session State & Cookie Manager
if 'is_authenticated' not in st.session_state:
    st.session_state.is_authenticated = False
    st.session_state.user_role = None

cookie_manager = stx.CookieManager(key="auth_cookies")

# ─── PERSISTENT LOGIN RESTORE (URL param or Cookie) ───
_st_token = params.get("st")
if not _st_token:
    # If not in URL, check the browser cookie
    _st_token = cookie_manager.get(cookie="wz6_auth_token")

if _st_token and not st.session_state.is_authenticated:
    _role = config.read_session_token(_st_token)
    if _role:
        st.session_state.is_authenticated = True
        st.session_state.user_role = _role
        
        # Save it to the cookie securely (expires in 12 hours)
        cookie_manager.set("wz6_auth_token", _st_token, max_age=12 * 3600)
        
        # Clean up the URL if the token was there
        if "st" in st.query_params:
            del st.query_params["st"]
        st.rerun()

# ─── ROUTING ───

# A. Token-based Routes (No login required)
if mode in ["auto", "checkin", "rsvp", "resident_qr"]:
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
    c1, c2 = st.columns([5, 1])
    with c1:
        # Create nested columns to put the logo and title side-by-side
        col_logo, col_title = st.columns([1, 15])
        with col_logo:
            st.write("") # Small spacer to push the image down slightly
            try: 
                st.image("logo.png", width=60)
            except: 
                st.markdown("<h1 style='margin:0;'>🏘️</h1>", unsafe_allow_html=True)
        with col_title:
            st.title("Woodlands Zone 6 Attendance Hub")
            
    with c2:
        st.write("") # Small spacer to push the button down slightly
        if st.button("Logout", use_container_width=True):
            # 🔥 DELETE THE COOKIE ON LOGOUT
            cookie_manager.delete("wz6_auth_token")
            
            st.session_state.is_authenticated = False
            st.session_state.user_role = None
            st.query_params.clear()
            st.rerun()

    # Navigation
    role = st.session_state.user_role
    
    nav_options = ["🎟️ Manual Check-In", "👤 Face Enrollment", "🔗 Volunteer Links", "📊 Reports & History"]
    
    if role == "admin":
        nav_options.append("🛠️ Manage Data")
        nav_options.append("🔐 Access Control")
    
    page = st.radio("Navigate", nav_options, horizontal=True, label_visibility="collapsed")

    if page == "🎟️ Manual Check-In":
        from routes.staff import show_staff_checkin
        show_staff_checkin()
    elif page == "👤 Face Enrollment":
        from routes.admin_face_enroll import show_face_enrollment
        show_face_enrollment()
    elif page == "🔗 Volunteer Links":
        from routes.admin_tokens import show_volunteer_access
        show_volunteer_access()
    elif page == "📊 Reports & History":
        from routes.admin_reports import show_reports
        show_reports()
    elif page == "🛠️ Manage Data":
        from routes.admin_manage import show_manage
        show_manage()
    elif page == "🔐 Access Control":
        from routes.admin_access import show_access_control
        show_access_control()
        
    st.stop()

# C. Login Screen

# ─── Professional Header with Logo ───
col1, col2 = st.columns([1, 10])
with col1:
    try: 
        st.image("logo.png", width=80)
    except: 
        st.markdown("🏘️")
with col2:
    st.title("Woodlands Zone 6")

st.subheader("Admin Login")
st.caption("Enter your password to access attendance tools.")

# ─── Login Logic ───
pwd = st.text_input("Password", type="password", label_visibility="collapsed", placeholder="Enter Admin Password")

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
        # 🔥 GENERATE TOKEN AND SAVE TO COOKIE
        token = config.make_session_token(st.session_state.user_role)
        cookie_manager.set("wz6_auth_token", token, max_age=12 * 3600)
        st.rerun()