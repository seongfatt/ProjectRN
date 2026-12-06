import streamlit as st
import urllib.parse
from config import APP_URL

def show_access_control():
    st.header("🔐 System Access Control")
    st.caption("Manage public QR codes, kiosk links, and resident self-check-in portals.")

    tab1, tab2 = st.tabs(["📺 Kiosk / TV Display Mode", "🔗 Direct Public Links"])

    with tab1:
        st.subheader("TV Display Poster")
        st.write("Display this QR code on a TV screen or print it as a poster. Seniors can scan it with their phone camera to instantly open the self-check-in page.")
        
        # 🔥 FIXED URL: Added ?mode=resident_qr
        tv_url = f"{APP_URL}/?mode=resident_qr&tv=1"
        st.code(tv_url, language="text")
        
        qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=400x400&data={urllib.parse.quote(tv_url)}"
        
        col1, col2 = st.columns([1, 2])
        with col1:
            st.image(qr_url, caption="Scan for Kiosk Mode", width=300)
        with col2:
            st.info("""
            **💡 How it works:**
            1. Open the link above on a TV/Tablet at the entrance.
            2. It opens a full-screen, animated poster.
            3. Seniors scan the poster with their phone camera.
            4. They enter their phone number to get their personal QR.
            """)
            st.markdown(f"**[👉 Click here to test the Kiosk Mode]({tv_url})**", unsafe_allow_html=True)

    with tab2:
        st.subheader("Resident Self-Service Portal")
        st.write("Share this link in your WhatsApp groups. Residents can click it to view their personal QR code and check themselves in.")
        
        # 🔥 FIXED URL: Added ?mode=resident_qr
        portal_url = f"{APP_URL}/?mode=resident_qr"
        st.code(portal_url, language="text")
        
        portal_qr = f"https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(portal_url)}"
        
        col1, col2 = st.columns([1, 2])
        with col1:
            st.image(portal_qr, width=250, caption="General Resident Link")
        with col2:
            wa_msg = urllib.parse.quote(f"Hi! Get your personal Woodlands Zone 6 QR code here: {portal_url}")
            st.markdown(f"[📱 Share via WhatsApp](https://wa.me/?text={wa_msg})")

        st.divider()
        st.subheader("Volunteer Registration Link")
        st.write("Need a link to register new residents?")
        st.info("Go to the **Volunteer Links** tab to generate a time-limited registration token.")