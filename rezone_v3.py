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

st.set_page_config(page_title="Rezone Solutions - Clinic Growth Suite", page_icon="🩺", layout="wide")

# --- INDIAN STANDARD TIME (IST) ---
IST = timezone(timedelta(hours=5, minutes=30))

# --- AUTO-DETECT LOGO (.png / .jpg / .jpeg) ---
LOGO_PATH = None
for fname in ["logo.png", "logo.jpg", "logo.jpeg", "Logo.png", "Logo.jpg", "Logo.jpeg"]:
    if os.path.exists(fname):
        LOGO_PATH = fname
        break

# --- GOOGLE SHEETS MULTI-TAB DATABASE (DIRECT SHEET ID + MASTER BACKUP) ---
SHEET_ID = "1ouyOOe6HKY0fJW34EDaQy9OA80VJbZusliag53S9wp8"
COLUMNS = ["Date", "Clinic_ID", "Clinic_Name", "Action_Type", "Patient_Name", "Patient_Phone", "Details"]

@st.cache_resource
def get_gsheet_spreadsheet():
    if "gcp_service_account" not in st.secrets:
        return None
    try:
        client = gspread.service_account_from_dict(dict(st.secrets["gcp_service_account"]))
        return client.open_by_key(SHEET_ID)
    except Exception as e:
        st.sidebar.error(f"GSheet Error: {repr(e)}")
        return None

def get_clinic_worksheet(clinic_id):
    spreadsheet = get_gsheet_spreadsheet()
    if spreadsheet is None:
        return None
    try:
        try:
            ws = spreadsheet.worksheet(clinic_id)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(title=clinic_id, rows="1000", cols="10")
            ws.append_row(COLUMNS)
        return ws
    except Exception as e:
        st.sidebar.error(f"Tab Error ({clinic_id}): {repr(e)}")
        return None

def load_clinic_logs(clinic_id):
    ws = get_clinic_worksheet(clinic_id)
    if ws is not None:
        try:
            records = ws.get_all_records()
            if records:
                return pd.DataFrame(records)
            return pd.DataFrame(columns=COLUMNS)
        except Exception:
            pass
    local_csv = f"{clinic_id}_backup_logs.csv"
    if os.path.exists(local_csv):
        return pd.read_csv(local_csv)
    return pd.DataFrame(columns=COLUMNS)

def load_all_clinics_logs(clinic_keys):
    all_dfs = []
    for cid in clinic_keys:
        df = load_clinic_logs(cid)
        if not df.empty:
            all_dfs.append(df)
    if all_dfs:
        return pd.concat(all_dfs, ignore_index=True)
    return pd.DataFrame(columns=COLUMNS)

def save_log(clinic_id, clinic_name, action_type, patient_name, patient_phone, details):
    ist_now = datetime.now(IST).strftime("%Y-%m-%d %I:%M %p")
    row_values = [ist_now, clinic_id, clinic_name, action_type, patient_name, str(patient_phone), details]
    
    # 1. Save to Individual Clinic Tab
    ws = get_clinic_worksheet(clinic_id)
    if ws is not None:
        try:
            if not ws.row_values(1):
                ws.append_row(COLUMNS)
            ws.append_row(row_values)
        except Exception as e:
            st.error(f"Google Sheet Save Error: {e}")

    # 2. Save to Growth Partner Master Backup Tab ('rezone_master_backup')
    master_ws = get_clinic_worksheet("rezone_master_backup")
    if master_ws is not None:
        try:
            if not master_ws.row_values(1):
                master_ws.append_row(COLUMNS)
            master_ws.append_row(row_values)
            return
        except Exception:
            pass

    local_csv = f"{clinic_id}_backup_logs.csv"
    df = load_clinic_logs(clinic_id)
    new_row = pd.DataFrame([dict(zip(COLUMNS, row_values))])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(local_csv, index=False)

# --- KEYWORD-BASED COMMON PEOPLE ACTIVITY ILLUSTRATION ---
def fetch_activity_illustration(keyword, specialty):
    seed = random.randint(1000, 999999)
    # Focuses strictly on everyday people doing the healthy activity (diet, exercise, care)
    scene_desc = (
        f"3d pixar style cheerful medical infographic illustration showing everyday Indian people "
        f"practicing '{keyword}' ({specialty}), healthy diet food bowl, morning exercise, yoga, "
        f"bright clean pastel background, vibrant flat 3d vector style, no doctors, no text, no watermark"
    )
    encoded_prompt = urllib.parse.quote(scene_desc)
    domain = "pollinations" + ".ai"
    url = f"https://image.{domain}/prompt/{encoded_prompt}?width=760&height=520&seed={seed}&nologo=true"
    
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=35)
        if response.status_code == 200 and len(response.content) > 5000:
            return response.content
    except Exception:
        pass
    return None

