import streamlit as st
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import urllib.parse
import textwrap
import os
import random
import calendar
import requests
from datetime import datetime, timezone, timedelta
from google import genai
import gspread

# ==============================================================================
# 1. PAGE CONFIG & HIDE STREAMLIT / GITHUB SOURCE UI
# ==============================================================================
st.set_page_config(page_title="Rezone Solutions - Clinic Growth Suite", page_icon="🩺", layout="wide")

hide_streamlit_style = """
<style>
#MainMenu {visibility: hidden !important;}
header {visibility: hidden !important;}
footer {visibility: hidden !important;}
.stDeployButton {display: none !important;}
[data-testid="stToolbar"] {visibility: hidden !important;}
[data-testid="stDecoration"] {display: none !important;}
[data-testid="stStatusWidget"] {visibility: hidden !important;}
</style>
"""
st.markdown(hide_streamlit_style, unsafe_allow_html=True)

IST = timezone(timedelta(hours=5, minutes=30))

LOGO_PATH = None
for fname in ["logo.png", "logo.jpg", "logo.jpeg", "Logo.png", "Logo.jpg", "Logo.jpeg"]:
    if os.path.exists(fname):
        LOGO_PATH = fname
        break

# ==============================================================================
# 2. CLEAN DAY / MONTH / YEAR SELECTOR HELPER
# ==============================================================================
MONTH_NAMES = [
    "01 - Jan", "02 - Feb", "03 - Mar", "04 - Apr",
    "05 - May", "06 - Jun", "07 - Jul", "08 - Aug",
    "09 - Sep", "10 - Oct", "11 - Nov", "12 - Dec"
]

DEFAULT_SLOTS = [
    "09:30 AM", "10:00 AM", "10:30 AM", "11:00 AM", "11:30 AM", "12:00 PM", "12:30 PM",
    "05:00 PM", "05:30 PM", "06:00 PM", "06:30 PM", "07:00 PM", "07:30 PM", "08:00 PM", "08:30 PM"
]

def clear_date_picker(label, default_dt, key_prefix):
    st.markdown(f"**{label}**")
    d_col, m_col, y_col = st.columns([1, 1.3, 1.1])
    with y_col:
        years = list(range(2026, 2031))
        y_idx = years.index(default_dt.year) if default_dt.year in years else 0
        sel_year = st.selectbox("Year", years, index=y_idx, key=f"{key_prefix}_y", label_visibility="collapsed")
    with m_col:
        sel_month_str = st.selectbox("Month", MONTH_NAMES, index=default_dt.month - 1, key=f"{key_prefix}_m", label_visibility="collapsed")
        sel_month = int(sel_month_str.split(" - ")[0])
    with d_col:
        max_days = calendar.monthrange(sel_year, sel_month)[1]
        days = list(range(1, max_days + 1))
        d_idx = min(default_dt.day - 1, max_days - 1)
        sel_day = st.selectbox("Day", days, index=d_idx, key=f"{key_prefix}_d", label_visibility="collapsed")
    return datetime(sel_year, sel_month, sel_day).strftime("%d-%m-%Y")

# ==============================================================================
# 3. GOOGLE SHEETS MULTI-TAB DATABASE & SELF-HEALING ENGINE
# ==============================================================================
SHEET_ID = "1ouyOOe6HKY0fJW34EDaQy9OA80VJbZusliag53S9wp8"
LOG_COLUMNS = [
    "Date", "Clinic_ID", "Clinic_Name", "Action_Type",
    "Patient_Name", "Patient_Phone", "Treatment_Date",
    "Next_Appointment_Date", "Slot_Time", "Details"
]
MASTER_COLUMNS = [
    "clinic_id", "password", "name", "doctor",
    "specialty", "area", "address", "phone",
    "review_link", "map_link", "custom_templates"
]

DEFAULT_CLINICS = {
    "rezone": {
        "password": "rezone123",
        "name": "Rezone Solutions (Growth Partner)",
        "doctor": "Growth Specialist",
        "specialty": "Multi-Speciality",
        "area": "Coimbatore",
        "address": "Coimbatore, Tamil Nadu",
        "phone": "9876543210",
        "review_link": "https://g.page",
        "map_link": "https://google.com",
        "custom_templates": ""
    },
    "rspuram_clinic": {
        "password": "rs123",
        "name": "Sri Lakshmi Family Clinic",
        "doctor": "Dr. Karthik",
        "specialty": "Diabetes / General",
        "area": "RS Puram, Coimbatore",
        "address": "No. 14, DB Road, RS Puram, Coimbatore - 641002",
        "phone": "9842211223",
        "review_link": "https://g.page",
        "map_link": "https://google.com",
        "custom_templates": "Lab Report Ready | வணக்கம் {patient}, உங்கள் பரிசோதனை அறிக்கை (Lab Report) தயாராக உள்ளது. {doctor} அவர்களை சந்திக்க அழைக்கவும்: {phone}"
    },
    "saravanampatti_dental": {
        "password": "sd123",
        "name": "Kovai Smile Dental Care",
        "doctor": "Dr. Priya",
        "specialty": "Dental",
        "area": "Saravanampatti, Coimbatore",
        "address": "Sathy Road, Near KCT Tech Park, Saravanampatti, Coimbatore - 641035",
        "phone": "9843055667",
        "review_link": "https://g.page",
        "map_link": "https://google.com",
        "custom_templates": ""
    }
}

if "system_errors" not in st.session_state:
    st.session_state.system_errors = []

if "saved_entry_signature" not in st.session_state:
    st.session_state.saved_entry_signature = ""

def record_error(context, err):
    st.session_state.system_errors.append({
        "Time": datetime.now(IST).strftime("%Y-%m-%d %I:%M %p"),
        "Context": context,
        "Error": repr(err)
    })

@st.cache_resource
def get_gsheet_spreadsheet():
    if "gcp_service_account" not in st.secrets:
        return None
    try:
        client = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
        return client.open_by_key(SHEET_ID)
    except Exception as e:
        record_error("Google Sheet Connection", e)
        return None

def get_clinic_worksheet(tab_name, headers=LOG_COLUMNS):
    spreadsheet = get_gsheet_spreadsheet()
    if spreadsheet is None:
        return None
    try:
        try:
            ws = spreadsheet.worksheet(tab_name)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=tab_name, rows="1000", cols="12")
            ws.append_row(headers)
        return ws
    except Exception as e:
        record_error(f"Tab Access ({tab_name})", e)
        return None

