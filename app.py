import streamlit as st
import pandas as pd
import re
import ssl

# --- แก้ปัญหา SSL Certificate บนเครื่อง Mac ---
ssl._create_default_https_context = ssl._create_unverified_context

st.set_page_config(page_title="Antibiogram App", layout="wide")
st.title("🦠 Antibiogram & Empirical Therapy Selector")

# --- การตั้งค่า Google Sheets ---
SHEET_ID = "1knxS1FfvDeGgNs0KAITLDiLvSlBkDbm4W4CYrZXFN_c"
GID_BLOOD = "891177929" 
GID_URINE = "869700399"

@st.cache_data
def load_data(specimen_type):
    if specimen_type == "Blood":
        gid = GID_BLOOD
    elif specimen_type == "Urine":
        gid = GID_URINE
    else:
        return None, None
        
    csv_url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={gid}"
    
    # ใช้ header=2 เพื่อให้ดึงแถวที่ 3 (ชื่อยา) มาเป็นหัวตาราง
    df = pd.read_csv(csv_url, header=2)
    
    # *** พระเอกของเรา ***
    # บังคับเปลี่ยนชื่อคอลัมน์ B (index 1) ให้เป็น 'Organism' เสมอ ไม่ว่าต้นฉบับจะเขียนว่าอะไร
    col_organism = "Organism"
    df.rename(columns={df.columns[1]: col_organism}, inplace=True)
    
    # ตัดแถวที่เป็นค่าว่างในคอลัมน์ Organism ทิ้ง 
    # (วิธีนี้จะช่วยคัดเฉพาะ "แถวบน" ที่เป็นเปอร์เซ็นต์ % มาใช้ และทิ้ง "แถวล่าง" ที่เป็นวงเล็บจำนวน N)
    df = df.dropna(subset=[col_organism])
    
    # ดึงคอลัมน์ยา (เริ่มจากคอลัมน์ D คือ index 3 ไปจนถึง AH คือ 33)
    drug_columns = df.columns[3:34] 
    
    df_long = pd.melt(
        df, 
        id_vars=[col_organism], 
        value_vars=drug_columns, 
        var_name='Drug', 
        value_name='Raw_Value'
    )
    
    return df_long, col_organism

def parse_susceptibility(val):
    val_str = str(val).strip()
    if val_str == '-' or pd.isna(val) or val_str.lower() == 'nan' or val_str == '':
        return -1.0, "-"
    if val_str.upper() == 'R':
        return 0.0, "R"
        
    nums = re.findall(r'\d+\.?\d*', val_str)
    if nums:
        numeric_val = float(nums[0])
        return numeric_val, f"{numeric_val}%"
    else:
        return -1.0, val_str

# --- UI ---
selected_specimen = st.selectbox("1. เลือก Specimen", options=["-- กรุณาเลือก --", "Blood", "Urine"])

if selected_specimen != "-- กรุณาเลือก --":
    try:
        df, col_organism = load_data(selected_specimen)
        
        if df is not None and not df.empty:
            df[['Numeric_Value', 'Display_Value']] = df['Raw_Value'].apply(lambda x: pd.Series(parse_susceptibility(x)))
            
            # ลบช่องว่างส่วนเกินในชื่อเชื้อ
            df[col_organism] = df[col_organism].astype(str).str.strip()
            organisms = df[col_organism].unique()
            
            selected_organism = st.selectbox("2. เลือกเชื้อที่สงสัย (Organism)", options=["-- กรุณาเลือก --"] + list(organisms))
            
            if selected_organism != "-- กรุณาเลือก --":
                df_filtered = df[df[col_organism] == selected_organism]
                
                severities = ["No sepsis", "Sepsis", "Septic shock"]
                selected_severity = st.selectbox("3. เลือกระดับความรุนแรง (Severity)", options=["-- กรุณาเลือก --"] + severities)
                
                if selected_severity != "-- กรุณาเลือก --":
                    st.markdown(f"### 💊 ยาที่แนะนำสำหรับ {selected_organism} ({selected_specimen}) - {selected_severity}")
                    
                    if selected_severity == "No sepsis":
                        final_df = df_filtered[df_filtered['Numeric_Value'] >= 0]
                    elif selected_severity == "Sepsis":
                        final_df = df_filtered[df_filtered['Numeric_Value'] >= 80]
                    elif selected_severity == "Septic shock":
                        final_df = df_filtered[df_filtered['Numeric_Value'] >= 90]
                    
                    if not final_df.empty:
                        final_df = final_df.sort_values(by='Numeric_Value', ascending=False)
                        display_df = final_df[['Drug', 'Display_Value']].rename(columns={'Display_Value': '% Susceptibility'})
                        st.dataframe(display_df, use_container_width=True, hide_index=True)
                    else:
                        st.warning("⚠️ ไม่มีรายการยาที่ผ่านเกณฑ์ หรือเชื้อต้านทานยา (R)")
                        
    except Exception as e:
        st.error(f"เกิดข้อผิดพลาดในการโหลดข้อมูล: {e}")
