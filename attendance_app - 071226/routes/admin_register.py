import streamlit as st
from services.registration_service import RegistrationService

def route_register(params):
    st.title("📝 Admin Registration")
    
    name = st.text_input("Full Name *")
    contact = st.text_input("Contact Number")
    no_phone = st.checkbox("👴 No mobile phone")
    
    if st.button("Register", type="primary"):
        success, msg, new_id = RegistrationService.register_resident(
            name=name, contact=contact, no_phone=no_phone
        )
        if success:
            st.success(f"Registered! ID: {new_id}")
        else:
            st.error(msg)