def load_clinics_registry():
    if "clinics_registry" not in st.session_state:
        st.session_state.clinics_registry = DEFAULT_CLINICS.copy()
    
    ws = get_clinic_worksheet("clinics_master", headers=MASTER_COLUMNS)
    if ws is not None:
        try:
            records = ws.get_all_records()
            if not records:
                for cid, cinfo in DEFAULT_CLINICS.items():
                    ws.append_row([
                        cid, cinfo["password"], cinfo["name"], cinfo["doctor"],
                        cinfo["specialty"], cinfo["area"], cinfo["address"],
                        cinfo["phone"], cinfo["review_link"], cinfo["map_link"],
                        cinfo.get("custom_templates", "")
                    ])
                records = ws.get_all_records()
            
            loaded = {}
            for r in records:
                cid = str(r.get("clinic_id", "")).strip()
                if cid:
                    loaded[cid] = {
                        "password": str(r.get("password", "")),
                        "name": str(r.get("name", "")),
                        "doctor": str(r.get("doctor", "")),
                        "specialty": str(r.get("specialty", "General")),
                        "area": str(r.get("area", "")),
                        "address": str(r.get("address", "")),
                        "phone": str(r.get("phone", "")),
                        "review_link": str(r.get("review_link", "")),
                        "map_link": str(r.get("map_link", "")),
                        "custom_templates": str(r.get("custom_templates", ""))
                    }
            if "rezone" not in loaded:
                loaded["rezone"] = DEFAULT_CLINICS["rezone"]
            st.session_state.clinics_registry = loaded
        except Exception as e:
            record_error("Load Clinics Registry", e)
    return st.session_state.clinics_registry

def save_or_update_clinic_in_sheet(cid, cdata):
    st.session_state.clinics_registry[cid] = cdata
    if cid != "rezone":
        get_clinic_worksheet(cid, headers=LOG_COLUMNS)
        
    ws = get_clinic_worksheet("clinics_master", headers=MASTER_COLUMNS)
    if ws is not None:
        try:
            row_vals = [
                cid, cdata["password"], cdata["name"], cdata["doctor"],
                cdata["specialty"], cdata["area"], cdata["address"],
                cdata["phone"], cdata["review_link"], cdata["map_link"],
                cdata.get("custom_templates", "")
            ]
            cell = ws.find(cid)
            if cell:
                ws.update(f"A{cell.row}:K{cell.row}", [row_vals])
            else:
                ws.append_row(row_vals)
            return True
        except Exception as e:
            record_error(f"Save Clinic ({cid})", e)
    return False

def load_clinic_logs(clinic_id):
    ws = get_clinic_worksheet(clinic_id, headers=LOG_COLUMNS)
    if ws is not None:
        try:
            records = ws.get_all_records()
            if records:
                df = pd.DataFrame(records)
                for col in LOG_COLUMNS:
                    if col not in df.columns:
                        df[col] = ""
                return df
            return pd.DataFrame(columns=LOG_COLUMNS)
        except Exception as e:
            record_error(f"Load Logs ({clinic_id})", e)
    local_csv = f"{clinic_id}_backup_logs.csv"
    if os.path.exists(local_csv):
        df = pd.read_csv(local_csv)
        for col in LOG_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        return df
    return pd.DataFrame(columns=LOG_COLUMNS)

def load_all_clinics_logs(clinic_keys):
    all_dfs = []
    for cid in clinic_keys:
        df = load_clinic_logs(cid)
        if not df.empty:
            all_dfs.append(df)
    if all_dfs:
        return pd.concat(all_dfs, ignore_index=True)
    return pd.DataFrame(columns=LOG_COLUMNS)

def save_log(clinic_id, clinic_name, action_type, patient_name, patient_phone, treat_date, next_appt_date, slot_time, details):
    ist_now = datetime.now(IST).strftime("%Y-%m-%d %I:%M %p")
    row_values = [
        ist_now, clinic_id, clinic_name, action_type,
        patient_name, str(patient_phone), treat_date,
        next_appt_date, slot_time, details
    ]
    
    ws = get_clinic_worksheet(clinic_id, headers=LOG_COLUMNS)
    if ws is not None:
        try:
            existing_headers = ws.row_values(1)
            if not existing_headers:
                ws.append_row(LOG_COLUMNS)
            elif "Slot_Time" not in existing_headers:
                ws.update("A1:J1", [LOG_COLUMNS])
            ws.append_row(row_values)
        except Exception as e:
            record_error(f"Save Log ({clinic_id})", e)

    master_ws = get_clinic_worksheet("rezone_master_backup", headers=LOG_COLUMNS)
    if master_ws is not None:
        try:
            if not master_ws.row_values(1):
                master_ws.append_row(LOG_COLUMNS)
            master_ws.append_row(row_values)
            return
        except Exception:
            pass

    local_csv = f"{clinic_id}_backup_logs.csv"
    df = load_clinic_logs(clinic_id)
    new_row = pd.DataFrame([dict(zip(LOG_COLUMNS, row_values))])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(local_csv, index=False)

def update_appointment_in_sheet(clinic_id, patient_phone, old_date_str, new_date_str, new_slot_time=None, new_detail=None):
    ws = get_clinic_worksheet(clinic_id, headers=LOG_COLUMNS)
    updated_count = 0
    if ws is not None:
        try:
            headers = ws.row_values(1)
            if "Slot_Time" not in headers:
                ws.update("A1:J1", [LOG_COLUMNS])
            records = ws.get_all_records()
            for idx, r in enumerate(records, start=2):
                r_phone = "".join(filter(str.isdigit, str(r.get("Patient_Phone", ""))))[-10:]
                r_next = str(r.get("Next_Appointment_Date", "")).strip()
                if (old_date_str == "ANY" or r_next == old_date_str) and r_next not in ["", "N/A", "Cancelled"] and (patient_phone == "ALL" or r_phone == patient_phone):
                    ws.update_cell(idx, 8, new_date_str)
                    if new_slot_time:
                        ws.update_cell(idx, 9, new_slot_time)
                    if new_detail:
                        ws.update_cell(idx, 10, new_detail)
                    updated_count += 1
        except Exception as e:
            record_error("Appointment Update", e)
    return updated_count
# ==============================================================================
# 4. KEYWORD-BASED HEALTH INFOGRAPHIC POSTER
# ==============================================================================
def fetch_activity_illustration(keyword, specialty):
    seed = random.randint(1000, 999999)
    scene_desc = (
        f"3d pixar style cheerful medical infographic illustration showing everyday Indian people "
        f"practicing '{keyword}' ({specialty}), healthy diet food bowl, morning exercise, yoga, "
        f"bright clean pastel background, vibrant flat 3d vector style, no text, no watermark"
    )
    encoded_prompt = urllib.parse.quote(scene_desc)
    domain = "pollinations" + ".ai"
    url = f"https://image.{domain}/prompt/{encoded_prompt}?width=760&height=520&seed={seed}&nologo=true"
    
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=25)
        if response.status_code == 200 and len(response.content) > 5000:
            return response.content
    except Exception:
        pass
    return None

