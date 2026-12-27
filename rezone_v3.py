import streamlit as st
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import urllib.parse
import textwrap
import os
from datetime import datetime
from google import genai

st.set_page_config(page_title="Rezone Solutions - Local SEO Suite", page_icon="🩺", layout="wide")

# --- AUTO-DETECT LOGO (.png / .jpg / .jpeg) ---
LOGO_PATH = None
for fname in ["logo.png", "logo.jpg", "logo.jpeg", "Logo.png", "Logo.jpg", "Logo.jpeg"]:
    if os.path.exists(fname):
        LOGO_PATH = fname
        break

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
    .stat-title {
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #6B7280;
        font-weight: 600;
    }
    .stat-val {
        font-size: 20px;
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

if "activity_log" not in st.session_state:
    st.session_state.activity_log = []

if "ai_generated_tip" not in st.session_state:
    st.session_state.ai_generated_tip = ""

def log_activity(clinic_name, action_type, details):
    st.session_state.activity_log.append({
        "Date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Clinic": clinic_name,
        "Action": action_type,
        "Details": details
    })

if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None

# --- LOGIN PAGE ---
if st.session_state.logged_in_user is None:
    if LOGO_PATH:
        c_l1, c_l2, c_l3 = st.columns([1.4, 1, 1.4])
        with c_l2:
            st.image(LOGO_PATH, use_container_width=True)

    st.markdown("""
    <div class="hero-banner" style="text-align: center;">
        <h1>🩺 Rezone Solutions — Local SEO & Clinic Retention Suite</h1>
        <p>Coimbatore Local SEO Management Portal • Automated Reviews, Reminders & AI Posters</p>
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
                    st.rerun()
                else:
                    st.error("Invalid Username or Password!")
    with col2:
        st.info("""
        **Demo Login Credentials:**
        * **Master Admin:** `admin` / `admin123`
        * **Clinic 1 (RS Puram):** `rspuram_clinic` / `rs123`
        * **Clinic 2 (Saravanampatti):** `saravanampatti_dental` / `sd123`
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
        "Select Active Clinic:",
        options=[k for k in CLINICS.keys() if k != "admin"],
        format_func=lambda x: CLINICS[x]["name"]
    )
else:
    st.sidebar.caption("👩‍⚕️ Clinic Reception Desk")
    selected_key = current_user

clinic = CLINICS[selected_key]
st.sidebar.success(f"Active: **{clinic['name']}**\n\n👨‍⚕️ {clinic['doctor']}\n📍 {clinic['area']}")

if st.sidebar.button("🚪 Logout", use_container_width=True):
    st.session_state.logged_in_user = None
    st.session_state.ai_generated_tip = ""
    st.rerun()

# --- CATCHY DASHBOARD HEADER & KPI CARDS ---
st.markdown(f"""
<div class="hero-banner">
    <h1>📍 {clinic['name']} — Local SEO Dashboard</h1>
    <p>👨‍⚕️ {clinic['doctor']} • {clinic['specialty']} • {clinic['area']}</p>
</div>
""", unsafe_allow_html=True)

k1, k2, k3 = st.columns(3)
with k1:
    st.markdown(f'<div class="stat-card"><div class="stat-title">Consultant</div><div class="stat-val">{clinic["doctor"]}</div></div>', unsafe_allow_html=True)
with k2:
    sent_count = len(st.session_state.activity_log)
    st.markdown(f'<div class="stat-card teal"><div class="stat-title">Session Actions Logged</div><div class="stat-val">{sent_count} Tasks</div></div>', unsafe_allow_html=True)
with k3:
    mode_label = "Full SEO Admin" if is_admin else "WhatsApp Desk"
    st.markdown(f'<div class="stat-card amber"><div class="stat-title">Portal Access</div><div class="stat-val">{mode_label}</div></div>', unsafe_allow_html=True)

# --- ROLE-BASED TABS ---
if is_admin:
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "💬 1-Click WhatsApp Reminder",
        "🤖 AI & Auto SEO Poster",
        "📱 Review QR Code",
        "⭐ 1-Click Review Reply",
        "📊 Monthly CSV Report"
    ])
else:
    tab1, = st.tabs(["💬 1-Click WhatsApp Reminder"])