def build_infographic_poster_png(clinic, keyword_title, bullet_points_text, cta_text, accent_color, art_bytes):
    canvas = Image.new("RGB", (1080, 1320), color="#F1F5F9")
    draw = ImageDraw.Draw(canvas)
    
    # Top Clinic Header Banner
    draw.rectangle([0, 0, 1080, 165], fill=accent_color)
    font_xl = ImageFont.load_default(size=44)
    font_lg = ImageFont.load_default(size=34)
    font_md = ImageFont.load_default(size=29)
    font_sm = ImageFont.load_default(size=24)
    
    draw.text((45, 30), clinic["name"], fill="#FFFFFF", font=font_xl)
    draw.text((45, 98), f"{clinic['doctor']} • {clinic['specialty']}", fill="#E0F2FE", font=font_sm)
    
    # Topic Pill Banner
    draw.rounded_rectangle([45, 185, 1035, 255], radius=16, fill="#0D9488")
    draw.text((70, 203), f"📌 {keyword_title.upper()}", fill="#FFFFFF", font=font_lg)

    # Center Everyday People Activity Illustration (760x500)
    if art_bytes:
        try:
            art_img = Image.open(io.BytesIO(art_bytes)).convert("RGB")
            art_img = art_img.resize((760, 500))
            canvas.paste(art_img, (160, 275))
        except Exception:
            art_bytes = None
            
    if not art_bytes:
        draw.rounded_rectangle([160, 275, 920, 775], radius=30, fill="#E0F2FE", outline=accent_color, width=5)
        draw.text((310, 490), f"HEALTHY HABITS: {keyword_title.upper()}", fill=accent_color, font=font_md)

    # Bottom 3-Point Infographic Action Card (Manipal / NKC Style)
    draw.rounded_rectangle([45, 795, 1035, 1205], radius=24, fill="#FFFFFF", outline=accent_color, width=4)
    draw.text((75, 815), "✅ DAILY SELF-CARE & DIET CHECKLIST:", fill=accent_color, font=font_sm)
    
    raw_lines = [line.strip() for line in bullet_points_text.split("\n") if line.strip()]
    y_cursor = 865
    for idx, item in enumerate(raw_lines[:4]):
        clean_item = item.lstrip("-•*1234. ")
        wrapped = textwrap.wrap(f"• {clean_item}", width=54)
        for w_line in wrapped[:2]:
            draw.text((75, y_cursor), w_line, fill="#1E293B", font=font_md)
            y_cursor += 38
        y_cursor += 12
    
    # Bottom Contact Bar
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
    .hero-banner h1 {
        margin: 0;
        font-size: 26px;
        font-weight: 700;
        color: #FFFFFF;
    }
    .hero-banner p {
        margin: 6px 0 0 0;
        font-size: 15px;
        color: #E0F2FE;
    }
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
    .stat-title {
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #6B7280;
        font-weight: 600;
    }
    .stat-val {
        font-size: 22px;
        font-weight: 700;
        color: #111827;
        margin-top: 4px;
    }
    [data-testid="stImage"] img {
        border-radius: 18px;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.18);
    }
    .stButton>button, .stDownloadButton>button {
        border-radius: 10px;
        font-weight: 600;
        padding: 10px 18px;
    }