def draw_fallback_cute_icons(draw, keyword_title, accent_color):
    draw.rounded_rectangle([120, 285, 960, 765], radius=30, fill="#F0FDF4", outline=accent_color, width=4)
    draw.ellipse([180, 380, 360, 560], fill="#FEF3C7", outline="#F59E0B", width=5)
    draw.pieslice([210, 440, 330, 535], start=0, end=180, fill="#D97706")
    draw.ellipse([225, 420, 265, 460], fill="#16A34A")
    draw.ellipse([260, 415, 300, 455], fill="#22C55E")
    draw.ellipse([285, 425, 320, 460], fill="#EF4444")
    draw.text((205, 580), "HEALTHY DIET", fill="#92400E", font=ImageFont.load_default(size=22))

    draw.ellipse([450, 380, 630, 560], fill="#DBEAFE", outline="#2563EB", width=5)
    draw.ellipse([524, 405, 556, 437], fill="#1E40AF")
    draw.line([540, 437, 540, 490], fill="#1E40AF", width=7)
    draw.line([540, 452, 510, 470], fill="#1E40AF", width=6)
    draw.line([540, 452, 572, 438], fill="#1E40AF", width=6)
    draw.line([540, 490, 515, 525], fill="#1E40AF", width=6)
    draw.line([540, 490, 568, 520], fill="#1E40AF", width=6)
    draw.text((465, 580), "DAILY EXERCISE", fill="#1E3A8A", font=ImageFont.load_default(size=22))

    draw.ellipse([720, 380, 900, 560], fill="#FCE7F3", outline="#DB2777", width=5)
    draw.rectangle([796, 420, 824, 520], fill="#DB2777")
    draw.rectangle([760, 456, 860, 484], fill="#DB2777")
    draw.text((740, 580), "DOCTOR CARE", fill="#9D174D", font=ImageFont.load_default(size=22))

    draw.text((230, 670), f"DAILY WELLNESS GUIDE: {keyword_title.upper()[:28]}", fill=accent_color, font=ImageFont.load_default(size=28))

def build_infographic_poster_png(clinic, keyword_title, bullet_points_text, cta_text, accent_color, art_bytes):
    canvas = Image.new("RGB", (1080, 1320), color="#F1F5F9")
    draw = ImageDraw.Draw(canvas)
    
    draw.rectangle([0, 0, 1080, 165], fill=accent_color)
    font_xl = ImageFont.load_default(size=44)
    font_lg = ImageFont.load_default(size=34)
    font_md = ImageFont.load_default(size=29)
    font_sm = ImageFont.load_default(size=24)
    
    draw.text((45, 30), clinic["name"], fill="#FFFFFF", font=font_xl)
    draw.text((45, 98), f"{clinic['doctor']} • {clinic['specialty']} • {clinic['area']}", fill="#E0F2FE", font=font_sm)
    
    draw.rounded_rectangle([45, 185, 1035, 255], radius=16, fill="#0D9488")
    draw.text((70, 203), f"📌 {keyword_title.upper()}", fill="#FFFFFF", font=font_lg)

    if art_bytes:
        try:
            art_img = Image.open(io.BytesIO(art_bytes)).convert("RGB")
            art_img = art_img.resize((760, 500))
            canvas.paste(art_img, (160, 275))
        except Exception:
            art_bytes = None
            
    if not art_bytes:
        draw_fallback_cute_icons(draw, keyword_title, accent_color)

    draw.rounded_rectangle([45, 795, 1035, 1205], radius=24, fill="#FFFFFF", outline=accent_color, width=4)
    draw.text((75, 815), "✅ DAILY SELF-CARE & DIET CHECKLIST:", fill=accent_color, font=font_sm)
    
    raw_lines = [line.strip() for line in bullet_points_text.split("\n") if line.strip()]
    y_cursor = 865
    for item in raw_lines[:4]:
        clean_item = item.lstrip("-•*1234. ")
        wrapped = textwrap.wrap(f"• {clean_item}", width=54)
        for w_line in wrapped[:2]:
            draw.text((75, y_cursor), w_line, fill="#1E293B", font=font_md)
            y_cursor += 38
        y_cursor += 12
    
    draw.rectangle([0, 1230, 1080, 1320], fill=accent_color)
    draw.text((45, 1258), f"📞 {cta_text}", fill="#FFFFFF", font=font_md)
    
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()

st.markdown("""
<style>
    .hero-banner {
        background: linear-gradient(135deg, #0A192F 0%, #0F4C81 55%, #008080 100%);
        padding: 24px 28px;
        border-radius: 16px;
        color: white;
        box-shadow: 0 8px 20px rgba(10, 25, 47, 0.25);
        margin-bottom: 20px;
    }
    .hero-banner h1 { margin: 0; font-size: 26px; font-weight: 700; color: #FFFFFF; }
    .hero-banner p { margin: 6px 0 0 0; font-size: 15px; color: #E0F2FE; }
    .stat-card {
        background: #FFFFFF;
        border-radius: 14px;
        padding: 16px 20px;
        border-left: 5px solid #0F4C81;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
        margin-bottom: 14px;
    }
    .stat-card.teal { border-left-color: #0D9488; }
    .stat-card.amber { border-left-color: #F59E0B; }
    .stat-card.purple { border-left-color: #7C3AED; }
    .stat-title { font-size: 12px; text-transform: uppercase; letter-spacing: 0.5px; color: #6B7280; font-weight: 600; }
    .stat-val { font-size: 22px; font-weight: 700; color: #111827; margin-top: 4px; }
    [data-testid="stImage"] img { border-radius: 18px; box-shadow: 0 6px 18px rgba(0, 0, 0, 0.18); }
    .stButton>button, .stDownloadButton>button { border-radius: 10px; font-weight: 600; padding: 10px 18px; }
</style>
""", unsafe_allow_html=True)

CLINICS = load_clinics_registry()

for key in ["ai_generated_tips", "ai_cartoon_bytes", "final_poster_bytes", "logged_in_user", "ready_chat"]:
    if key not in st.session_state:
        st.session_state[key] = "" if key == "ai_generated_tips" else None

