import streamlit as st
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import urllib.parse
import textwrap
import os
from datetime import datetime, timezone, timedelta
from google import genai
from google.genai import types
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Rezone Solutions - Local SEO Suite", page_icon="🩺", layout="wide")

# --- INDIAN STANDARD TIME (IST) ---
IST = timezone(timedelta(hours=5, minutes=30))

# --- AUTO-DETECT LOGO (.png / .jpg / .jpeg) ---
LOGO_PATH = None
for fname in ["logo.png", "logo.jpg", "logo.jpeg", "Logo.png", "Logo.jpg", "Logo.jpeg"]:
    if os.path.exists(fname):
        LOGO_PATH = fname
        break

# --- GOOGLE SHEETS PERMANENT DATABASE CONNECTION (WITH FALLBACK) ---
SHEET_NAME = "Rezone_Clinic_Logs"
LOCAL_BACKUP_CSV = "clinic_progress_logs.csv"
COLUMNS = ["Date", "Clinic_ID", "Clinic_Name", "Action_Type", "Patient_Name", "Patient_Phone", "Details"]

def get_gsheet_worksheet():
    if "gcp_service_account" not in st.secrets:
        return None
    try:
        scopes = [
            "https://googleapis.com",
            "https://googleapis.com"
        ]
        creds = Credentials.from_service_account_info(
            dict(st.secrets["gcp_service_account"]), scopes=scopes
        )
        client = gspread.authorize(creds)
        sheet = client.open(SHEET_NAME).sheet1
        return sheet
    except Exception:
        return None

def load_logs():
    ws = get_gsheet_worksheet()
    if ws is not None:
        try:
            records = ws.get_all_records()
            if records:
                return pd.DataFrame(records)
            return pd.DataFrame(columns=COLUMNS)
        except Exception:
            pass
    if os.path.exists(LOCAL_BACKUP_CSV):
        return pd.read_csv(LOCAL_BACKUP_CSV)
    return pd.DataFrame(columns=COLUMNS)

def save_log(clinic_id, clinic_name, action_type, patient_name, patient_phone, details):
    ist_now = datetime.now(IST).strftime("%Y-%m-%d %I:%M %p")
    row_values = [ist_now, clinic_id, clinic_name, action_type, patient_name, str(patient_phone), details]
    
    ws = get_gsheet_worksheet()
    if ws is not None:
        try:
            if not ws.row_values(1):
                ws.append_row(COLUMNS)
            ws.append_row(row_values)
            return
        except Exception:
            pass

    df = load_logs()
    new_row = pd.DataFrame([dict(zip(COLUMNS, row_values))])
    df = pd.concat([df, new_row], ignore_index=True)
    df.to_csv(LOCAL_BACKUP_CSV, index=False)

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
    "admin": {
        "password": "admin123",
        "name": "Rezone Solutions (Master Admin)",
        "doctor": "Admin",
        "specialty": "Healthcare Local SEO & Growth",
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

if "ai_generated_tip" not in st.session_state:
    st.session_state.ai_generated_tip = ""

if "ai_cartoon_bytes" not in st.session_state:
    st.session_state.ai_cartoon_bytes = None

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
        <h1>🩺 Rezone Solutions — Local SEO & Clinic Retention Suite</h1>
        <p>Coimbatore Local SEO Management Portal • Automated Reviews, Reminders & AI Cartoon Posters</p>
    </div>
    """, unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 1.3])
    with col1:
        with st.form("login_form"):
            st.subheader("🔐 Portal Login")
            username = st.text_input("Clinic ID / Username (e.g., rspuram_clinic or admin)")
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
        **Demo Login Credentials:**
        * **Master Admin (SEO & Progress Reports):** `admin` / `admin123`
        * **Clinic 1 (RS Puram Reception):** `rspuram_clinic` / `rs123`
        * **Clinic 2 (Saravanampatti Reception):** `saravanampatti_dental` / `sd123`
        """)
    st.stop()

