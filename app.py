"""MedBill Streamlit app. Run: streamlit run app.py"""
import io
import json
import threading
from pathlib import Path

import av
import numpy as np
import streamlit as st
from streamlit_webrtc import WebRtcMode, webrtc_streamer

from analyzer import detect_anomalies, generate_letter, parse_bill_text
from prompts import DISCLAIMER_TEXT
from redactor import redact


class BillFrameProcessor:
    """WebRTC video processor that holds the latest frame for snapshot.

    State lives on the processor instance (not st.session_state) because the
    `recv` callback runs on a streamlit-webrtc worker thread where Streamlit's
    session-state machinery is not safe to touch.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None

    def recv(self, frame: "av.VideoFrame") -> "av.VideoFrame":
        bgr = frame.to_ndarray(format="bgr24")
        with self._lock:
            self._frame = bgr
        return frame

    def latest(self) -> np.ndarray | None:
        with self._lock:
            return None if self._frame is None else self._frame.copy()


def _encode_frame_jpeg(bgr: np.ndarray, quality: int = 92) -> bytes:
    """Encode a BGR ndarray to JPEG bytes via PIL."""
    from PIL import Image as PILImage

    rgb = bgr[:, :, ::-1]
    pil = PILImage.fromarray(rgb)
    bio = io.BytesIO()
    pil.save(bio, format="JPEG", quality=quality)
    return bio.getvalue()

st.set_page_config(page_title="MedBill", layout="wide")

st.title("MedBill")
st.subheader("Stop paying for medical billing errors.")
st.caption(
    "80% of medical bills contain errors averaging $1,300. "
    "72% of patients do not know how to fight back. MedBill audits any bill in under a minute."
)
st.warning(DISCLAIMER_TEXT, icon="⚠️")


# Cached wrappers so Streamlit reruns (sidebar changes, etc.) do not re-hit Claude.
@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def cached_redact(text: str):
    return redact(text)


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def cached_parse(redacted_text: str) -> dict:
    return parse_bill_text(redacted_text)


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def cached_detect(bill_json_str: str) -> dict:
    return detect_anomalies(json.loads(bill_json_str))


@st.cache_data(show_spinner=False, max_entries=20, ttl=3600)
def cached_letter(bill_json_str: str, anomalies_json_str: str) -> str:
    return generate_letter(json.loads(bill_json_str), json.loads(anomalies_json_str))


@st.cache_data(show_spinner=False, max_entries=10, ttl=600)
def cached_ocr(image_bytes: bytes) -> str:
    """OCR with multiple strategies; returns the result with the most text.

    Phone photos of bills vary wildly: flash glare, low light, weird angles.
    No single preprocessing pipeline wins. We try several and pick the best.
    """
    import pytesseract
    from PIL import Image, ImageOps
    base = Image.open(io.BytesIO(image_bytes))
    base = ImageOps.exif_transpose(base)

    strategies = []

    # 1. Raw image, default Tesseract (best for clean digital images like a PNG file)
    try:
        strategies.append(pytesseract.image_to_string(base))
    except Exception:
        strategies.append("")

    # 2. Grayscale only, PSM 6 (handles weird angles without losing detail to clipping)
    try:
        g = base.convert("L")
        strategies.append(pytesseract.image_to_string(g, config="--psm 6"))
    except Exception:
        strategies.append("")

    # 3. Grayscale + gentle autocontrast, PSM 6 (helps low-contrast prints)
    try:
        g2 = base.convert("L")
        g2 = ImageOps.autocontrast(g2)
        strategies.append(pytesseract.image_to_string(g2, config="--psm 6"))
    except Exception:
        strategies.append("")

    return max(strategies, key=lambda s: len(s.strip()))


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

    if "captured_jpeg" not in st.session_state:
        st.session_state.captured_jpeg = None

    if mode == "Use sample bill":
        use_sample = st.button("Run sample bill", type="primary")
    elif mode == "Paste text":
        pasted = st.text_area(
            "Bill text",
            height=240,
            placeholder="Paste the text of a medical bill here...",
        )
    else:
        st.caption(
            "**Live camera** — full phone resolution (1080p ideal). "
            "Tap **START**, frame the bill, then **Capture**."
        )
        ctx = webrtc_streamer(
            key="bill-camera",
            mode=WebRtcMode.SENDONLY,
            media_stream_constraints={
                "video": {
                    "width": {"ideal": 1920},
                    "height": {"ideal": 1080},
                    "facingMode": {"ideal": "environment"},
                },
                "audio": False,
            },
            video_processor_factory=BillFrameProcessor,
            async_processing=True,
        )
        cap_col, clr_col = st.columns(2)
        with cap_col:
            if st.button(
                "📸 Capture",
                use_container_width=True,
                type="primary",
                disabled=not (ctx and ctx.state.playing and ctx.video_processor),
            ):
                snap = ctx.video_processor.latest() if ctx and ctx.video_processor else None
                if snap is not None:
                    st.session_state.captured_jpeg = _encode_frame_jpeg(snap)
                    st.rerun()
                else:
                    st.toast("No frame yet — wait for the camera to start.", icon="⏳")
        with clr_col:
            if st.button("Clear", use_container_width=True):
                st.session_state.captured_jpeg = None
                st.rerun()

        with st.expander("Or upload from photos"):
            uploaded = st.file_uploader(
                "Upload bill image",
                type=["png", "jpg", "jpeg"],
                help=(
                    "On iPhone, tap → 'Take Photo' to use the native Camera app "
                    "at full resolution. Or pick an existing image from Photo Library."
                ),
            )
            if uploaded is not None:
                st.session_state.captured_jpeg = uploaded.getvalue()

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
captured_jpeg = st.session_state.get("captured_jpeg") if mode == "Photo / upload image" else None

if mode == "Use sample bill" and use_sample and SAMPLE_PATH.exists():
    bill_text = SAMPLE_PATH.read_text()
elif mode == "Paste text" and pasted and pasted.strip():
    bill_text = pasted
elif mode == "Photo / upload image" and captured_jpeg is not None:
    with st.spinner("Reading bill text on-device with Tesseract OCR..."):
        bill_text = cached_ocr(captured_jpeg)
        ocr_used = True

# Photo mode with sparse OCR output: show a clear warning, the captured image,
# and the raw OCR text so the user can see exactly what Tesseract worked with.
if mode == "Photo / upload image" and captured_jpeg is not None and len(bill_text.strip() if bill_text else "") < 80:
    chars = len(bill_text.strip() if bill_text else "")
    st.warning(
        f"On-device OCR only read **{chars} characters** from this image. "
        "Likely glare, blur, low light, or an angled shot. "
        "Try recapturing closer or under brighter light, or upload a higher-quality file.",
        icon="📷",
    )
    cA, cB = st.columns([2, 1])
    with cA:
        st.markdown("**Captured image (what Tesseract was given):**")
        st.image(captured_jpeg, use_container_width=True)
    with cB:
        st.markdown("**Raw OCR output:**")
        st.code(bill_text.strip() if bill_text else "(empty)", language=None)
    st.stop()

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
