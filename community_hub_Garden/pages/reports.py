import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from config import supabase, DB_CONNECTED
from utils import mask_phone

def show_reports():
    st.header("🌱 Garden Reports & Analytics")
    
    if not DB_CONNECTED:
        st.error("Database not connected")
        return
        
    try:
        plots = supabase.table('garden_plots').select("*").execute().data
        participants = supabase.table('participants').select("id, name, contact").execute().data
    except Exception as e:
        st.error(f"Error loading data: {e}")
        return
        
    # Create a lookup dictionary for resident names/phones
    participant_dict = {p['id']: p for p in participants}
    
    # Top Metrics
    total_plots = len(plots)
    occupied = len([p for p in plots if p.get('occupied')])
    paid = len([p for p in plots if p.get('occupied') and p.get('paid')])
    unpaid = len([p for p in plots if p.get('occupied') and not p.get('paid')])
    
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Plots", total_plots)
    c2.metric("🟩 Occupied", occupied)
    c3.metric("💲 Paid", paid)
    c4.metric("🤝 Unpaid / Pending", unpaid)
    
    st.divider()
    
    # Tabs for different garden reports
    tab1, tab2, tab3 = st.tabs(["💲 Unpaid Plots", "📅 Renewals Due Soon (30 Days)", "📋 All Occupied Plots"])
    
    with tab1:
        unpaid_list = [p for p in plots if p.get('occupied') and not p.get('paid')]
        if unpaid_list:
            data = []
            for p in unpaid_list:
                owner = participant_dict.get(p.get('user_id'), {})
                data.append({
                    "Block": p.get('block_name', 'N/A'),
                    "Plot": f"#{p.get('plot_number')}",
                    "Type": p.get('plot_type', 'N/A'),
                    "Resident": owner.get('name', 'Unknown'),
                    "Phone": mask_phone(owner.get('contact', 'N/A')),
                    "Renewal Date": p.get('renewal_due_date', 'N/A')
                })
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            if st.session_state.get('user_role') == 'admin':
                csv = df.to_csv(index=False).encode('utf-8')
                st.download_button("📥 Download Unpaid Plots CSV", csv, "unpaid_garden_plots.csv", "text/csv")
        else:
            st.success("🎉 All occupied plots are fully paid!")

    with tab2:
        today = datetime.now().date()
        future_date = today + timedelta(days=30)
        due_soon = []
        for p in plots:
            if p.get('occupied') and p.get('renewal_due_date'):
                try:
                    r_date = datetime.strptime(str(p['renewal_due_date'])[:10], "%Y-%m-%d").date()
                    if today <= r_date <= future_date:
                        owner = participant_dict.get(p.get('user_id'), {})
                        due_soon.append({
                            "Block": p.get('block_name', 'N/A'),
                            "Plot": f"#{p.get('plot_number')}",
                            "Resident": owner.get('name', 'Unknown'),
                            "Phone": mask_phone(owner.get('contact', 'N/A')),
                            "Renewal Date": p.get('renewal_due_date')
                        })
                except:
                    pass
        
        if due_soon:
            df = pd.DataFrame(due_soon).sort_values("Renewal Date")
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No renewals due in the next 30 days.")

    with tab3:
        occupied_list = [p for p in plots if p.get('occupied')]
        if occupied_list:
            data = []
            for p in occupied_list:
                owner = participant_dict.get(p.get('user_id'), {})
                data.append({
                    "Block": p.get('block_name', 'N/A'),
                    "Plot": f"#{p.get('plot_number')}",
                    "Type": p.get('plot_type', 'N/A'),
                    "Resident": owner.get('name', 'Unknown'),
                    "Paid": "✅ Yes" if p.get('paid') else "❌ No",
                    "Renewal Date": p.get('renewal_due_date', 'N/A')
                })
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True, hide_index=True)
            
            if st.session_state.get('user_role') == 'admin':
                csv = df.to_csv(index=False).encode('utf-8')
                st.download_button("📥 Download All Occupied Plots CSV", csv, "occupied_garden_plots.csv", "text/csv")