current_user = st.session_state.logged_in_user
is_admin = (current_user == "admin")

# --- SIDEBAR ---
if LOGO_PATH:
    st.sidebar.image(LOGO_PATH, use_container_width=True)

st.sidebar.title("🏥 Rezone Solutions")
if is_admin:
    st.sidebar.caption("🛡️ Master Admin Mode")
    selected_key = st.sidebar.selectbox(
        "Manage Client Clinic:",
        options=[k for k in CLINICS.keys() if k != "admin"],
        format_func=lambda x: CLINICS[x]["name"]
    )
    if get_gsheet_worksheet() is not None:
        st.sidebar.success("☁️ Google Sheets Sync: ACTIVE")
    else:
        st.sidebar.warning("⚠️ Local Storage Mode (Add gcp_service_account in Secrets for Permanent Sync)")
else:
    st.sidebar.caption("👩‍⚕️ Clinic Reception Desk")
    selected_key = current_user

clinic = CLINICS[selected_key]
st.sidebar.info(f"Active: **{clinic['name']}**\n\n👨‍⚕️ {clinic['doctor']}\n📍 {clinic['area']}")

if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.ai_generated_tip = ""
    st.session_state.ai_cartoon_bytes = None
    st.session_state.ready_chat = None
    st.rerun()

# Load Logs
logs_df = load_logs()
clinic_logs = logs_df[logs_df["Clinic_ID"] == selected_key] if not logs_df.empty else pd.DataFrame()