# === TAB 1: 1-CLICK WHATSAPP REMINDER (MOBILE + WEB + PC SOFTWARE) ===
with tab1:
    st.subheader("📲 Patient Review & Next Appointment WhatsApp Sender")
    st.caption("Receptionist tool: Works seamlessly on Mobile App, Laptop Browser (WhatsApp Web) & PC Software.")
    
    c1, c2 = st.columns(2)
    with c1:
        p_name = st.text_input("Patient Name (நோயாளி பெயர்)", placeholder="e.g., Ramesh")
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
        msg = (f"வணக்கம் {p_name},\n\nஇன்று *{clinic['name']}*-க்கு வருகை தந்து *{doc_name}* அவர்களிடம் ஆலோசனை பெற்றதற்கு மிக்க நன்றி. "
               f"எங்கள் மருத்துவச் சேவை திருப்தி அளித்திருந்தால், கீழே உள்ள லிங்க்கை கிளிக் செய்து உங்கள் *5-Star Review*-ஐப் பகிருமாறு கேட்டுக்கொள்கிறோம்:\n"
               f"👉 {clinic['review_link']}\n\nநன்றி! — *{clinic['name']}, {clinic['area']}*")
    elif rem_type.startswith("2."):
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் நீங்கள் பரிசோதனை செய்து 6 மாதங்கள் நிறைவடைந்துவிட்டன. "
               f"வழக்கமான பரிசோதனைக்கு (Routine Checkup) *{doc_name}* அவர்களைச் சந்திக்க முன்பதிவு செய்ய அழைக்கவும்: *{clinic['phone']}*\n\n"
               f"இடம்: *{clinic['name']}, {clinic['area']}*")
    elif rem_type.startswith("3."):
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் *{doc_name}* அவர்களுடனான உங்கள் அடுத்த பிசியோதெரபி / ஆர்த்தோ சிகிச்சை (Next Sitting) "
               f"*{next_date.strftime('%d-%m-%Y')}* அன்று திட்டமிடப்பட்டுள்ளது. நேரத்தை மாற்ற அழைக்கவும்: *{clinic['phone']}*")
    elif rem_type.startswith("4."):
        msg = (f"வணக்கம் {p_name},\n\nஉங்கள் குழந்தையின் அடுத்த தடுப்பூசி (Vaccination Due) தேதி *{next_date.strftime('%d-%m-%Y')}* அன்று *{clinic['name']}*-ல் உள்ளது. "
               f"*{doc_name}* அவர்களிடம் முன்பதிவு செய்ய அழைக்கவும்: *{clinic['phone']}*")
    else:
        msg = (f"வணக்கம் {p_name},\n\n*{clinic['name']}*-ல் நீங்கள் எடுத்த *X-Ray / பரிசோதனை அறிக்கையை (Report)* *{doc_name}* அவர்களிடம் காண்பித்து "
               f"ஆலோசனை பெறுவதற்கான நினைவூட்டல் இது. தொடர்புக்கு: *{clinic['phone']}*")

    st.text_area("Message Preview (Auto-Generated):", value=msg, height=160)

    if p_name and len(p_phone) >= 10:
        clean_phone = "91" + p_phone.strip()[-10:]
        encoded_msg = urllib.parse.quote(msg)
        
        # 3 Universal Links for Mobile App, WhatsApp Web, and PC Desktop Software
        wa_mobile_url = f"whatsapp://send?phone={clean_phone}&text={encoded_msg}"
        wa_web_url = "https://whatsapp.com" + "/send?phone=" + clean_phone + "&text=" + encoded_msg
        
        st.markdown("**Choose your device to send:**")
        b1, b2, b3 = st.columns(3)
        with b1:
            st.link_button("📱 Mobile / PC App", wa_mobile_url, type="primary", use_container_width=True)
        with b2:
            st.link_button("💻 WhatsApp Web (Laptop)", wa_web_url, type="secondary", use_container_width=True)
        with b3:
            if st.button("✅ Mark as Sent (Log)", use_container_width=True):
                log_activity(clinic["name"], "WhatsApp Reminder", f"{rem_type} sent to {p_name} ({p_phone})")
                st.success(f"Logged! Reminder for {p_name} saved.")
    else:
        st.warning("Enter Patient Name and 10-digit Mobile Number to activate the Send buttons.")

