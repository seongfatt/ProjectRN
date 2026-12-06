import streamlit as st
import io
import json
import logging
import numpy as np
from PIL import Image
from datetime import datetime
from config import supabase

logger = logging.getLogger("community_hub.face_enroll")

def show_face_enrollment():
    st.subheader("📸 Face Enrollment")
    st.caption("Enroll residents' faces for group photo check-in.")

    from services.face_service import get_face_service
    face_service = get_face_service()

    if not face_service.is_available():
        st.error("⚠️ Face recognition library is not installed.")
        return

    search = st.text_input("Search resident by Name or ID", key="face_search")
    if not search:
        st.info("🔍 Type a name or ID above.")
        return

    s = search.lower().strip()
    participants = st.session_state.get('participants', [])
    matches = [p for p in participants if p.get('active', True) and (s in p['name'].lower() or s in str(p.get('id', '')).lower())]

    if not matches:
        st.info("No residents found.")
        return

    for p in matches[:10]:
        st.markdown(f"**{p['name']}** — ID: {p['id'][:12]}...")
        
        if p.get('face_enrolled') and p.get('face_photo_url'):
            st.success("✅ Face enrolled")
            st.image(p['face_photo_url'], width=150)
        else:
            st.warning("⚠️ Not enrolled")
            
        with st.expander("📷 Upload Face Photo", expanded=False):
            photo = st.file_uploader("Upload Photo", type=['jpg', 'jpeg', 'png'], key=f"upload_{p['id']}")
            if photo:
                st.image(photo, width=150)
                if st.button("Enroll Face", key=f"btn_{p['id']}", type="primary"):
                    _process_enrollment(p, photo, face_service)
        st.divider()

def _process_enrollment(participant, photo, face_service):
    try:
        import face_recognition
        image = Image.open(io.BytesIO(photo.getvalue())).convert("RGB")
        image.thumbnail((800, 800), Image.LANCZOS)
        image_np = np.array(image)

        locations = face_recognition.face_locations(image_np, model='hog')
        if not locations:
            st.error("❌ No face detected. Ensure good lighting.")
            return
        if len(locations) > 1:
            st.error("❌ Multiple faces detected. Upload only this resident.")
            return
            
        encodings = face_recognition.face_encodings(image_np, locations)
        encoding_str = json.dumps(encodings[0].tolist())

        # Upload photo
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = f"resident_faces/{participant['id']}_{timestamp}.jpg"
        supabase.storage.from_('face_photos').upload(path=path, file=photo.getvalue())
        public_url = supabase.storage.from_('face_photos').get_public_url(path)

        # Update DB
        supabase.table('participants').update({
            'face_encoding': encoding_str,
            'face_enrolled': True,
            'face_photo_url': public_url,
            'face_updated_at': datetime.now().isoformat()
        }).eq('id', participant['id']).execute()

        face_service.reload()
        st.success("✅ Face enrolled!")
        st.cache_data.clear()
    except Exception as e:
        st.error(f"Error: {e}")