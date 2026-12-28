import streamlit as st
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import urllib.parse
import textwrap
import os
import random
import requests
from datetime import datetime, timezone, timedelta
from google import genai
import gspread

# ==============================================================================
# 1. PAGE CONFIG & HIDE STREAMLIT / GITHUB SOURCE UI (WHITE-LABEL SECURITY)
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

# --- INDIAN STANDARD TIME (IST) ---
IST = timezone(timedelta(hours=5, minutes=30))

# --- AUTO-DETECT LOGO (.png / .jpg / .jpeg) ---
LOGO_PATH = None
for fname in ["logo.png", "logo.jpg", "logo.jpeg", "Logo.png", "Logo.jpg", "Logo.jpeg"]:
    if os.path.exists(fname):
        LOGO_PATH = fname
        break

# ==============================================================================
# 2. DIRECT GOOGLE SHEETS MULTI-TAB DATABASE & SELF-HEALING ENGINE
# ==============================================================================
SHEET_ID = "1ouyOOe6HKY0fJW34EDaQy9OA80VJbZusliag53S9wp8"
LOG_COLUMNS = [
    "Date", "Clinic_ID", "Clinic_Name", "Action_Type",
    "Patient_Name", "Patient_Phone", "Treatment_Date",
    "Next_Appointment_Date", "Details"
]
MASTER_COLUMNS = [
    "clinic_id", "password", "name", "doctor",
    "specialty", "area", "address", "phone",
    "review_link", "map_link"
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
        "map_link": "https://google.com"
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
        "map_link": "https://google.com"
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
        "map_link": "https://google.com"
    }
}