# === ADMIN-ONLY TABS ===
if is_admin:
    with tab2:
        st.subheader("🤖 AI Doctor-Specific Health Tip & SEO Poster Generator")
        col_p1, col_p2 = st.columns([1.1, 1])
        
        with col_p1:
            poster_mode = st.radio(
                "Choose Poster Content Mode:",
                ["✨ AI Doctor Health Tip (Auto-Generated)", "📝 Custom Camp / Service Offer"],
                horizontal=True
            )
            
            if "AI Doctor" in poster_mode:
                st.info(f"Specialty Detected: **{clinic['specialty']}** ({clinic['doctor']})")
                if st.button("🪄 Generate Fresh AI Health Tip", use_container_width=True):
                    if "GEMINI_API_KEY" not in st.secrets:
                        st.error("GEMINI_API_KEY missing in Streamlit Secrets! Add it in Manage App -> Settings -> Secrets.")
                    else:
                        with st.spinner(f"Writing health tip for {clinic['doctor']}..."):
                            try:
                                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                                prompt = (
                                    f"Write 1 short, practical, trustworthy daily patient health tip in simple English "
                                    f"specifically related to '{clinic['specialty']}' for {clinic['doctor']} at {clinic['name']} in Coimbatore. "
                                    f"Keep it under 22 words. No emojis, no hashtags, plain text only."
                                )
                                response = client.models.generate_content(
                                    model="gemini-2.5-flash",
                                    contents=prompt,
                                )
                                st.session_state.ai_generated_tip = response.text.strip()
                            except Exception as e:
                                st.error(f"AI Error: {e}")

                default_title = "DAILY DOCTOR HEALTH TIP"
                default_body = st.session_state.ai_generated_tip if st.session_state.ai_generated_tip else "Click 'Generate Fresh AI Health Tip' above to create a specialty tip!"
            else:
                default_title = "General Health & Diabetes Checkup"
                default_body = "Evening Consultation: 5:30 PM - 9:00 PM"

            poster_title = st.text_input("Service / Camp / Tip Title", value=default_title)
            poster_offer = st.text_area("Highlight / Timing / AI Tip", value=default_body, height=90)
            poster_cta = st.text_input("Call to Action", value=f"Book Appointment: {clinic['phone']}")
            bg_color = st.color_picker("Poster Theme Color", "#0F4C81")
            
            if st.button("🎨 Generate SEO Poster", type="primary", use_container_width=True):
                img = Image.new("RGB", (1080, 1080), color=bg_color)
                draw = ImageDraw.Draw(img)
                
                draw.rectangle([60, 60, 1020, 1020], fill="#FFFFFF", outline="#E0E0E0", width=6)
                draw.rectangle([60, 60, 1020, 260], fill=bg_color)
                
                font_lg = ImageFont.load_default(size=52)
                font_md = ImageFont.load_default(size=38)
                font_sm = ImageFont.load_default(size=30)
                
                draw.text((100, 110), clinic["name"], fill="#FFFFFF", font=font_lg)
                draw.text((100, 185), f"{clinic['doctor']} | {clinic['area']}", fill="#E0F2FE", font=font_sm)
                
                draw.text((100, 320), poster_title, fill="#111827", font=font_md)
                
                draw.rectangle([100, 410, 980, 680], fill="#F3F4F6", outline="#D1D5DB", width=3)
                wrapped_lines = textwrap.wrap(poster_offer, width=36)
                y_text = 440
                for line in wrapped_lines[:4]:
                    draw.text((120, y_text), line, fill=bg_color, font=font_md)
                    y_text += 55
                
                draw.rectangle([100, 740, 980, 860], fill="#10B981")
                draw.text((140, 780), poster_cta, fill="#FFFFFF", font=font_md)
                draw.text((100, 930), "Trusted Healthcare in Coimbatore | Walk-ins Welcome", fill="#6B7280", font=font_sm)
                
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                byte_im = buf.getvalue()
                
                log_activity(clinic["name"], "SEO Poster Created", poster_title)
                with col_p2:
                    st.image(byte_im, caption="Generated Google Maps SEO Poster (1080x1080)", use_container_width=True)
                    st.download_button("⬇️ Download Poster (PNG)", data=byte_im, file_name=f"{selected_key}_seo_post.png", mime="image/png", use_container_width=True)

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
            log_activity(clinic["name"], "Review Reply Generated", f"{r_type} reply for {r_patient}")
            st.success("Reply logged to monthly report!")

    with tab5:
        st.subheader("📊 Monthly Client Work & Insights Report")
        if st.session_state.activity_log:
            df = pd.DataFrame(st.session_state.activity_log)
            st.dataframe(df, use_container_width=True)
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download Monthly Report (CSV / Excel)", data=csv, file_name=f"{selected_key}_monthly_report.csv", mime="text/csv")
        else:
            st.info("No activities logged yet in this session. Generate a poster or send a WhatsApp reminder to see logs here!")