if st.session_state.logged_in_user is None:
    if LOGO_PATH:
        c_l1, c_l2, c_l3 = st.columns([1.4, 1, 1.4])
        with c_l2:
            st.image(LOGO_PATH, use_container_width=True)

    st.markdown("""
    <div class="hero-banner" style="text-align: center;">
        <h1>🩺 Rezone Solutions — Clinic Growth & Patient Retention Suite</h1>
        <p>Coimbatore Healthcare Growth Portal • Automated Reviews, Reminders & AI Health Infographics</p>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 1.3])
    with col1:
        with st.form("login_form"):
            st.subheader("🔐 Portal Login")
            username = st.text_input("Clinic ID / Partner ID")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Login", type="primary", use_container_width=True):
                CLINICS = load_clinics_registry()
                if username in CLINICS and CLINICS[username]["password"] == password:
                    st.session_state.logged_in_user = username
                    st.session_state.ready_chat = None
                    st.session_state.saved_entry_signature = ""
                    st.rerun()
                else:
                    st.error("Invalid Username or Password!")
    with col2:
        st.info("""
        **Portal Access:**
        * Enter your registered **Clinic ID** and **Password** provided by **Rezone Solutions, Coimbatore**.
        * Supports Mobile App, Laptop Web & Desktop Reception Systems.
        """)
    st.stop()

current_user = st.session_state.logged_in_user
is_partner = (current_user == "rezone")
client_keys = [k for k in CLINICS.keys() if k != "rezone"]

if LOGO_PATH:
    st.sidebar.image(LOGO_PATH, use_container_width=True)

st.sidebar.title("🏥 Rezone Solutions")
if is_partner:
    st.sidebar.caption("🤝 Growth Partner Admin Desk")
    selected_key = st.sidebar.selectbox(
        "Supporting Clinic:",
        options=client_keys if client_keys else ["rezone"],
        format_func=lambda x: CLINICS[x]["name"]
    )
    if get_gsheet_spreadsheet() is not None:
        st.sidebar.success(f"☁️ Cloud Sync: ACTIVE (Tab: {selected_key})")
    else:
        st.sidebar.warning("⚠️ Local Storage Mode")
else:
    st.sidebar.caption("👩‍⚕️ Clinic Reception Desk")
    selected_key = current_user
    if get_gsheet_spreadsheet() is not None:
        st.sidebar.success("☁️ Cloud Backup: Connected")

clinic = CLINICS[selected_key]
st.sidebar.info(f"Active: **{clinic['name']}**\n\n👨‍⚕️ {clinic['doctor']}\n🏥 {clinic['specialty']}\n📍 {clinic['area']}")

if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.ready_chat = None
    st.session_state.saved_entry_signature = ""
    st.rerun()

clinic_logs = load_clinic_logs(selected_key)

st.markdown(f"""
<div class="hero-banner">
    <h1>📍 {clinic['name']} — {'Clinic Growth & Admin Portal' if is_partner else 'Reception Patient Communication Desk'}</h1>
    <p>👨‍⚕️ {clinic['doctor']} • {clinic['specialty']} • {clinic['area']}</p>
</div>
""", unsafe_allow_html=True)

reviews_sent = len(clinic_logs[clinic_logs["Action_Type"] == "Review Request"]) if not clinic_logs.empty else 0
reminders_sent = len(clinic_logs[clinic_logs["Action_Type"] == "Appointment Reminder"]) if not clinic_logs.empty else 0
seo_tasks = len(clinic_logs[clinic_logs["Action_Type"].isin(["SEO Poster Created", "Review Reply Generated"])]) if not clinic_logs.empty else 0

k1, k2, k3, k4 = st.columns(4)
with k1:
    st.markdown(f'<div class="stat-card"><div class="stat-title">Consultant</div><div class="stat-val" style="font-size:18px;">{clinic["doctor"]}</div></div>', unsafe_allow_html=True)
with k2:
    st.markdown(f'<div class="stat-card teal"><div class="stat-title">Review Requests</div><div class="stat-val">{reviews_sent}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="stat-card amber"><div class="stat-title">Follow-Up Reminders</div><div class="stat-val">{reminders_sent}</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="stat-card purple"><div class="stat-title">Growth Tasks</div><div class="stat-val">{seo_tasks}</div></div>', unsafe_allow_html=True)
if not is_partner:
    r_tab1, r_tab2, r_tab3, r_tab4 = st.tabs([
        "📲 Patient Follow-Up & Communication",
        "📅 Tomorrow's Schedule & Slot Edit",
        "🤖 Free WhatsApp Chatbot Setup",
        "⚙️ Hospital Profile & Custom Templates"
    ])

    with r_tab1:
        st.subheader("📲 Patient Review, Follow-Up & Appointment Desk")
        st.caption("Send updates via WhatsApp, Direct Call, or SMS. Saves once per patient to prevent duplicate entries.")
        
        c1, c2 = st.columns(2)
        with c1:
            p_name = st.text_input("Patient Name (நோயாளி பெயர்)", placeholder="e.g., Jothi")
            p_phone = st.text_input("Patient Mobile Number (10 digits)", placeholder="e.g., 9442925514")
            t_date_str = clear_date_picker("Treatment Date (சிகிச்சை எடுத்த தேதி)", datetime.now(IST), "treat_dt")
            
        with c2:
            clean_digits = "".join(filter(str.isdigit, p_phone))
            has_existing_appt = False
            existing_appt_date = ""
            existing_slot = ""
            if len(clean_digits) >= 10 and not clinic_logs.empty and "Patient_Phone" in clinic_logs.columns:
                p_last10 = clean_digits[-10:]
                matched_rows = clinic_logs[
                    (clinic_logs["Patient_Phone"].astype(str).str.contains(p_last10, na=False)) &
                    (~clinic_logs["Next_Appointment_Date"].astype(str).isin(["", "N/A", "Cancelled", "nan"]))
                ]
                if not matched_rows.empty:
                    has_existing_appt = True
                    existing_appt_date = str(matched_rows.iloc[-1]["Next_Appointment_Date"])
                    existing_slot = str(matched_rows.iloc[-1].get("Slot_Time", ""))

            spec = clinic.get("specialty", "General")
            if "Dental" in spec:
                base_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. 6-Month Dental Checkup & Scaling Reminder"
                ]
            elif "Ortho" in spec or "Physio" in spec:
                base_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Ortho / Physiotherapy Next Sitting Reminder"
                ]
            elif "Diabetes" in spec:
                base_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Monthly Sugar Checkup & Lab Follow-up Reminder"
                ]
            elif "Pediatric" in spec:
                base_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Pediatric Vaccination Due Reminder"
                ]
            else:
                base_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Routine Checkup / Lab Report Follow-up Reminder",
                    "3. Ortho / Physiotherapy Next Sitting Reminder",
                    "4. Pediatric Vaccination Due Reminder"
                ]

            custom_map = {}
            raw_custom = clinic.get("custom_templates", "").strip()
            if raw_custom:
                for line in raw_custom.split("\n"):
                    if "|" in line:
                        t_title, t_body = line.split("|", 1)
                        label = f"Custom: {t_title.strip()}"
                        base_opts.append(label)
                        custom_map[label] = t_body.strip()

            if has_existing_appt:
                base_opts.append(f"❌ Appointment Cancelled (Scheduled: {existing_appt_date})")
                st.info(f"📅 Active Appointment Found on **{existing_appt_date}** ({existing_slot}) — Cancellation enabled.")

            rem_type = st.selectbox("Select Communication Purpose", base_opts)
            
            is_cancel_mode = rem_type.startswith("❌ Appointment Cancelled")
            schedule_next = st.checkbox(
                "Set Next Appointment Date & Slot? (Alerts 1 day before in Schedule Tab)",
                value=(not is_cancel_mode),
                disabled=is_cancel_mode
            )
            if schedule_next and not is_cancel_mode:
                n_date_str = clear_date_picker("Next Appointment Date", datetime.now(IST) + timedelta(days=7), "next_dt")
                s_col1, s_col2 = st.columns([1.2, 1])
                with s_col1:
                    chosen_slot = st.selectbox("Select Appointment Slot Time", DEFAULT_SLOTS + ["Custom Time..."], index=2)
                with s_col2:
                    if chosen_slot == "Custom Time...":
                        slot_time_str = st.text_input("Enter Custom Time", value="10:15 AM")
                    else:
                        slot_time_str = chosen_slot
            else:
                n_date_str = "Cancelled" if is_cancel_mode else "N/A"
                slot_time_str = "-"

        hosp_address = clinic.get("address", clinic["area"])
        hosp_map = clinic.get("map_link", "https://google.com")

        if rem_type.startswith("1."):
            action_category = "Review Request"
            msg = (
                f"வணக்கம் *{p_name}*, 🙏\n\n"
                f"*{t_date_str}* அன்று *{clinic['name']}*-க்கு வருகை தந்து *{clinic['doctor']}* அவர்களிடம் சிகிச்சை / ஆலோசனை பெற்றதற்கு மிக்க நன்றி. "
                f"உங்கள் உடல்நலம் விரைவில் பூரண குணமடைய வாழ்த்துக்கள்!\n\n"
                f"எங்கள் மருத்துவச் சேவை திருப்தி அளித்திருந்தால், கீழே உள்ள லிங்க்கை கிளிக் செய்து உங்கள் *5-Star Review*-ஐப் பகிருமாறு கேட்டுக்கொள்கிறோம்:\n"
                f"👉 *Review Link:* {clinic['review_link']}\n\n"
                f"📍 *மருத்துவமனை முகவரி:* {hosp_address}\n"
                f"🗺️ *Google Maps:* {hosp_map}\n"
                f"📞 *தொடர்புக்கு:* {clinic['phone']}\n\n"
                f"நன்றி! — *{clinic['name']}*"
            )
        elif is_cancel_mode:
            action_category = "Appointment Cancelled"
            msg = (
                f"வணக்கம் *{p_name}*, 🙏\n\n"
                f"*{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் *{existing_appt_date}* அப்பாயிண்ட்மெண்ட் ரத்து செய்யப்பட்டுள்ளது (Appointment Cancelled) என்பதைத் தெரிவித்துக்கொள்கிறோம்.\n\n"
                f"புதிய தேதிக்கு முன்பதிவு செய்ய அழைக்கவும்: *{clinic['phone']}*\n"
                f"நன்றி! — *{clinic['name']}*"
            )
        elif rem_type in custom_map:
            action_category = "Custom Update"
            raw_body = custom_map[rem_type]
            msg = (
                raw_body.replace("{patient}", p_name)
                .replace("{doctor}", clinic["doctor"])
                .replace("{clinic}", clinic["name"])
                .replace("{phone}", clinic["phone"])
                .replace("{date}", t_date_str)
                .replace("{next_date}", n_date_str)
                .replace("{slot}", slot_time_str)
                .replace("{address}", hosp_address)
            )
        else:
            action_category = "Appointment Reminder"
            msg = (
                f"வணக்கம் *{p_name}*, 🙏\n\n"
                f"*{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் அடுத்த பரிசோதனை / சிகிச்சை (*{rem_type[3:]}*) "
                f"*{n_date_str}* அன்று *{slot_time_str}* மணிக்கு திட்டமிடப்பட்டுள்ளது.\n\n"
                f"📍 *மருத்துவமனை முகவரி:* {hosp_address}\n"
                f"🗺️ *Google Maps:* {hosp_map}\n"
                f"📞 முன்பதிவு / நேர மாற்றத்திற்கு அழைக்கவும்: *{clinic['phone']}*\n\n"
                f"நன்றி! — *{clinic['name']}*"
            )

        st.text_area("Message Preview (Editable if needed):", value=msg, height=180, key="msg_preview_box")

        if p_name and len(clean_digits) >= 10:
            p_last10 = clean_digits[-10:]
            clean_phone = "91" + p_last10
            encoded_msg = urllib.parse.quote(msg)
            universal_wa_url = "https://api." + "whatsapp.com" + "/send?phone=" + clean_phone + "&text=" + encoded_msg
            sms_url = f"sms:+91{p_last10}?body={encoded_msg}"
            call_url = f"tel:+91{p_last10}"

            current_sig = f"{selected_key}_{p_name.strip().lower()}_{p_last10}_{rem_type}_{t_date_str}_{n_date_str}_{slot_time_str}"
            already_saved = (st.session_state.saved_entry_signature == current_sig)

            if already_saved:
                st.button("✅ Already Saved to Log (Change Patient to Enable Again)", disabled=True, use_container_width=True)
            else:
                if st.button(f"💾 Save Log & Prepare Communication for {p_name}", type="primary", use_container_width=True):
                    if is_cancel_mode:
                        update_appointment_in_sheet(selected_key, p_last10, existing_appt_date, "Cancelled", "-", "Appointment Cancelled by Reception")
                    save_log(selected_key, clinic["name"], action_category, p_name, p_last10, t_date_str, n_date_str, slot_time_str, rem_type)
                    st.session_state.saved_entry_signature = current_sig
                    st.session_state.ready_chat = {
                        "name": p_name,
                        "phone": p_last10,
                        "wa_url": universal_wa_url,
                        "sms_url": sms_url,
                        "call_url": call_url
                    }
                    st.rerun()

            if st.session_state.ready_chat and st.session_state.ready_chat.get("phone") == p_last10:
                rc = st.session_state.ready_chat
                safe_wa = rc.get("wa_url", universal_wa_url)
                safe_call = rc.get("call_url", call_url)
                safe_sms = rc.get("sms_url", sms_url)
                
                st.success(f"✅ Log Registered Once! Choose how you want to reach **{rc.get('name', p_name)}**:")
                b_wa, b_call, b_sms = st.columns(3)
                with b_wa:
                    st.link_button("💬 Send WhatsApp", safe_wa, type="primary", use_container_width=True)
                with b_call:
                    st.link_button("📞 Direct Call", safe_call, use_container_width=True)
                with b_sms:
                    st.link_button("✉️ Send SMS", safe_sms, use_container_width=True)
        else:
            st.warning("Enter Patient Name and 10-digit Mobile Number above.")

        st.divider()
        st.subheader("📋 Recent Sent History")
        if not clinic_logs.empty:
            st.dataframe(clinic_logs[["Date", "Action_Type", "Patient_Name", "Patient_Phone", "Treatment_Date", "Next_Appointment_Date", "Slot_Time"]].iloc[::-1].head(15), use_container_width=True)

    with r_tab2:
        st.subheader("📅 Next-Day Appointment Schedule, Slot Timing Edit & Rescheduler")
        view_date_str = clear_date_picker("Select Schedule Date (Default: Tomorrow)", datetime.now(IST) + timedelta(days=1), "sched_dt")

        if not clinic_logs.empty and "Next_Appointment_Date" in clinic_logs.columns:
            due_patients = clinic_logs[clinic_logs["Next_Appointment_Date"].astype(str).str.strip() == view_date_str]
        else:
            due_patients = pd.DataFrame()

        st.markdown(f"### 🔔 Patients Scheduled for **{view_date_str}** ({len(due_patients)} Patients)")

        with st.expander("🚨 Doctor Unavailable / Leave? Bulk Shift All Appointments"):
            b_new_str = clear_date_picker("Select New Date for All Patients", datetime.now(IST) + timedelta(days=3), "bulk_dt")
            if st.button("🔄 Shift All Appointments to New Date"):
                count = update_appointment_in_sheet(selected_key, "ALL", view_date_str, b_new_str)
                st.success(f"Updated {count} appointments from {view_date_str} to {b_new_str}!")
                st.rerun()

        if not due_patients.empty:
            for idx, row in due_patients.iterrows():
                pat_name = str(row.get("Patient_Name", "Patient"))
                pat_phone = "".join(filter(str.isdigit, str(row.get("Patient_Phone", ""))))[-10:]
                cur_slot = str(row.get("Slot_Time", "10:00 AM"))
                if not cur_slot or cur_slot in ["-", "nan"]:
                    cur_slot = "10:00 AM"
                
                with st.container(border=True):
                    c_det, c_wa, c_call, c_res = st.columns([2.3, 1, 1, 1.5])
                    with c_det:
                        st.markdown(f"**👤 {pat_name}** | 📱 `{pat_phone}` | ⏰ **Slot: `{cur_slot}`**")
                        st.caption(f"Last Visit: {row.get('Treatment_Date', '-')} | {row.get('Details', '')}")
                    
                    with c_wa:
                        rem_msg = (
                            f"வணக்கம் *{pat_name}*, 🙏\n"
                            f"நாளை (*{view_date_str}*) *{cur_slot}* மணிக்கு *{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் அப்பாயிண்ட்மெண்ட் உள்ளது என்பதை நினைவூட்டுகிறோம்.\n"
                            f"📍 *முகவரி:* {hosp_address}\n"
                            f"🗺️ *Maps:* {hosp_map}\n"
                            f"📞 தொடர்புக்கு: *{clinic['phone']}*"
                        )
                        wa_url = "https://api." + "whatsapp.com" + f"/send?phone=91{pat_phone}&text={urllib.parse.quote(rem_msg)}"
                        st.link_button("💬 WhatsApp", wa_url, type="primary", use_container_width=True)
                    
                    with c_call:
                        st.link_button("📞 Call", f"tel:+91{pat_phone}", use_container_width=True)
                    
                    with c_res:
                        with st.popover("⏰ Edit Slot / Date"):
                            ns_str = clear_date_picker("Date (Keep same to edit only slot)", datetime.now(IST) + timedelta(days=1), f"res_{idx}")
                            edit_slot = st.text_input("Edit Slot Timing", value=cur_slot, key=f"slot_ed_{idx}")
                            if st.button("💾 Update Date & Slot", key=f"btn_res_{idx}"):
                                update_appointment_in_sheet(selected_key, pat_phone, view_date_str, ns_str, new_slot_time=edit_slot)
                                st.success(f"Updated to {ns_str} at {edit_slot}!")
                            
                            resch_msg = (
                                f"வணக்கம் *{pat_name}*, 🙏\n\n"
                                f"*{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் அப்பாயிண்ட்மெண்ட் நேரம்/தேதி "
                                f"*{ns_str}* அன்று *{edit_slot}* மணிக்கு மாற்றியமைக்கப்பட்டுள்ளது (Updated Slot).\n\n"
                                f"📍 *முகவரி:* {hosp_address}\n"
                                f"📞 சந்தேகங்களுக்கு அழைக்கவும்: *{clinic['phone']}*\n"
                                f"நன்றி! — *{clinic['name']}*"
                            )
                            res_wa_url = "https://api." + "whatsapp.com" + f"/send?phone=91{pat_phone}&text={urllib.parse.quote(resch_msg)}"
                            st.link_button("📲 Send Updated Slot on WhatsApp", res_wa_url, type="primary")
        else:
            st.info(f"No appointments scheduled for {view_date_str}.")

    with r_tab3:
        st.subheader("🤖 100% Free WhatsApp Auto-Chatbot Setup (Zero Cost / Freeware)")
        st.info("""
        **How Free WhatsApp Chatbot Works (₹0 Monthly Fee):**
        Install the free **WhatsApp Business App** on your clinic phone, go to **Business Tools**, and copy-paste these 3 auto-reply scripts generated for your hospital!
        """)

        c_bot1, c_bot2 = st.columns(2)
        with c_bot1:
            st.markdown("#### 1️⃣ Greeting Message (Auto-Reply when Patient sends 'Hi')")
            greeting_script = (
                f"வணக்கம்! 🙏 *{clinic['name']}*-க்கு அன்புடன் வரவேற்கிறோம்.\n\n"
                f"👨‍⚕️ *மருத்துவர்:* {clinic['doctor']} ({clinic['specialty']})\n"
                f"🕒 *நேரம்:* காலை 9:30 – மதியம் 1:30 | மாலை 5:30 – இரவு 9:00\n"
                f"📍 *முகவரி:* {hosp_address}\n"
                f"🗺️ *Location:* {hosp_map}\n\n"
                f"உடனடி முன்பதிவிற்கு (Appointment) கீழே உள்ள எண்ணை அழுத்தவும் அல்லது உங்கள் பெயரை அனுப்பவும்:\n"
                f"👉 1️⃣ New Appointment Booking\n"
                f"👉 2️⃣ Lab Report / Follow-up\n"
                f"👉 3️⃣ Emergency Contact: {clinic['phone']}"
            )
            st.text_area("Copy & Paste into WhatsApp Business -> Greeting Message:", value=greeting_script, height=250)

        with c_bot2:
            st.markdown("#### 2️⃣ Away Message (Auto-Reply after Clinic Hours / Sunday)")
            away_script = (
                f"வணக்கம்! தற்போது *{clinic['name']}* ஆலோசனை நேரம் முடிந்துவிட்டது.\n\n"
                f"நாளை காலை 9:30 மணிக்கு எங்கள் ரிசப்ஷன் குழு உங்களைத் தொடர்பு கொண்டு அப்பாயிண்ட்மெண்ட் உறுதி செய்யும். "
                f"அவசரத் தொடர்புக்கு அழைக்கவும்: *{clinic['phone']}*\n\n"
                f"நன்றி! — *{clinic['name']}*"
            )
            st.text_area("Copy & Paste into WhatsApp Business -> Away Message:", value=away_script, height=130)

            st.markdown("#### 3️⃣ Quick Reply Shortcuts (Type `/book` or `/review`)")
            quick_script = (
                f"Shortcut `/book` -> வணக்கம்! அப்பாயிண்ட்மெண்ட் பதிவு செய்ய உங்கள் பெயர், வயது மற்றும் விரும்பும் நேரத்தை (Morning / Evening) அனுப்பவும்.\n\n"
                f"Shortcut `/review` -> நன்றி! எங்கள் சேவை குறித்த உங்கள் 5-Star கருத்தை இங்கே பகிரவும்: {clinic['review_link']}"
            )
            st.text_area("Copy & Paste into WhatsApp Business -> Quick Replies:", value=quick_script, height=110)

    with r_tab4:
        st.subheader("⚙️ Hospital Profile & Custom Message Templates")
        with st.form("rec_profile_form"):
            u_name = st.text_input("Hospital / Clinic Name", value=clinic["name"])
            u_doc = st.text_input("Doctor Name", value=clinic["doctor"])
            u_addr = st.text_area("Full Hospital Address", value=clinic.get("address", ""))
            u_phone = st.text_input("Clinic Contact Phone", value=clinic["phone"])
            u_rev = st.text_input("Google Review Link", value=clinic["review_link"])
            u_map = st.text_input("Google Maps Location Link", value=clinic.get("map_link", ""))
            
            st.markdown("---")
            st.markdown("#### ✍️ Create Your Own Manual Message Templates")
            st.caption("Format: `Template Title | Message Text` (One per line). Tags: `{patient}`, `{doctor}`, `{clinic}`, `{phone}`, `{date}`, `{next_date}`, `{slot}`")
            u_custom = st.text_area(
                "Custom Templates (Appears in Tab 1 Dropdown automatically):",
                value=clinic.get("custom_templates", ""),
                height=120,
                placeholder="Lab Report Ready | வணக்கம் {patient}, உங்கள் Lab Report தயாராக உள்ளது. தொடர்புக்கு: {phone}"
            )
            
            if st.form_submit_button("💾 Save Clinic Details & Templates", type="primary"):
                updated_data = clinic.copy()
                updated_data.update({
                    "name": u_name, "doctor": u_doc, "address": u_addr,
                    "phone": u_phone, "review_link": u_rev, "map_link": u_map,
                    "custom_templates": u_custom
                })
                save_or_update_clinic_in_sheet(selected_key, updated_data)
                st.success("Saved! Your hospital details and custom templates are ready.")
                st.rerun()

else:
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Clinic Progress & Reports",
        "🎨 Health Infographic Poster",
        "📱 Review QR Code",
        "⭐ 1-Click Review Reply",
        "🛠️ Admin: Add Clinic & Error Fixer"
    ])

    with tab1:
        st.subheader(f"📈 Monthly Growth Report — {clinic['name']}")
        all_logs_df = load_all_clinics_logs(client_keys)
        if not all_logs_df.empty:
            st.markdown("#### 🏥 Partner Clinics Summary")
            summary_df = all_logs_df.groupby(["Clinic_Name", "Action_Type"]).size().unstack(fill_value=0)
            st.dataframe(summary_df, use_container_width=True)

        st.markdown(f"#### 📋 Detailed Patient & Growth Log ({clinic['name']})")
        if not clinic_logs.empty:
            st.dataframe(clinic_logs.iloc[::-1], use_container_width=True)
            csv_data = clinic_logs.to_csv(index=False).encode("utf-8")
            st.download_button(
                label=f"⬇️ Download {clinic['name']} Monthly Growth Report (CSV)",
                data=csv_data,
                file_name=f"{selected_key}_growth_report.csv",
                mime="text/csv",
                type="primary"
            )
        else:
            st.info(f"No patient logs recorded yet in tab '{selected_key}'.")

    with tab2:
        st.subheader("🎨 One-Word Health Infographic Poster (Diet, Exercise & Cute Icons)")
        col_p1, col_p2 = st.columns([1.1, 1])
        with col_p1:
            st.info(f"Specialty: **{clinic['specialty']}** ({clinic['doctor']})")
            topic_keyword = st.text_input(
                "🔍 Enter Topic Keyword (எ.கா: Diabetes, Dental, Back Pain)",
                value="Diabetes" if "Diabetes" in clinic["specialty"] else "Dental Care"
            )
            default_bullets = (
                "Eat high-fiber foods like millets, greens, and legumes daily\n"
                "Walk briskly or do yoga for 30 minutes every morning\n"
                "Avoid sugary drinks, refined flour, and late-night snacks"
            )
            poster_bullets = st.text_area(
                "📋 3 Actionable Diet / Exercise Tips:",
                value=st.session_state.ai_generated_tips if st.session_state.ai_generated_tips else default_bullets,
                height=115
            )
            poster_cta = st.text_input("Clinic Contact Footer", value=f"Appointments: {clinic['phone']} | {clinic['area']}")
            accent_color = st.color_picker("Card Accent Color", "#0F4C81")

            if st.button("🪄 Generate Smart Poster from Keyword", type="primary", use_container_width=True):
                with st.spinner(f"Creating diet & exercise infographic for '{topic_keyword}'..."):
                    generated_text = poster_bullets
                    if "GEMINI_API_KEY" in st.secrets:
                        try:
                            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                            tip_prompt = (
                                f"Create exactly 3 short, practical patient self-care bullet points for the topic: '{topic_keyword}' "
                                f"(Clinic specialty: {clinic['specialty']}). Focus on Indian diet foods to eat, daily exercise, and one habit to avoid. "
                                f"Each bullet point must be 10 to 14 words long, starting with an action verb (Eat, Walk, Avoid, Brush, Practice). "
                                f"Output ONLY the 3 lines without numbers or emojis."
                            )
                            tip_res = client.models.generate_content(model="gemini-2.5-flash", contents=tip_prompt)
                            generated_text = tip_res.text.strip()
                            st.session_state.ai_generated_tips = generated_text
                        except Exception as e:
                            record_error("Gemini Poster Tips", e)

                    art_bytes = fetch_activity_illustration(topic_keyword, clinic["specialty"])
                    if art_bytes:
                        st.session_state.ai_cartoon_bytes = art_bytes
                    
                    final_png = build_infographic_poster_png(
                        clinic, topic_keyword, generated_text, poster_cta, accent_color, st.session_state.ai_cartoon_bytes
                    )
                    st.session_state.final_poster_bytes = final_png
                    save_log(selected_key, clinic["name"], "SEO Poster Created", "-", "-", datetime.now(IST).strftime("%d-%m-%Y"), "N/A", "-", topic_keyword[:50])
                    st.rerun()

            if st.button("🔄 Update Poster with Edited Tips", use_container_width=True):
                final_png = build_infographic_poster_png(
                    clinic, topic_keyword, poster_bullets, poster_cta, accent_color, st.session_state.ai_cartoon_bytes
                )
                st.session_state.final_poster_bytes = final_png
                st.rerun()

        with col_p2:
            if st.session_state.final_poster_bytes:
                st.image(st.session_state.final_poster_bytes, caption="Generated Google Maps Health Infographic", use_container_width=True)
                st.download_button(
                    "⬇️ Download Poster (PNG)",
                    data=st.session_state.final_poster_bytes,
                    file_name=f"{selected_key}_health_poster.png",
                    mime="image/png",
                    type="primary",
                    use_container_width=True
                )

    with tab3:
        st.subheader("📱 Reception Desk Google Review QR Stand")
        rev_url = st.text_input("Google Review Link", value=clinic["review_link"])
        if st.button("Generate Printable QR Stand", type="primary"):
            qr = qrcode.QRCode(version=1, box_size=12, border=4)
            qr.add_data(rev_url)
            qr.make(fit=True)
            qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
            
            card = Image.new("RGB", (600, 800), color="#FFFFFF")
            draw = ImageDraw.Draw(card)
            draw.rectangle([20, 20, 580, 780], outline="#0F4C81", width=8)
            draw.text((45, 55), clinic["name"][:30], fill="#0F4C81", font=ImageFont.load_default(size=32))
            draw.text((45, 110), "Scan to Rate Us 5 Stars on Google!", fill="#111827", font=ImageFont.load_default(size=24))
            card.paste(qr_img.resize((420, 420)), (90, 180))
            draw.text((75, 640), f"Consultant: {clinic['doctor']}", fill="#374151", font=ImageFont.load_default(size=24))
            draw.text((75, 685), f"Phone: {clinic['phone']}", fill="#374151", font=ImageFont.load_default(size=24))
            
            buf_qr = io.BytesIO()
            card.save(buf_qr, format="PNG")
            st.image(buf_qr.getvalue(), width=300)
            st.download_button("⬇️ Download QR Stand (PNG)", data=buf_qr.getvalue(), file_name=f"{selected_key}_qr_stand.png", mime="image/png")

    with tab4:
        st.subheader("⭐ 1-Click Google Review Reply Generator")
        r_pat = st.text_input("Patient / Reviewer Name", placeholder="e.g., Suresh")
        r_sent = st.radio("Review Sentiment", ["Positive (5-Star)", "Neutral (3-4 Star)", "Negative (1-2 Star)"], horizontal=True)
        if r_sent.startswith("Positive"):
            rep = f"மிக்க நன்றி {r_pat}! {clinic['name']}-ன் சிகிச்சையும், {clinic['doctor']} அவர்களின் ஆலோசனையும் உங்களுக்குத் திருப்தி அளித்ததில் மிக்க மகிழ்ச்சி. {clinic['area']} மக்களுக்கு எப்போதும் சிறந்த சேவை வழங்க நாங்கள் கடமைப்பட்டுள்ளோம்!"
        elif r_sent.startswith("Neutral"):
            rep = f"உங்கள் நேரத்தை ஒதுக்கி கருத்து தெரிவித்ததற்கு நன்றி {r_pat}. அடுத்த முறை நீங்கள் {clinic['name']}-க்கு வரும்போது இன்னும் சிறப்பான அனுபவத்தை வழங்க நாங்கள் தொடர்ந்து முயற்சிப்போம்."
        else:
            rep = f"உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு மனப்பூர்வமாக வருந்துகிறோம் {r_pat}. தயவுசெய்து {clinic['phone']} என்ற எண்ணில் எங்களைத் தொடர்பு கொள்ளவும், நாங்கள் உடனடியாக சரிசெய்கிறோம். — {clinic['name']}"
        
        st.text_area("Copy & Paste into Google Business Profile:", value=rep, height=130)
        if st.button("📋 Save Reply Log"):
            save_log(selected_key, clinic["name"], "Review Reply Generated", r_pat, "-", datetime.now(IST).strftime("%d-%m-%Y"), "N/A", "-", r_sent)
            st.success("Logged to Google Sheet!")

    with tab5:
        st.subheader("🛠️ Master Admin Control Panel (Add Clinic & Fix Errors)")
        st.markdown("### ➕ Add New Clinic & Auto-Create Individual Google Sheet Tab")
        with st.form("partner_add_clinic"):
            c_a1, c_a2 = st.columns(2)
            with c_a1:
                n_id = st.text_input("New Clinic Login ID (no spaces)", placeholder="e.g., thudiyalur_ortho")
                n_pw = st.text_input("New Clinic Password", placeholder="e.g., ortho123")
                n_name = st.text_input("Hospital / Clinic Name", placeholder="e.g., Kovai Ortho & Physio Clinic")
                n_doc = st.text_input("Doctor Name", placeholder="e.g., Dr. Arun")
            with c_a2:
                n_spec = st.selectbox("Clinic Specialty", ["Diabetes / General", "Dental", "Ortho / Physio", "Pediatric", "Multi-Speciality"])
                n_area = st.text_input("Area", placeholder="e.g., Thudiyalur, Coimbatore")
                n_phone = st.text_input("Phone", placeholder="e.g., 9842200000")
                n_rev = st.text_input("Google Review Link", value="https://g.page")
            n_addr = st.text_input("Full Hospital Address", placeholder="e.g., Mettupalayam Road, Thudiyalur, Coimbatore")
            n_map = st.text_input("Google Maps Location Link", value="https://google.com")

            if st.form_submit_button("🚀 Create Clinic & Auto-Create Google Sheet Tab", type="primary"):
                clean_cid = n_id.strip().lower().replace(" ", "_")
                if clean_cid and n_pw and n_name:
                    new_clinic_obj = {
                        "password": n_pw, "name": n_name, "doctor": n_doc,
                        "specialty": n_spec, "area": n_area, "address": n_addr,
                        "phone": n_phone, "review_link": n_rev, "map_link": n_map,
                        "custom_templates": ""
                    }
                    ok = save_or_update_clinic_in_sheet(clean_cid, new_clinic_obj)
                    if ok:
                        st.success(f"✅ Clinic '{n_name}' created & new Google Sheet Tab `{clean_cid}` created automatically!")
                    else:
                        st.warning(f"Clinic '{n_name}' added to session, but check Google Sheet permissions below.")
                    st.rerun()
                else:
                    st.error("Please enter Clinic ID, Password, and Clinic Name.")

        st.divider()
        st.markdown("### 🩺 Self-Healing System Health & Error Fixer")
        sp = get_gsheet_spreadsheet()
        if sp is not None:
            st.success(f"✅ Connected to Master Google Sheet (`{SHEET_ID}`)")
        else:
            st.error("❌ Google Sheet Not Connected! Check Streamlit Secrets or Sheet Share Permission.")

        f1, f2, f3 = st.columns(3)
        with f1:
            if st.button("🔄 Reconnect & Sync Clinics", use_container_width=True):
                st.cache_resource.clear()
                load_clinics_registry()
                st.success("Reconnected & synced clinics!")
                st.rerun()
        with f2:
            if st.button("🛠️ Repair All Missing Sheet Tabs", use_container_width=True):
                for cid in client_keys:
                    get_clinic_worksheet(cid, headers=LOG_COLUMNS)
                get_clinic_worksheet("rezone_master_backup", headers=LOG_COLUMNS)
                st.success("Verified & repaired individual tabs for all clinics!")
        with f3:
            if st.button("🧹 Clear Error Logs & Cache", use_container_width=True):
                st.session_state.system_errors = []
                st.cache_data.clear()
                st.success("Logs & cache cleared!")

        if st.session_state.system_errors:
            st.error("🚨 Recorded System Errors (Hidden from Clinics):")
            st.dataframe(pd.DataFrame(st.session_state.system_errors), use_container_width=True)
        else:
            st.info("✨ Zero errors recorded! System is healthy.")
