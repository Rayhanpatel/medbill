"""MedBill Streamlit app. Run: streamlit run app.py"""
import io
import json
from pathlib import Path

import streamlit as st

from analyzer import detect_anomalies, generate_letter, parse_bill_text
from prompts import DISCLAIMER_TEXT
from redactor import redact

st.set_page_config(page_title="MedBill", layout="wide")

st.title("MedBill")
st.subheader("Stop paying for medical billing errors.")
st.caption(
    "80% of medical bills contain errors averaging $1,300. "
    "72% of patients do not know how to fight back. MedBill audits any bill in under a minute."
)
st.warning(DISCLAIMER_TEXT, icon="⚠️")


# Cached wrappers so Streamlit reruns (sidebar changes, etc.) do not re-hit Claude.
@st.cache_data(show_spinner=False)
def cached_redact(text: str):
    return redact(text)


@st.cache_data(show_spinner=False)
def cached_parse(redacted_text: str) -> dict:
    return parse_bill_text(redacted_text)


@st.cache_data(show_spinner=False)
def cached_detect(bill_json_str: str) -> dict:
    return detect_anomalies(json.loads(bill_json_str))


@st.cache_data(show_spinner=False)
def cached_letter(bill_json_str: str, anomalies_json_str: str) -> str:
    return generate_letter(json.loads(bill_json_str), json.loads(anomalies_json_str))


@st.cache_data(show_spinner=False)
def cached_ocr(image_bytes: bytes) -> str:
    import pytesseract
    from PIL import Image
    return pytesseract.image_to_string(Image.open(io.BytesIO(image_bytes)))


SAMPLE_PATH = Path(__file__).parent / "samples" / "bill_1.txt"


with st.sidebar:
    st.header("Input")
    mode = st.radio(
        "Input mode",
        ["Use sample bill", "Paste text", "Photo / upload image"],
        label_visibility="collapsed",
    )

    use_sample = False
    pasted = ""
    photo = None

    if mode == "Use sample bill":
        use_sample = st.button("Run sample bill", type="primary")
    elif mode == "Paste text":
        pasted = st.text_area(
            "Bill text",
            height=240,
            placeholder="Paste the text of a medical bill here...",
        )
    else:
        photo = st.camera_input("Snap a bill")
        if photo is None:
            photo = st.file_uploader("Or upload PNG / JPG", type=["png", "jpg", "jpeg"])

    with st.expander("How this works"):
        st.markdown(
            "1. **Image input is OCR'd on this device** using Tesseract. Text input skips this step.\n"
            "2. PHI is redacted **on this device** using MedGemma 4B (medical-domain LLM) plus "
            "Microsoft Presidio as a deterministic safety net.\n"
            "3. Only the redacted text is sent to Claude for structured parsing and anomaly detection.\n"
            "4. A dispute letter is drafted from high-confidence findings only."
        )

bill_text = None
ocr_used = False
if mode == "Use sample bill" and use_sample and SAMPLE_PATH.exists():
    bill_text = SAMPLE_PATH.read_text()
elif mode == "Paste text" and pasted and pasted.strip():
    bill_text = pasted
elif mode == "Photo / upload image" and photo is not None:
    with st.spinner("Reading bill text on-device with Tesseract OCR..."):
        bill_text = cached_ocr(photo.getvalue())
        ocr_used = True

if not bill_text or not bill_text.strip():
    st.info(
        "Choose an input mode in the sidebar: **Use sample bill** for the demo, "
        "**Paste text** to paste bill content, or **Photo / upload image** to snap "
        "or upload a bill image (OCR runs on this device)."
    )
    st.stop()


col1, col2 = st.columns(2)

with col1:
    st.subheader("1. Original bill")
    st.code(bill_text, language=None)

    st.subheader("2. Redacted on-device")
    with st.spinner("Redacting PHI locally..."):
        redacted_text, method = cached_redact(bill_text)
    st.success(f"PHI redacted via {method}. No PHI leaves this device.")
    st.code(redacted_text, language=None)

with col2:
    st.subheader("3. Structured parse")
    with st.spinner("Parsing bill..."):
        try:
            bill = cached_parse(redacted_text)
        except Exception as e:
            st.error(f"Parse failed: {e}")
            st.stop()
    with st.expander("Parsed JSON"):
        st.json(bill)

    st.subheader("4. Findings")
    with st.spinner("Auditing for overcharges..."):
        try:
            anomalies = cached_detect(json.dumps(bill))
        except Exception as e:
            st.error(f"Anomaly detection failed: {e}")
            st.stop()

    overcharge = float(anomalies.get("total_estimated_overcharge") or 0)
    rate = float(anomalies.get("historical_success_rate") or 0.4)
    m1, m2 = st.columns(2)
    m1.metric("Potential recovery", f"${overcharge:,.0f}")
    m2.metric("Historical success when patients dispute", f"{int(rate * 100)}%")

    if not anomalies.get("anomalies"):
        st.info("No anomalies detected in this bill.")
    else:
        for a in anomalies["anomalies"]:
            with st.container(border=True):
                st.markdown(f"**{a.get('type', 'UNKNOWN')}**  `{a.get('confidence', '?')}`")
                st.write(a.get("description", ""))
                st.caption(
                    f"Impact: ${float(a.get('dollar_impact') or 0):,.0f}  |  Evidence: {a.get('evidence', '')}"
                )

    high_conf = [a for a in anomalies.get("anomalies", []) if a.get("confidence") == "HIGH"]
    if high_conf:
        st.subheader("5. Dispute letter")
        with st.spinner("Drafting letter..."):
            try:
                letter = cached_letter(json.dumps(bill), json.dumps(anomalies))
            except Exception as e:
                st.error(f"Letter generation failed: {e}")
                letter = None
        if letter:
            st.text_area("Ready to send", letter, height=380)
            st.download_button("Download letter", letter, file_name="dispute_letter.txt")