</style>
""", unsafe_allow_html=True)

CLINICS = {
    "rezone": {
        "password": "rezone123",
        "name": "Rezone Solutions (Growth Partner)",
        "doctor": "Growth Specialist",
        "specialty": "Healthcare Local SEO & Clinic Growth",
        "area": "Coimbatore",
        "phone": "9876543210",
        "review_link": "https://g.page"
    },
    "rspuram_clinic": {
        "password": "rs123",
        "name": "Sri Lakshmi Family Clinic",
        "doctor": "Dr. Karthik",
        "specialty": "General Medicine, Diabetes & Family Healthcare",
        "area": "RS Puram, Coimbatore",
        "phone": "9842211223",
        "review_link": "https://g.page"
    },
    "saravanampatti_dental": {
        "password": "sd123",
        "name": "Kovai Smile Dental Care",
        "doctor": "Dr. Priya",
        "specialty": "Dental Care, Root Canal & Smile Design",
        "area": "Saravanampatti, Coimbatore",
        "phone": "9843055667",
        "review_link": "https://g.page"
    }
}

if "ai_generated_tips" not in st.session_state:
    st.session_state.ai_generated_tips = ""

if "ai_cartoon_bytes" not in st.session_state:
    st.session_state.ai_cartoon_bytes = None

if "final_poster_bytes" not in st.session_state:
    st.session_state.final_poster_bytes = None

if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None

if "ready_chat" not in st.session_state:
    st.session_state.ready_chat = None

# --- LOGIN PAGE ---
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
            username = st.text_input("Clinic ID / Partner ID (e.g., rspuram_clinic or rezone)")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Login", type="primary", use_container_width=True):
                if username in CLINICS and CLINICS[username]["password"] == password:
                    st.session_state.logged_in_user = username
                    st.session_state.ready_chat = None
                    st.rerun()
                else:
                    st.error("Invalid Username or Password!")
    with col2:
        st.info("""
        **Portal Login Credentials:**
        * **Rezone Growth Partner (SEO & Progress Reports):** `rezone` / `rezone123`
        * **Clinic 1 (RS Puram Reception):** `rspuram_clinic` / `rs123`
        * **Clinic 2 (Saravanampatti Reception):** `saravanampatti_dental` / `sd123`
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
    st.sidebar.caption("🤝 Growth Partner Desk")
    selected_key = st.sidebar.selectbox(
        "Supporting Clinic:",
        options=client_keys,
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
st.sidebar.info(f"Active: **{clinic['name']}**\n\n👨‍⚕️ {clinic['doctor']}\n📍 {clinic['area']}")

if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.ai_generated_tips = ""
    st.session_state.ai_cartoon_bytes = None
    st.session_state.final_poster_bytes = None
    st.session_state.ready_chat = None
    st.rerun()

# Load Logs Specifically from That Clinic's Dedicated Tab
clinic_logs = load_clinic_logs(selected_key)

# --- DASHBOARD HEADER & LIVE KPI CARDS ---
st.markdown(f"""
<div class="hero-banner">
    <h1>📍 {clinic['name']} — {'Clinic Growth & SEO Portal' if is_partner else 'Reception WhatsApp Desk'}</h1>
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
# VIEW 1: CLINIC RECEPTIONIST VIEW
# ==============================================================================
if not is_partner:
    st.subheader("📲 Patient Review & Next Appointment WhatsApp Sender")
    st.caption("Enter patient details and click Prepare. Works on Mobile App, Laptop Web & PC Software.")
    
    c1, c2 = st.columns(2)
    with c1:
        p_name = st.text_input("Patient Name (நோயாளி பெயர்)", placeholder="e.g., Praveen")
        p_phone = st.text_input("Patient WhatsApp Number (10 digits)", placeholder="e.g., 9876543210")
        doc_name = st.text_input("Doctor Name", value=clinic["doctor"])
    with c2:
        rem_type = st.selectbox("Reminder Type", [
            "1. Google 5-Star Review Request (After Visit)",
            "2. 6-Month Dental / Routine Checkup",
            "3. Ortho / Physio Next Sitting",
            "4. Pediatric Vaccination Due",
            "5. X-Ray / Lab Test Follow-up"
        ])
        next_date = st.date_input("Next Appointment / Due Date (if applicable)")

    if rem_type.startswith("1."):
        action_category = "Review Request"
        msg = (f"வணக்கம் {p_name},\n\nஇன்று *{clinic['name']}*-க்கு வருகை தந்து *{doc_name}* அவர்களிடம் ஆலோசனை பெற்றதற்கு மிக்க நன்றி. "
               f"எங்கள் மருத்துவச் சேவை திருப்தி அளித்திருந்தால், கீழே உள்ள லிங்க்கை கிளிக் செய்து உங்கள் *5-Star Review*-ஐப் பகிருமாறு கேட்டுக்கொள்கிறோம்:\n"
               f"👉 {clinic['review_link']}\n\nநன்றி! — *{clinic['name']}, {clinic['area']}*")
    elif rem_type.startswith("2."):
        action_category = "Appointment Reminder"
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் நீங்கள் பரிசோதனை செய்து 6 மாதங்கள் நிறைவடைந்துவிட்டன. "
               f"வழக்கமான பரிசோதனைக்கு (Routine Checkup) *{doc_name}* அவர்களைச் சந்திக்க முன்பதிவு செய்ய அழைக்கவும்: *{clinic['phone']}*\n\n"
               f"இடம்: *{clinic['name']}, {clinic['area']}*")
    elif rem_type.startswith("3."):
        action_category = "Appointment Reminder"
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் *{doc_name}* அவர்களுடனான உங்கள் அடுத்த பிசியோதெரபி / ஆர்த்தோ சிகிச்சை (Next Sitting) "
               f"*{next_date.strftime('%d-%m-%Y')}* அன்று திட்டமிடப்பட்டுள்ளது. நேரத்தை மாற்ற அழைக்கவும்: *{clinic['phone']}*")
    elif rem_type.startswith("4."):
        action_category = "Appointment Reminder"
        msg = (f"வணக்கம் {p_name},\n\nஉங்கள் குழந்தையின் அடுத்த தடுப்பூசி (Vaccination Due) தேதி *{next_date.strftime('%d-%m-%Y')}* அன்று *{clinic['name']}*-ல் உள்ளது. "
               f"*{doc_name}* அவர்களிடம் முன்பதிவு செய்ய அழைக்கவும்: *{clinic['phone']}*")
    else:
        action_category = "Appointment Reminder"
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் நீங்கள் எடுத்த *X-Ray / பரிசோதனை அறிக்கையை (Report)* *{doc_name}* அவர்களிடம் காண்பித்து "
               f"ஆலோசனை பெறுவதற்கான நினைவூட்டல் இது. தொடர்புக்கு: *{clinic['phone']}*")

    st.text_area("Message Preview (Auto-Generated):", value=msg, height=145)

    clean_digits = "".join(filter(str.isdigit, p_phone))
    if p_name and len(clean_digits) >= 10:
        clean_phone = "91" + clean_digits[-10:]
        encoded_msg = urllib.parse.quote(msg)
        universal_wa_url = "https://api." + "whatsapp.com" + "/send?phone=" + clean_phone + "&text=" + encoded_msg
        
        if st.button(f"🚀 Prepare & Auto-Log Message for {p_name}", type="primary", use_container_width=True):
            save_log(selected_key, clinic["name"], action_category, p_name, clean_digits[-10:], rem_type)
            st.session_state.ready_chat = {
                "name": p_name,
                "phone": clean_digits[-10:],
                "wa_url": universal_wa_url
            }
            st.rerun()

        if st.session_state.ready_chat and st.session_state.ready_chat["phone"] == clean_digits[-10:]:
            rc = st.session_state.ready_chat
            st.success(f"✅ Auto-Logged! Tap below to open **{rc['name']}**'s WhatsApp chat directly:")
            st.link_button(f"💬 Send WhatsApp to {rc['name']}", rc["wa_url"], type="primary", use_container_width=True)
    else:
        st.warning("Enter Patient Name and 10-digit Mobile Number above.")

    st.divider()
    st.subheader("📋 Sent History (Auto-Synced)")
    if not clinic_logs.empty:
        st.dataframe(clinic_logs[["Date", "Action_Type", "Patient_Name", "Patient_Phone", "Details"]].iloc[::-1].head(15), use_container_width=True)
    else:
        st.info("No messages logged yet.")

# ==============================================================================
# VIEW 2: REZONE GROWTH PARTNER VIEW
# ==============================================================================
else:
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Clinic Progress & Reports",
        "🎨 Health Infographic Poster",
        "📱 Review QR Code",
        "⭐ 1-Click Review Reply"
    ])

    # === PARTNER TAB 1: PROGRESS REPORTS ===
    with tab1:
        st.subheader(f"📈 Monthly Growth Report — {clinic['name']}")
        st.caption(f"Dedicated Google Sheet Tab: `{selected_key}` — also backed up to `rezone_master_backup`.")

        all_logs_df = load_all_clinics_logs(client_keys)
        if not all_logs_df.empty:
            st.markdown("#### 🏥 Partner Clinics Summary")
            summary_df = all_logs_df.groupby(["Clinic_Name", "Action_Type"]).size().unstack(fill_value=0)
            st.dataframe(summary_df, use_container_width=True)

        st.markdown(f"#### 📋 Detailed Patient & Growth Log ({clinic['name']})")
        if not clinic_logs.empty:
            st.dataframe(clinic_logs[["Date", "Action_Type", "Patient_Name", "Patient_Phone", "Details"]].iloc[::-1], use_container_width=True)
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
        st.subheader("🎨 Patient Health Infographic Poster (Diet, Exercise & Self-Care)")
        st.caption("Type any health keyword (e.g., Diabetes Diet, Tooth Care, Yoga for Back Pain) to generate a custom infographic!")
        col_p1, col_p2 = st.columns([1.1, 1])
        
        with col_p1:
            st.info(f"Specialty: **{clinic['specialty']}** ({clinic['doctor']})")
            
            default_kw = "Tips to Prevent Diabetes & Healthy Diet" if "Diabetes" in clinic["specialty"] else "Daily Dental Care & Cavity Prevention Tips"
            topic_keyword = st.text_input(
                "🔍 Search Keyword / Poster Topic (எதைப் பற்றி போஸ்டர் வேண்டும்?)",
                value=default_kw,
                placeholder="e.g., Diabetes Diet & Walking, Brushing Tips, BP Control Foods"
            )
            
            default_bullets = (
                "Eat high-fiber foods like millets, greens, and legumes daily\n"
                "Walk briskly or do yoga for 30 minutes every morning\n"
                "Avoid sugary drinks, refined flour, and late-night snacks"
            )
            poster_bullets = st.text_area(
                "📋 3 Actionable Diet / Exercise Tips (Auto-Generated by AI or Edit Manually):",
                value=st.session_state.ai_generated_tips if st.session_state.ai_generated_tips else default_bullets,
                height=115
            )
            poster_cta = st.text_input("Clinic Contact Footer", value=f"Appointments: {clinic['phone']} | {clinic['area']}")
            accent_color = st.color_picker("Card Accent Color", "#0F4C81")

            if st.button("🪄 Search & Generate Custom Health Infographic", type="primary", use_container_width=True):
                with st.spinner(f"Creating custom diet & exercise infographic for '{topic_keyword}'..."):
                    generated_text = poster_bullets
                    if "GEMINI_API_KEY" in st.secrets:
                        try:
                            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                            focus_angles = [
                                "Focus on specific Indian foods to eat, morning exercise, and one habit to avoid.",
                                "Focus on portion control, daily physical activity, and routine self-care.",
                                "Focus on healthy breakfast choices, hydration, and stress/sleep balance."
                            ]
                            chosen_angle = random.choice(focus_angles)
                            tip_prompt = (
                                f"Create exactly 3 short, practical patient self-care bullet points for the topic: '{topic_keyword}' "
                                f"(Clinic specialty: {clinic['specialty']}). {chosen_angle} "
                                f"Each bullet point must be 10 to 14 words long, starting with a strong action verb (Eat, Walk, Avoid, Brush, Practice). "
                                f"Output ONLY the 3 lines without numbers or emojis."
                            )
                            tip_res = client.models.generate_content(
                                model="gemini-3.5-flash-lite",
                                contents=tip_prompt,
                            )
                            generated_text = tip_res.text.strip()
                            st.session_state.ai_generated_tips = generated_text
                        except Exception:
                            pass

                    # Generate Everyday People Activity Illustration matching the keyword
                    art_bytes = fetch_activity_illustration(topic_keyword, clinic["specialty"])
                    if art_bytes:
                        st.session_state.ai_cartoon_bytes = art_bytes
                    
                    final_png = build_infographic_poster_png(
                        clinic, topic_keyword, generated_text, poster_cta, accent_color, st.session_state.ai_cartoon_bytes
                    )
                    st.session_state.final_poster_bytes = final_png
                    save_log(selected_key, clinic["name"], "SEO Poster Created", "-", "-", topic_keyword[:50])
                    st.rerun()

            if st.button("🔄 Update Poster with Edited Tips", use_container_width=True):
                final_png = build_infographic_poster_png(
                    clinic, topic_keyword, poster_bullets, poster_cta, accent_color, st.session_state.ai_cartoon_bytes
                )
                st.session_state.final_poster_bytes = final_png
                st.rerun()

        with col_p2:
            if st.session_state.final_poster_bytes:
                st.image(
                    st.session_state.final_poster_bytes,
                    caption=f"Infographic Poster: {topic_keyword}",
                    use_container_width=True
                )
                st.download_button(
                    "⬇️ Download Health Infographic Poster (PNG)",
                    data=st.session_state.final_poster_bytes,
                    file_name=f"{selected_key}_health_infographic.png",
                    mime="image/png",
                    type="primary",
                    use_container_width=True
                )
            else:
                st.info("Enter any **Keyword / Topic** on the left (e.g., *Diabetes Diet & Yoga*) and click **'🪄 Search & Generate Custom Health Infographic'**!")

    # === PARTNER TAB 3: QR CODE ===
    with tab3:
        st.subheader("📱 Reception Desk Google Review QR Stand")
        review_url_input = st.text_input("Google Review Direct Link", value=clinic["review_link"])
        
        if st.button("Generate Printable QR Card", type="primary"):
            qr = qrcode.QRCode(version=1, box_size=12, border=4)
            qr.add_data(review_url_input)
            qr.make(fit=True)
            qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
            
            card = Image.new("RGB", (600, 800), color="#FFFFFF")
            draw = ImageDraw.Draw(card)
            draw.rectangle([20, 20, 580, 780], outline="#0F4C81", width=8)
            
            font_title = ImageFont.load_default(size=34)
            font_sub = ImageFont.load_default(size=24)
            
            draw.text((50, 60), clinic["name"], fill="#0F4C81", font=font_title)
            draw.text((50, 115), "Scan to Rate Us 5 Stars on Google!", fill="#111827", font=font_sub)
            
            qr_resized = qr_img.resize((420, 420))
            card.paste(qr_resized, (90, 180))
            
            draw.text((85, 640), "Your feedback helps Coimbatore families", fill="#4B5563", font=font_sub)
            draw.text((130, 680), "find trusted medical care. Thank you!", fill="#4B5563", font=font_sub)
            
            buf_qr = io.BytesIO()
            card.save(buf_qr, format="PNG")
            st.image(buf_qr.getvalue(), width=320)
            st.download_button("⬇️ Download Printable QR Card", data=buf_qr.getvalue(), file_name=f"{selected_key}_review_qr.png", mime="image/png")

    # === PARTNER TAB 4: REVIEW REPLY ===
    with tab4:
        st.subheader("⭐ 1-Click Google Review Reply Generator")
        r_patient = st.text_input("Reviewer Name", placeholder="e.g., Suresh Kumar")
        r_type = st.radio("Review Sentiment", ["Positive (5-Star)", "Neutral (3-4 Star)", "Negative (1-2 Star)"], horizontal=True)
        
        if r_type.startswith("Positive"):
            reply_text = (f"மிக்க நன்றி {r_patient}! {clinic['name']}-ன் சிகிச்சையும், {clinic['doctor']} அவர்களின் ஆலோசனையும் உங்களுக்குத் திருப்தி அளித்ததில் "
                          f"எங்களுக்கு மிக்க மகிழ்ச்சி. {clinic['area']} மக்களுக்கு எப்போதும் சிறந்த மருத்துவச் சேவையை வழங்க நாங்கள் கடமைப்பட்டுள்ளோம்!")
        elif r_type.startswith("Neutral"):
            reply_text = (f"உங்கள் கருத்திற்கு நன்றி {r_patient}. {clinic['name']}-ல் எங்கள் சேவையை மேலும் சிறப்பாக்க உங்கள் ஆலோசனைகள் உதவும். "
                          f"மேலும் விவரங்களுக்கு எங்களைத் தொடர்பு கொள்ளவும்: {clinic['phone']}.")
        else:
            reply_text = (f"வணக்கம் {r_patient}, {clinic['name']}-ல் உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு வருந்துகிறோம். உங்கள் அனுபவத்தைச் சரிசெய்ய விரும்புகிறோம். "
                          f"தயவுசெய்து எங்கள் நிர்வாகத்தை நேரடியாக அழைக்கவும்: {clinic['phone']}.")
            
        st.text_area("Ready-to-Copy Google Review Reply:", value=reply_text, height=110)
        if st.button("Log Review Reply Completed"):
            save_log(selected_key, clinic["name"], "Review Reply Generated", r_patient if r_patient else "Patient", "-", r_type)
            st.success("Logged to Clinic Growth Report!")