# --- DASHBOARD HEADER & LIVE KPI CARDS ---
st.markdown(f"""
<div class="hero-banner">
    <h1>📍 {clinic['name']} — {'Master SEO & Progress Portal' if is_admin else 'Reception WhatsApp Desk'}</h1>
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
    st.markdown(f'<div class="stat-card purple"><div class="stat-title">Admin SEO Tasks</div><div class="stat-val">{seo_tasks}</div></div>', unsafe_allow_html=True)

# ==============================================================================
# VIEW 1: CLINIC RECEPTIONIST VIEW
# ==============================================================================
if not is_admin:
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
# VIEW 2: MASTER ADMIN VIEW
# ==============================================================================
else:
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Clinic Progress & Reports",
        "🎨 3D Cartoon AI Poster",
        "📱 Review QR Code",
        "⭐ 1-Click Review Reply"
    ])

    # === ADMIN TAB 1: PROGRESS REPORTS ===
    with tab1:
        st.subheader(f"📈 Monthly Progress Report — {clinic['name']}")
        st.caption("Synced with Google Sheets — survives app reboots and updates automatically.")

        if not logs_df.empty:
            st.markdown("#### 🏥 Overall Network Summary (All Clinics)")
            summary_df = logs_df.groupby(["Clinic_Name", "Action_Type"]).size().unstack(fill_value=0)
            st.dataframe(summary_df, use_container_width=True)

            st.markdown(f"#### 📋 Detailed Patient & Work Log ({clinic['name']})")
            if not clinic_logs.empty:
                st.dataframe(clinic_logs[["Date", "Action_Type", "Patient_Name", "Patient_Phone", "Details"]].iloc[::-1], use_container_width=True)
                csv_data = clinic_logs.to_csv(index=False).encode("utf-8")
                st.download_button(
                    label=f"⬇️ Download {clinic['name']} Monthly Progress Report (CSV)",
                    data=csv_data,
                    file_name=f"{selected_key}_progress_report.csv",
                    mime="text/csv",
                    type="primary"
                )
            else:
                st.info(f"No patient logs recorded yet for {clinic['name']}.")
        else:
            st.info("No activity recorded yet across clinics.")

    # === ADMIN TAB 2: 3D CARTOON AI ILLUSTRATION POSTER ===
    with tab2:
        st.subheader("🎨 3D Cartoon Medical Illustration & Health Tip Poster")
        st.caption("Creates cute 3D Pixar-style cartoon medical artwork + doctor health tip (not a boring pamphlet!).")
        col_p1, col_p2 = st.columns([1.1, 1])
        
        with col_p1:
            st.info(f"Specialty: **{clinic['specialty']}** ({clinic['doctor']})")
            if st.button("🪄 Generate 3D Cartoon & AI Health Tip", type="primary", use_container_width=True):
                if "GEMINI_API_KEY" not in st.secrets:
                    st.error("GEMINI_API_KEY missing in Streamlit Secrets! Add it in Manage App -> Settings -> Secrets.")
                else:
                    with st.spinner(f"AI is writing tip & drawing 3D cartoon for {clinic['doctor']}..."):
                        try:
                            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                            # 1. Generate Doctor-Specific Health Tip
                            tip_prompt = (
                                f"Write 1 short, friendly daily patient health tip in simple English "
                                f"specifically related to '{clinic['specialty']}' for {clinic['doctor']} at {clinic['name']}. "
                                f"Keep it under 18 words. No emojis, plain text only."
                            )
                            tip_res = client.models.generate_content(
                                model="gemini-3.5-flash-lite",
                                contents=tip_prompt,
                            )
                            tip_clean = tip_res.text.strip()
                            st.session_state.ai_generated_tip = tip_clean

                            # 2. Generate Cute 3D Cartoon Medical Illustration using Imagen
                            art_prompt = (
                                f"Cute 3D Pixar-style friendly cartoon illustration representing healthcare tip: '{tip_clean}' "
                                f"for {clinic['specialty']}. Bright pastel medical colors, clean soft background, "
                                f"cheerful Indian doctor or cute healthy character, NO text, NO words, NO letters in the image."
                            )
                            img_res = client.models.generate_images(
                                model="imagen-3.0-generate-002",
                                prompt=art_prompt,
                                config=types.GenerateImagesConfig(
                                    number_of_images=1,
                                    aspect_ratio="1:1",
                                    output_mime_type="image/png"
                                )
                            )
                            for generated_image in img_res.generated_images:
                                st.session_state.ai_cartoon_bytes = generated_image.image.image_bytes
                        except Exception as e:
                            st.error(f"AI Generation Note: {e}")

            poster_title = st.text_input("Poster Tagline", value="DOCTOR'S DAILY HEALTH TIP")
            poster_offer = st.text_area(
                "Health Tip Text",
                value=st.session_state.ai_generated_tip if st.session_state.ai_generated_tip else "Click 'Generate 3D Cartoon & AI Health Tip' above!",
                height=80
            )
            poster_cta = st.text_input("Clinic Contact Footer", value=f"Appointments: {clinic['phone']} | {clinic['area']}")
            accent_color = st.color_picker("Card Accent Color", "#0F4C81")
            
            if st.button("🖼️ Assemble Final Cartoon Poster (PNG)", use_container_width=True):
                # Create modern social media card (1080x1200)
                canvas = Image.new("RGB", (1080, 1200), color="#F8FAFC")
                draw = ImageDraw.Draw(canvas)
                
                # Top Rounded-Style Clinic Header
                draw.rectangle([0, 0, 1080, 170], fill=accent_color)
                font_lg = ImageFont.load_default(size=46)
                font_md = ImageFont.load_default(size=34)
                font_sm = ImageFont.load_default(size=26)
                
                draw.text((50, 35), clinic["name"], fill="#FFFFFF", font=font_lg)
                draw.text((50, 105), f"{clinic['doctor']} • {clinic['specialty']}", fill="#BAE6FD", font=font_sm)
                
                # Center 3D Cartoon Artwork (620x620)
                if st.session_state.ai_cartoon_bytes:
                    cartoon_img = Image.open(io.BytesIO(st.session_state.ai_cartoon_bytes)).convert("RGB")
                    cartoon_img = cartoon_img.resize((620, 620))
                    canvas.paste(cartoon_img, (230, 200))
                else:
                    draw.rectangle([230, 200, 850, 820], fill="#E0F2FE", outline=accent_color, width=4)
                    draw.text((340, 490), "3D Cartoon Preview Area", fill=accent_color, font=font_md)
                
                # Bottom Speech-Bubble Style Tip Card
                draw.rectangle([60, 845, 1020, 1085], fill="#FFFFFF", outline=accent_color, width=4)
                draw.text((90, 865), f"💡 {poster_title}", fill=accent_color, font=font_sm)
                
                wrapped_lines = textwrap.wrap(poster_offer, width=44)
                y_text = 915
                for line in wrapped_lines[:3]:
                    draw.text((90, y_text), line, fill="#1E293B", font=font_md)
                    y_text += 46
                
                # Bottom Contact Bar
                draw.rectangle([0, 1115, 1080, 1200], fill="#0D9488")
                draw.text((50, 1140), f"📞 {poster_cta}", fill="#FFFFFF", font=font_md)
                
                buf = io.BytesIO()
                canvas.save(buf, format="PNG")
                byte_im = buf.getvalue()
                
                save_log(selected_key, clinic["name"], "SEO Poster Created", "-", "-", poster_offer[:50])
                with col_p2:
                    st.image(byte_im, caption="3D Cartoon Health Tip Poster (WhatsApp Status & Google Post Ready)", use_container_width=True)
                    st.download_button("⬇️ Download Cartoon Poster (PNG)", data=byte_im, file_name=f"{selected_key}_cartoon_tip.png", mime="image/png", use_container_width=True)

    # === ADMIN TAB 3: QR CODE ===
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

    # === ADMIN TAB 4: REVIEW REPLY ===
    with tab4:
        st.subheader("⭐ 1-Click Google Review Reply Generator")
        r_patient = st.text_input("Reviewer Name", placeholder="e.g., Suresh Kumar")
        r_type = st.radio("Review Sentiment", ["Positive (5-Star)", "Neutral (3-4 Star)", "Negative (1-2 Star)"], horizontal=True)
        
        if r_type.startswith("Positive"):
            reply_text = (f"மிக்க நன்றி {r_patient}! {clinic['name']}-ன் சிகிச்சையும், {clinic['doctor']} அவர்களின் ஆலோசனையும் உங்களுக்குத் திருப்தி அளித்ததில் "
                          f"எங்களுக்கு மிக்க மகிழ்ச்சி. {clinic['area']} மக்களுக்கு எப்போதும் சிறந்த மருத்துவச் சேவையை வழங்க நாங்கள் கடமைப்பட்டுள்ளோம்!")
        elif r_type.startswith("Neutral"):
            reply_text = (f"உங்கள் நேரத்தை ஒதுக்கி கருத்து தெரிவித்ததற்கு நன்றி {r_patient}. அடுத்த முறை நீங்கள் {clinic['name']}-க்கு வரும்போது "
                          f"இன்னும் சிறப்பான மற்றும் விரைவான அனுபவத்தை வழங்க நாங்கள் தொடர்ந்து முயற்சிப்போம்.")
        else:
            reply_text = (f"உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு நாங்கள் மனப்பூர்வமாக வருந்துகிறோம் {r_patient}. நோயாளிகளின் நேரத்தையும் ஆரோக்கியத்தையும் நாங்கள் மிகவும் மதிக்கிறோம். "
                          f"தயவுசெய்து {clinic['phone']} என்ற எண்ணில் எங்களைத் தொடர்பு கொள்ளவும், நாங்கள் உடனடியாக சரிசெய்கிறோம். — {clinic['name']}")
            
        st.text_area("Copy & Paste this Reply into Google Business Profile:", value=reply_text, height=130)
        if st.button("📋 Log Reply Activity"):
            save_log(selected_key, clinic["name"], "Review Reply Generated", r_patient, "-", f"{r_type} reply")
            st.success("Reply logged to progress report!")
