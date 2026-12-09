import streamlit as st
import logging
from datetime import datetime
from config import supabase, DB_CONNECTED, now_sgt, load_activities
from utils import validate_checkin_time, sync_session_attendance_async, find_participant_by_id

logger = logging.getLogger("community_hub.attendance")

class AttendanceService:
    @staticmethod
    def get_session_labels(activity_name):
        acts = load_activities()
        act_config = next((a for a in acts if a['name'] == activity_name), None)
        labels = []
        if act_config:
            for i in range(1, 5):
                lbl = (act_config.get(f'session_{i}_label') or '').strip()
                if lbl: labels.append(lbl)
        return labels or ['Session 1']

    @staticmethod
    def process_checkin(pid, date, activity, s1, s2, s3=False, s4=False, checkin_method="manual"):
        try:
            selected = [s1, s2, s3, s4]
            formatted_date = date.strftime("%Y-%m-%d") if not isinstance(date, str) else date
            
            resident = find_participant_by_id(str(pid).strip())
            if not resident:
                return False, f"❌ Resident ID not found: {pid}", None

            existing = supabase.table('attendance').select("*").eq('participant_id', resident['id']).eq('date', formatted_date).eq('source', activity).execute()

            if existing.data:
                record = existing.data[0]
                missing = [i + 1 for i, f in enumerate(selected) if f and not record.get(f'session_{i + 1}', False)]

                if not missing:
                    return False, f"ℹ️ **{resident['name']}** is already fully checked in for {activity} today.", resident

                is_allowed, message = validate_checkin_time(activity, missing[0], formatted_date)
                if not is_allowed: return False, message, resident

                updates = {"timestamp": now_sgt().isoformat(), "checkin_method": checkin_method}
                for n in missing: updates[f'session_{n}'] = True
                
                current_activities = record.get('activities') or []
                if activity not in current_activities: current_activities.append(activity)
                updates['activities'] = current_activities

                supabase.table('attendance').update(updates).eq('id', record['id']).execute()
                st.cache_data.clear() # Targeted bust

                sync_session_attendance_async(resident['id'], resident['name'], activity, formatted_date, st.session_state.get('user_role', 'system'))
                return True, f"✅ Updated **{resident['name']}** with additional session(s)!", resident

            first_selected = next((i + 1 for i, f in enumerate(selected) if f), 1)
            is_allowed, message = validate_checkin_time(activity, first_selected, formatted_date)
            if not is_allowed: return False, message, resident

            supabase.table('attendance').insert({
                "participant_id": resident['id'], "name": resident['name'], "date": formatted_date,
                "session_1": s1, "session_2": s2, "session_3": s3, "session_4": s4,
                "timestamp": now_sgt().isoformat(), "self_checkin": False, 
                "source": activity, "activities": [activity], "checkin_method": checkin_method
            }).execute()
            st.cache_data.clear()

            sync_session_attendance_async(resident['id'], resident['name'], activity, formatted_date, st.session_state.get('user_role', 'system'))
            return True, f"✅ Successfully checked in **{resident['name']}**!", resident

        except Exception as e:
            err_str = str(e)
            if 'duplicate key' in err_str or '23505' in err_str:
                return False, f"ℹ️ Already checked in for **{activity}** today.", None
            logger.error(f"process_checkin failed: {e}")
            return False, f"❌ Error during check-in: {e}", None