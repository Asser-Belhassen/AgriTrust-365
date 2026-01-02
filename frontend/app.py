import streamlit as st
import requests
import tempfile
import os

st.set_page_config(page_title="Assistant IA Assurance", layout="wide")

st.title("🤖 Assistant IA Assurance")

backend_base = st.sidebar.text_input("Server address", value="http://127.0.0.1:8000")

# Sidebar: System status & contract upload
st.sidebar.markdown("---")
st.sidebar.markdown("**System**")

# Check backend connectivity
try:
    resp = requests.get(f"{backend_base}/openapi.json", timeout=5)
    if resp.status_code == 200:
        st.sidebar.success("✅ System ready")
    else:
        st.sidebar.error(f"❌ System error: {resp.status_code}")
except Exception as e:
    st.sidebar.error(f"❌ System unavailable")

# Contract upload
st.sidebar.markdown("---")
st.sidebar.markdown("**Upload Your Contract**")
uploaded_file = st.sidebar.file_uploader("Choose a PDF contract", type="pdf")

if uploaded_file is not None:
    if st.sidebar.button("📤 Load This Contract"):
        try:
            # Send the file to the backend
            files = {"file": (uploaded_file.name, uploaded_file, "application/pdf")}
            resp = requests.post(f"{backend_base}/chat/upload", files=files, timeout=60)
            resp.raise_for_status()
            st.sidebar.success("✅ Contract loaded!")
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"❌ Failed to load contract")

st.markdown("---")

st.header("1️⃣ Ask About Your Contract")
st.write("Have a question about your insurance coverage? Ask here.")
contract_question = st.text_area("Your question", height=120, key="contract_q")
col1, col2 = st.columns(2)
with col1:
    if st.button("Get Answer"):
        try:
            resp = requests.post(f"{backend_base}/chat/", json={"question": contract_question}, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            st.success("Answer received")
            st.write(data.get("answer") or data)
        except Exception as e:
            st.error(f"Error: {e}")

with col2:
    st.write("**Examples:**")
    st.write("- What is the deductible?")
    st.write("- What coverage is included?")
    st.write("- When am I covered?")

st.markdown("---")

st.header("2️⃣ Submit a Claim")
st.write("Report an incident or loss to your insurance company.")
with st.form(key="claim_form"):
    claim_date = st.date_input("Date of incident")
    claim_type = st.selectbox("Type of incident", ["Accident", "Theft", "Fire", "Other"])
    claim_description = st.text_area("What happened?", height=120)
    submit_claim = st.form_submit_button("Submit Claim")
    if submit_claim:
        payload = {"date": str(claim_date), "type": claim_type, "description": claim_description}
        try:
            resp = requests.post(f"{backend_base}/chat/claim", json=payload, timeout=15)
            resp.raise_for_status()
            result = resp.json()
            if result.get("status") == "ok":
                st.success(result.get("message", "Claim submitted successfully"))
            else:
                st.error(f"Error: {result.get('message', 'Unknown error')}")
        except Exception as e:
            st.error(f"Error: {e}")

st.markdown("---")

st.header("3️⃣ Check Fraud Risk")
st.write("Assess the risk level for a potential claim.")
with st.form(key="fraud_form"):
    amt = st.number_input("Claim amount ($)", min_value=0.0, value=0.0, step=100.0)
    prev = st.number_input("Number of previous claims", min_value=0, value=0, step=1)
    details = st.text_area("Additional details (optional)", height=100)
    submit_fraud = st.form_submit_button("Check Risk")
    if submit_fraud:
        payload = {"amount": float(amt), "previous_claims": int(prev), "details": details}
        try:
            resp = requests.post(f"{backend_base}/chat/fraud", json=payload, timeout=15)
            resp.raise_for_status()
            result = resp.json()
            score = result.get("fraud_score", 0)
            flagged = result.get("flagged", False)
            if flagged:
                st.error(f"⚠️ Risk detected: Score {score:.1%}")
            else:
                st.success(f"✅ Low risk: Score {score:.1%}")
        except Exception as e:
            st.error(f"Error: {e}")

st.markdown("---")

st.sidebar.markdown("**How to Use**")
st.sidebar.markdown("""
1. Upload your insurance contract (PDF)
2. Click "📤 Load This Contract"
3. Ask questions or submit information below

**Need help?**
- Make sure System shows ✅ ready
- Upload a PDF file first
- Ask specific questions for better answers
""")
st.sidebar.markdown("---")