if "system_errors" not in st.session_state:
    st.session_state.system_errors = []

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
                # Seed default clinics into master tab
                for cid, cinfo in DEFAULT_CLINICS.items():
                    ws.append_row([
                        cid, cinfo["password"], cinfo["name"], cinfo["doctor"],
                        cinfo["specialty"], cinfo["area"], cinfo["address"],
                        cinfo["phone"], cinfo["review_link"], cinfo["map_link"]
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
                        "map_link": str(r.get("map_link", ""))
                    }
            if "rezone" not in loaded:
                loaded["rezone"] = DEFAULT_CLINICS["rezone"]
            st.session_state.clinics_registry = loaded
        except Exception as e:
            record_error("Load Clinics Registry", e)
    return st.session_state.clinics_registry

def save_or_update_clinic_in_sheet(cid, cdata):
    st.session_state.clinics_registry[cid] = cdata
    # Create dedicated individual tab for the clinic immediately
    if cid != "rezone":
        get_clinic_worksheet(cid, headers=LOG_COLUMNS)
        
    ws = get_clinic_worksheet("clinics_master", headers=MASTER_COLUMNS)
    if ws is not None:
        try:
            row_vals = [
                cid, cdata["password"], cdata["name"], cdata["doctor"],
                cdata["specialty"], cdata["area"], cdata["address"],
                cdata["phone"], cdata["review_link"], cdata["map_link"]
            ]
            cell = ws.find(cid)
            if cell:
                ws.update(f"A{cell.row}:J{cell.row}", [row_vals])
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
        return pd.read_csv(local_csv)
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

def save_log(clinic_id, clinic_name, action_type, patient_name, patient_phone, treat_date, next_appt_date, details):
    ist_now = datetime.now(IST).strftime("%Y-%m-%d %I:%M %p")
    row_values = [
        ist_now, clinic_id, clinic_name, action_type,
        patient_name, str(patient_phone), treat_date,
        next_appt_date, details
    ]
    
    ws = get_clinic_worksheet(clinic_id, headers=LOG_COLUMNS)
    if ws is not None:
        try:
            if not ws.row_values(1):
                ws.append_row(LOG_COLUMNS)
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

def update_appointment_date_in_sheet(clinic_id, patient_phone, old_date_str, new_date_str):
    ws = get_clinic_worksheet(clinic_id, headers=LOG_COLUMNS)
    updated_count = 0
    if ws is not None:
        try:
            records = ws.get_all_records()
            for idx, r in enumerate(records, start=2):
                r_phone = str(r.get("Patient_Phone", "")).strip()[-10:]
                r_next = str(r.get("Next_Appointment_Date", "")).strip()
                if r_next == old_date_str and (patient_phone == "ALL" or r_phone == patient_phone):
                    ws.update_cell(idx, 8, new_date_str) # Column 8 is Next_Appointment_Date
                    updated_count += 1
        except Exception as e:
            record_error("Reschedule Sheet Update", e)
    return updated_count

# ==============================================================================
# 3. KEYWORD-BASED HEALTH INFOGRAPHIC POSTER (CUTE ILLUSTRATIONS + DIET/EXERCISE)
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
    """Draws cute food, exercise & medical icons if external image takes too long."""
    draw.rounded_rectangle([120, 285, 960, 765], radius=30, fill="#F0FDF4", outline=accent_color, width=4)
    # Cute Healthy Food Bowl
    draw.ellipse([180, 380, 360, 560], fill="#FEF3C7", outline="#F59E0B", width=5)
    draw.pieslice([210, 440, 330, 535], start=0, end=180, fill="#D97706")
    draw.ellipse([225, 420, 265, 460], fill="#16A34A")
    draw.ellipse([260, 415, 300, 455], fill="#22C55E")
    draw.ellipse([285, 425, 320, 460], fill="#EF4444")
    draw.text((205, 580), "HEALTHY DIET", fill="#92400E", font=ImageFont.load_default(size=22))

    # Cute Exercise Person
    draw.ellipse([450, 380, 630, 560], fill="#DBEAFE", outline="#2563EB", width=5)
    draw.ellipse([524, 405, 556, 437], fill="#1E40AF")
    draw.line([540, 437, 540, 490], fill="#1E40AF", width=7)
    draw.line([540, 452, 510, 470], fill="#1E40AF", width=6)
    draw.line([540, 452, 572, 438], fill="#1E40AF", width=6)
    draw.line([540, 490, 515, 525], fill="#1E40AF", width=6)
    draw.line([540, 490, 568, 520], fill="#1E40AF", width=6)
    draw.text((465, 580), "DAILY EXERCISE", fill="#1E3A8A", font=ImageFont.load_default(size=22))

    # Cute Care Heart/Plus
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

# --- CATCHY MEDICAL SAAS DESIGN CSS ---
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

# ==============================================================================
# 4. LOGIN PAGE
# ==============================================================================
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

# --- SIDEBAR ---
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
        st.sidebar.warning("⚠️ Local Storage Mode (Check Sheet Share Permission)")
else:
    st.sidebar.caption("👩‍⚕️ Clinic Reception Desk")
    selected_key = current_user
    if get_gsheet_spreadsheet() is not None:
        st.sidebar.success("☁️ Cloud Backup: Connected")

clinic = CLINICS[selected_key]
st.sidebar.info(f"Active: **{clinic['name']}**\n\n👨‍⚕️ {clinic['doctor']}\n🏥 {clinic['specialty']}\n📍 {clinic['area']}")

if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.ai_generated_tips = ""
    st.session_state.ai_cartoon_bytes = None
    st.session_state.final_poster_bytes = None
    st.session_state.ready_chat = None
    st.rerun()

clinic_logs = load_clinic_logs(selected_key)

# --- DASHBOARD HEADER & LIVE KPI CARDS ---
st.markdown(f"""
<div class="hero-banner">
    <h1>📍 {clinic['name']} — {'Clinic Growth & Admin Portal' if is_partner else 'Reception WhatsApp Desk'}</h1>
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
    st.markdown(f'<div class="stat-card teal"><div class="stat-title">Review Requests Sent</div><div class="stat-val">{reviews_sent}</div></div>', unsafe_allow_html=True)
with k3:
    st.markdown(f'<div class="stat-card amber"><div class="stat-title">Reminders Sent</div><div class="stat-val">{reminders_sent}</div></div>', unsafe_allow_html=True)
with k4:
    st.markdown(f'<div class="stat-card purple"><div class="stat-title">Growth Partner Tasks</div><div class="stat-val">{seo_tasks}</div></div>', unsafe_allow_html=True)

# ==============================================================================
# VIEW 1: CLINIC RECEPTIONIST VIEW (SPECIALTY DROPDOWN + SCHEDULE + RESCHEDULE)
# ==============================================================================
if not is_partner:
    r_tab1, r_tab2, r_tab3 = st.tabs([
        "💬 Send Review / Appointment WhatsApp",
        "📅 Tomorrow's Schedule & Reschedule",
        "⚙️ Hospital Profile & Links"
    ])

    with r_tab1:
        st.subheader("📲 Patient Review & Next Appointment WhatsApp Sender")
        st.caption(f"Specialty Mode: **{clinic['specialty']}** • Hospital address, doctor name & Google links auto-populate.")
        
        c1, c2 = st.columns(2)
        with c1:
            p_name = st.text_input("Patient Name (நோயாளி பெயர்)", placeholder="e.g., Praveen")
            p_phone = st.text_input("Patient WhatsApp Number (10 digits)", placeholder="e.g., 9876543210")
            treat_date = st.date_input("Treatment Date (சிகிச்சை எடுத்த தேதி)", value=datetime.now(IST))
        with c2:
            # Specialty-Specific Dynamic Dropdown
            spec = clinic.get("specialty", "General")
            if "Dental" in spec:
                dropdown_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. 6-Month Dental Checkup & Scaling Reminder"
                ]
            elif "Ortho" in spec or "Physio" in spec:
                dropdown_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Ortho / Physiotherapy Next Sitting Reminder"
                ]
            elif "Diabetes" in spec:
                dropdown_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Monthly Sugar Checkup & Lab Follow-up Reminder"
                ]
            elif "Pediatric" in spec:
                dropdown_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Pediatric Vaccination Due Reminder"
                ]
            else:
                dropdown_opts = [
                    "1. Today's Visit — Google 5-Star Review Request",
                    "2. Routine Checkup / Lab Report Follow-up Reminder",
                    "3. Ortho / Physiotherapy Next Sitting Reminder",
                    "4. Pediatric Vaccination Due Reminder"
                ]
            
            rem_type = st.selectbox("Select WhatsApp Message Type", dropdown_opts)
            schedule_next = st.checkbox("Set Next Appointment Date? (Alerts 1 day before in Schedule Tab)", value=True)
            next_date = st.date_input("Next Appointment Date", value=datetime.now(IST) + timedelta(days=7), disabled=not schedule_next)

        t_date_str = treat_date.strftime("%d-%m-%Y")
        n_date_str = next_date.strftime("%d-%m-%Y") if schedule_next else "N/A"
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
        else:
            action_category = "Appointment Reminder"
            msg = (
                f"வணக்கம் *{p_name}*, 🙏\n\n"
                f"*{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் அடுத்த பரிசோதனை / சிகிச்சை (*{rem_type[3:]}*) "
                f"*{n_date_str}* அன்று திட்டமிடப்பட்டுள்ளது.\n\n"
                f"📍 *மருத்துவமனை முகவரி:* {hosp_address}\n"
                f"🗺️ *Google Maps:* {hosp_map}\n"
                f"📞 முன்பதிவு / நேர மாற்றத்திற்கு அழைக்கவும்: *{clinic['phone']}*\n\n"
                f"நன்றி! — *{clinic['name']}*"
            )

        st.text_area("Message Preview (Auto-Generated):", value=msg, height=180)

        clean_digits = "".join(filter(str.isdigit, p_phone))
        if p_name and len(clean_digits) >= 10:
            clean_phone = "91" + clean_digits[-10:]
            encoded_msg = urllib.parse.quote(msg)
            universal_wa_url = "https://api." + "whatsapp.com" + "/send?phone=" + clean_phone + "&text=" + encoded_msg
            
            if st.button(f"🚀 Prepare & Save to Cloud for {p_name}", type="primary", use_container_width=True):
                save_log(selected_key, clinic["name"], action_category, p_name, clean_digits[-10:], t_date_str, n_date_str, rem_type)
                st.session_state.ready_chat = {
                    "name": p_name,
                    "phone": clean_digits[-10:],
                    "wa_url": universal_wa_url
                }
                st.rerun()

            if st.session_state.ready_chat and st.session_state.ready_chat["phone"] == clean_digits[-10:]:
                rc = st.session_state.ready_chat
                st.success(f"✅ Saved! Tap below to open **{rc['name']}**'s WhatsApp chat directly:")
                st.link_button(f"💬 Open WhatsApp & Send to {rc['name']}", rc["wa_url"], type="primary", use_container_width=True)
        else:
            st.warning("Enter Patient Name and 10-digit Mobile Number above.")

        st.divider()
        st.subheader("📋 Recent Sent History")
        if not clinic_logs.empty:
            st.dataframe(clinic_logs[["Date", "Action_Type", "Patient_Name", "Patient_Phone", "Treatment_Date", "Next_Appointment_Date"]].iloc[::-1].head(15), use_container_width=True)

    # --- RECEPTION TAB 2: TOMORROW'S SCHEDULE LIST & DOCTOR LEAVE RESCHEDULE ---
    with r_tab2:
        st.subheader("📅 Next-Day Appointment Schedule & Doctor Leave Rescheduler")
        view_date = st.date_input("Select Schedule Date (Default: Tomorrow)", value=datetime.now(IST) + timedelta(days=1))
        view_date_str = view_date.strftime("%d-%m-%Y")

        if not clinic_logs.empty and "Next_Appointment_Date" in clinic_logs.columns:
            due_patients = clinic_logs[clinic_logs["Next_Appointment_Date"].astype(str).str.strip() == view_date_str]
        else:
            due_patients = pd.DataFrame()

        st.markdown(f"### 🔔 Patients Scheduled for **{view_date_str}** ({len(due_patients)} Patients)")

        # Bulk Doctor Leave Shift
        with st.expander("🚨 Doctor Unavailable / Leave? Bulk Shift All Appointments"):
            bulk_new_date = st.date_input("New Date for All Patients", value=view_date + timedelta(days=2))
            if st.button("🔄 Shift All Appointments to New Date"):
                b_new_str = bulk_new_date.strftime("%d-%m-%Y")
                count = update_appointment_date_in_sheet(selected_key, "ALL", view_date_str, b_new_str)
                st.success(f"Updated {count} appointments from {view_date_str} to {b_new_str}! Select {b_new_str} above to send WhatsApp updates.")
                st.rerun()

        if not due_patients.empty:
            for idx, row in due_patients.iterrows():
                pat_name = str(row.get("Patient_Name", "Patient"))
                pat_phone = "".join(filter(str.isdigit, str(row.get("Patient_Phone", ""))))[-10:]
                
                with st.container(border=True):
                    c_det, c_wa, c_call, c_res = st.columns([2.4, 1, 1, 1.4])
                    with c_det:
                        st.markdown(f"**👤 {pat_name}** | 📱 `{pat_phone}`")
                        st.caption(f"Last Visit: {row.get('Treatment_Date', '-')} | {row.get('Details', '')}")
                    
                    with c_wa:
                        rem_msg = (
                            f"வணக்கம் *{pat_name}*, 🙏\n"
                            f"நாளை (*{view_date_str}*) *{clinic['name']}*-ல் *{clinic['doctor']}* அவர்களுடனான உங்கள் அப்பாயிண்ட்மெண்ட் உள்ளது என்பதை நினைவூட்டுகிறோம்.\n"
                            f"📍 *முகவரி:* {hosp_address}\n"
                            f"🗺️ *Maps:* {hosp_map}\n"
                            f"📞 தொடர்புக்கு: *{clinic['phone']}*"
                        )
                        wa_url = "https://api." + "whatsapp.com" + f"/send?phone=91{pat_phone}&text={urllib.parse.quote(rem_msg)}"
                        st.link_button("💬 WhatsApp", wa_url, type="primary", use_container_width=True)
                    
                    with c_call:
                        st.link_button("📞 Call", f"tel:+91{pat_phone}", use_container_width=True)
                    
                    with c_res:
                        with st.popover("🔄 Reschedule"):
                            new_single_dt = st.date_input("Select New Date", value=view_date + timedelta(days=2), key=f"res_{idx}")
                            ns_str = new_single_dt.strftime("%d-%m-%Y")
                            if st.button("Save New Date", key=f"btn_res_{idx}"):
                                update_appointment_date_in_sheet(selected_key, pat_phone, view_date_str, ns_str)
                                st.success(f"Shifted to {ns_str}")
                            resch_msg = (
                                f"வணக்கம் *{pat_name}*, 🙏\n\n"
                                f"எதிர்பாராத காரணங்களால் *{clinic['doctor']}* அவர்கள் *{view_date_str}* அன்று கிளினிக்கிற்கு வருகை தர இயலவில்லை. "
                                f"உங்கள் அப்பாயிண்ட்மெண்ட் *{ns_str}* அன்று மாற்றியமைக்கப்பட்டுள்ளது (Rescheduled).\n\n"
                                f"📍 *முகவரி:* {hosp_address}\n"
                                f"📞 நேர மாற்றத்திற்கு அழைக்கவும்: *{clinic['phone']}*\n"
                                f"நன்றி! — *{clinic['name']}*"
                            )
                            res_wa_url = "https://api." + "whatsapp.com" + f"/send?phone=91{pat_phone}&text={urllib.parse.quote(resch_msg)}"
                            st.link_button("📲 Send New Date on WhatsApp", res_wa_url, type="primary")
        else:
            st.info(f"No appointments scheduled for {view_date_str}.")

    # --- RECEPTION TAB 3: ONE-TIME CLINIC PROFILE SETTINGS ---
    with r_tab3:
        st.subheader("⚙️ Hospital Profile & Google Links (Save Once, Auto-Fill Everywhere)")
        with st.form("rec_profile_form"):
            u_name = st.text_input("Hospital / Clinic Name", value=clinic["name"])
            u_doc = st.text_input("Doctor Name", value=clinic["doctor"])
            u_addr = st.text_area("Full Hospital Address", value=clinic.get("address", ""))
            u_phone = st.text_input("Clinic Contact Phone", value=clinic["phone"])
            u_rev = st.text_input("Google Review Link", value=clinic["review_link"])
            u_map = st.text_input("Google Maps Location Link", value=clinic.get("map_link", ""))
            if st.form_submit_button("💾 Save Clinic Details", type="primary"):
                updated_data = clinic.copy()
                updated_data.update({
                    "name": u_name, "doctor": u_doc, "address": u_addr,
                    "phone": u_phone, "review_link": u_rev, "map_link": u_map
                })
                save_or_update_clinic_in_sheet(selected_key, updated_data)
                st.success("Saved! All future WhatsApp messages will automatically use these details.")
                st.rerun()

# ==============================================================================
# VIEW 2: REZONE GROWTH PARTNER VIEW (ADMIN + CLINIC CREATION + ERROR FIXER)
# ==============================================================================
else:
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Clinic Progress & Reports",
        "🎨 Health Infographic Poster",
        "📱 Review QR Code",
        "⭐ 1-Click Review Reply",
        "🛠️ Admin: Add Clinic & Error Fixer"
    ])

    # === PARTNER TAB 1: PROGRESS REPORTS ===
    with tab1:
        st.subheader(f"📈 Monthly Growth Report — {clinic['name']}")
        st.caption(f"Dedicated Google Sheet Tab: `{selected_key}` — backed up to `rezone_master_backup`.")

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

    # === PARTNER TAB 2: KEYWORD-BASED HEALTH INFOGRAPHIC POSTER ===
    with tab2:
        st.subheader("🎨 One-Word Health Infographic Poster (Diet, Exercise & Cute Icons)")
        st.caption("Type just ONE keyword (e.g., Diabetes, Dental, Ortho, Pediatric) to auto-generate diet & exercise tips with cute illustrations!")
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
                "📋 3 Actionable Diet / Exercise Tips (Auto-Generated or Edit):",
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
                            tip_res = client.models.generate_content(
                                model="gemini-2.5-flash",
                                contents=tip_prompt,
                            )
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
                    save_log(selected_key, clinic["name"], "SEO Poster Created", "-", "-", datetime.now(IST).strftime("%d-%m-%Y"), "N/A", topic_keyword[:50])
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

    # === PARTNER TAB 3: REVIEW QR CODE ===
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

    # === PARTNER TAB 4: 1-CLICK REVIEW REPLY ===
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
            save_log(selected_key, clinic["name"], "Review Reply Generated", r_pat, "-", datetime.now(IST).strftime("%d-%m-%Y"), "N/A", r_sent)
            st.success("Logged to Google Sheet!")

    # === PARTNER TAB 5: ADMIN FRONT-END CLINIC CREATOR & SELF-HEALING ERROR FIXER ===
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
                        "phone": n_phone, "review_link": n_rev, "map_link": n_map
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
