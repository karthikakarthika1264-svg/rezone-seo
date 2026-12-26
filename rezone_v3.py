
import streamlit as st
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
import io
import urllib.parse
from datetime import datetime

st.set_page_config(page_title="Rezone Solutions - Local SEO Suite", page_icon="🩺", layout="wide")

CLINICS = {
    "admin": {
        "password": "admin123",
        "name": "Rezone Solutions (Master Admin)",
        "doctor": "Admin",
        "area": "Coimbatore",
        "phone": "9876543210",
        "review_link": "https://g.page"
    },
    "rspuram_clinic": {
        "password": "rs123",
        "name": "Sri Lakshmi Family Clinic",
        "doctor": "Dr. Karthik",
        "area": "RS Puram, Coimbatore",
        "phone": "9842211223",
        "review_link": "https://g.page"
    },
    "saravanampatti_dental": {
        "password": "sd123",
        "name": "Kovai Smile Dental Care",
        "doctor": "Dr. Priya",
        "area": "Saravanampatti, Coimbatore",
        "phone": "9843055667",
        "review_link": "https://g.page"
    }
}

if "activity_log" not in st.session_state:
    st.session_state.activity_log = []

def log_activity(clinic_name, action_type, details):
    st.session_state.activity_log.append({
        "Date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Clinic": clinic_name,
        "Action": action_type,
        "Details": details
    })

if "logged_in_user" not in st.session_state:
    st.session_state.logged_in_user = None

if st.session_state.logged_in_user is None:
    st.title("🩺 Rezone Solutions — Local SEO & Clinic Retention Suite")
    st.subheader("Coimbatore Local SEO Management Portal")
    
    col1, col2 = st.columns([1, 2])
    with col1:
        username = st.text_input("Clinic ID / Username (e.g., rspuram_clinic or admin)")
        password = st.text_input("Password", type="password")
        if st.button("Login", type="primary"):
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

st.sidebar.title("🏥 Rezone Solutions")
if current_user == "admin":
    selected_key = st.sidebar.selectbox(
        "Select Active Clinic:",
        options=[k for k in CLINICS.keys() if k != "admin"],
        format_func=lambda x: CLINICS[x]["name"]
    )
else:
    selected_key = current_user

clinic = CLINICS[selected_key]
st.sidebar.success(f"Active: **{clinic['name']}**\n📍 {clinic['area']}")

if st.sidebar.button("Logout"):
    st.session_state.logged_in_user = None
    st.rerun()

st.title(f"📍 {clinic['name']} — Local SEO Dashboard")
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "💬 1-Click WhatsApp Reminder",
    "🖼️ Auto SEO Poster (PNG)",
    "📱 Review QR Code",
    "⭐ 1-Click Review Reply",
    "📊 Monthly CSV Report"
])

with tab1:
    st.subheader("📲 Patient Review & Next Appointment WhatsApp Sender")
    st.caption("Receptionist tool: Select reminder type, enter patient details, and click Send.")
    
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
        wa_url = "https://whatsapp.com" + "/send?phone=" + clean_phone + "&text=" + encoded_msg
        st.link_button("🚀 Open WhatsApp & Send Message", wa_url, type="primary")
        if st.button("✅ Mark as Sent (Save to Monthly Report)"):
            log_activity(clinic["name"], "WhatsApp Reminder", f"{rem_type} sent to {p_name} ({p_phone})")
            st.success(f"Logged! Reminder for {p_name} saved to report.")
    else:
        st.warning("Enter Patient Name and 10-digit Mobile Number to activate the Send button.")

with tab2:
    st.subheader("🖼️ Google Business Profile SEO Poster Generator")
    col_p1, col_p2 = st.columns(2)
    with col_p1:
        poster_title = st.text_input("Service / Camp Title", value="General Health & Diabetes Checkup")
        poster_offer = st.text_input("Highlight / Timing", value="Evening Consultation: 5:30 PM - 9:00 PM")
        poster_cta = st.text_input("Call to Action", value=f"Book Appointment: {clinic['phone']}")
        bg_color = st.color_picker("Poster Theme Color", "#0F4C81")
        
        if st.button("🎨 Generate SEO Poster", type="primary"):
            img = Image.new("RGB", (1080, 1080), color=bg_color)
            draw = ImageDraw.Draw(img)
            
            draw.rectangle([60, 60, 1020, 1020], fill="#FFFFFF", outline="#E0E0E0", width=6)
            draw.rectangle([60, 60, 1020, 260], fill=bg_color)
            
            font_lg = ImageFont.load_default(size=52)
            font_md = ImageFont.load_default(size=38)
            font_sm = ImageFont.load_default(size=30)
            
            draw.text((100, 110), clinic["name"], fill="#FFFFFF", font=font_lg)
            draw.text((100, 185), f"📍 {clinic['area']}", fill="#E0F2FE", font=font_sm)
            
            draw.text((100, 340), poster_title, fill="#111827", font=font_lg)
            draw.text((100, 440), f"Consultant: {clinic['doctor']}", fill="#374151", font=font_md)
            draw.rectangle([100, 530, 980, 650], fill="#F3F4F6")
            draw.text((120, 565), poster_offer, fill=bg_color, font=font_md)
            
            draw.rectangle([100, 740, 980, 860], fill="#10B981")
            draw.text((140, 780), poster_cta, fill="#FFFFFF", font=font_md)
            draw.text((100, 930), "Trusted Healthcare in Coimbatore | Walk-ins Welcome", fill="#6B7280", font=font_sm)
            
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            byte_im = buf.getvalue()
            
            log_activity(clinic["name"], "SEO Poster Created", poster_title)
            with col_p2:
                st.image(byte_im, caption="Generated Google Maps SEO Poster (1080x1080)", width=400)
                st.download_button("⬇️ Download Poster (PNG)", data=byte_im, file_name=f"{selected_key}_seo_post.png", mime="image/png")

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
