import streamlit as st
import secrets
import hashlib
import urllib.parse
from datetime import datetime, timezone, timedelta
from config import supabase, APP_URL

SGT = timezone(timedelta(hours=8))

def show_volunteer_access():
    st.header("🔗 Volunteer Links")
    st.caption("Generate links for volunteers to access the check-in portal.")
    
    c1, c2 = st.columns([2, 1])
    with c1:
        hours = st.number_input("Link expires in (hours)", min_value=1, max_value=168, value=4)
    with c2:
        st.write(""); st.write("")
        if st.button("Generate Link", type="primary", use_container_width=True):
            token = hashlib.sha256(f"{datetime.now().isoformat()}{secrets.token_hex(8)}".encode()).hexdigest()[:24]
            expires = datetime.now(timezone.utc) + timedelta(hours=hours)
            
            try:
                supabase.table('volunteer_tokens').insert({
                    "token": token, "created_at": datetime.now(timezone.utc).isoformat(),
                    "expires_at": expires.isoformat(), "active": True, "usage_count": 0,
                    "created_by": st.session_state.get('user_role', 'admin')
                }).execute()
                
                st.session_state.new_token = token
                st.session_state.new_token_exp = expires
                st.rerun()
            except Exception as e:
                st.error(f"Error generating token: {e}")

    if st.session_state.get('new_token'):
        st.divider()
        link = f"{APP_URL}/?mode=volunteer_portal&tk={st.session_state.new_token}"
        st.success("✅ Generated successfully! Copy this link:")
        st.code(link, language="text")
        
        qr_url = f"https://api.qrserver.com/v1/create-qr-code/?size=250x250&data={urllib.parse.quote(link)}"
        c1, c2 = st.columns([1, 2])
        with c1: 
            st.image(qr_url, width=200)
        with c2:
            wa_msg = urllib.parse.quote(f"Hi! Here is your volunteer portal link for Woodlands Zone 6:\n{link}")
            st.markdown(f"[📱 Share via WhatsApp](https://wa.me/?text={wa_msg})")

    st.divider()
    st.subheader("Active Tokens")
    
    try:
        active = supabase.table('volunteer_tokens').select("*").eq('active', True).execute().data
        if not active:
            st.info("No active tokens. Generate one above.")
        else:
            for tok in active:
                with st.expander(f"🔗 {tok['token'][:12]}... | Used {tok.get('usage_count', 0)}x"):
                    st.write(f"Expires: {tok['expires_at'][:16].replace('T', ' ')}")
                    if st.button("Revoke Access", key=f"revoke_{tok['token']}"):
                        supabase.table('volunteer_tokens').update({"active": False}).eq('token', tok['token']).execute()
                        st.rerun()
    except Exception as e:
        st.warning("Could not load active tokens (table might not exist yet).")