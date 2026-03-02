import streamlit as st
import requests
import base64
from audio_recorder_streamlit import audio_recorder

# ============================================================
# CONFIGURACIÓN - API Gateway
# ============================================================
LAMBDA_UPLOAD_URL     = "https://"
LAMBDA_TRANSCRIBE_URL = "https://"
LAMBDA_POLLY_URL      = "https://"


st.set_page_config(page_title="Audio ↔ Texto", layout="wide")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600&display=swap');
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
        background-color: #1a1a1a;
        color: #e0e0e0;
    }
    .stApp { background-color: #1a1a1a; }
    h1, h2, h3 { color: #ffffff; }
    .section-title {
        font-size: 1.3rem;
        font-weight: 600;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 8px;
    }
    .stButton > button {
        background-color: #2d2d2d;
        color: #e0e0e0;
        border: 1px solid #444;
        border-radius: 6px;
        width: 100%;
    }
    .stTextArea textarea {
        background-color: #2d2d2d !important;
        color: #e0e0e0 !important;
        border: 1px solid #444 !important;
    }
    div[data-testid="column"] {
        background-color: #222;
        padding: 1.5rem;
        border-radius: 10px;
    }
    .status-msg {
        padding: 8px;
        border-radius: 5px;
        margin-bottom: 5px;
        font-size: 0.9rem;
    }
    .status-success { color: #2ecc71; border-left: 3px solid #2ecc71; background: #1b2e25; }
    .status-error { color: #e74c3c; border-left: 3px solid #e74c3c; background: #2e1b1b; }
    .success-box {
        background: #1e3a2f;
        border: 1px solid #2d6a4f;
        border-radius: 8px;
        padding: 12px;
        margin-top: 10px;
        color: #b7e4c7;
    }
    .error-debug {
        background: #441111;
        color: #ffcccc;
        padding: 10px;
        border-radius: 5px;
        font-family: monospace;
        font-size: 0.8rem;
        margin-top: 10px;
        white-space: pre-wrap;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================
# FPara ver porque no esta funcionando xD
# ============================================================
def render_status(step_name, success=True):
    icon = "✅" if success else "❌"
    css_class = "status-success" if success else "status-error"
    st.markdown(f'<div class="status-msg {css_class}">{icon} {step_name}</div>', unsafe_allow_html=True)

# ============================================================

col1, col2 = st.columns(2)

# ─────────────────────────────────────────────
#izquierda
# ─────────────────────────────────────────────
with col1:
    st.markdown('<div class="section-title">🎙️ Audio → Texto (Transcribe)</div>', unsafe_allow_html=True)
    
    input_mode = st.radio("Método de entrada:", ["Grabar ahora", "Subir archivo"], horizontal=True)
    audio_bytes = None

    if input_mode == "Grabar ahora":
        st.write("Haz clic para grabar:")
        audio_bytes = audio_recorder(
            text="",
            recording_color="#e74c3c",
            neutral_color="#666666",
            icon_name="microphone",
            icon_size="3x",
        )
        if audio_bytes:
            st.audio(audio_bytes, format="audio/wav")
    else:
        uploaded = st.file_uploader("Sube un archivo de audio", type=["wav", "mp3", "m4a"])
        if uploaded:
            audio_bytes = uploaded.read()
            st.audio(audio_bytes)

    if st.button(" Transcribir", disabled=(audio_bytes is None)):
        status_container = st.container() 
        
        with st.spinner("Procesando pasos..."):
            try:
                # subir a S3
                audio_b64 = base64.b64encode(audio_bytes).decode()
                r = requests.post(LAMBDA_UPLOAD_URL, json={"audio_base64": audio_b64}, timeout=30)
                
                if r.status_code == 200:
                    upload_data = r.json()
                    status_container.markdown('<div class="status-msg status-success">Audio guardado en AWS S3</div>', unsafe_allow_html=True)
                    
                    # lLamar a Transcribe
                    r2 = requests.post(LAMBDA_TRANSCRIBE_URL, json={
                        "bucket": upload_data["bucket"],
                        "s3_key": upload_data["s3_key"]
                    }, timeout=120)
                    
                    if r2.status_code == 200:
                        status_container.markdown('<div class="status-msg status-success">Transcripción completada</div>', unsafe_allow_html=True)
                        transcript = r2.json().get("transcript", "")
                        st.session_state["transcript_text"] = transcript
                        st.markdown(f'<div class="success-box"><b>Resultado:</b><br>{transcript}</div>', unsafe_allow_html=True)
                    else:
                        status_container.markdown('<div class="status-msg status-error">Fallo en Transcribe</div>', unsafe_allow_html=True)
                        st.markdown(f'<div class="error-debug">Detalle: {r2.text}</div>', unsafe_allow_html=True)
                else:
                    status_container.markdown('<div class="status-msg status-error">Fallo al subir a S3</div>', unsafe_allow_html=True)
                    st.markdown(f'<div class="error-debug">Detalle del servidor:\n{r.text}</div>', unsafe_allow_html=True)
            
            except Exception as e:
                st.error("Error crítico de ejecución")
                st.exception(e)

# ─────────────────────────────────────────────
# derecha
# ─────────────────────────────────────────────
with col2:
    st.markdown('<div class="section-title"> Texto → Audio (Polly)</div>', unsafe_allow_html=True)
    
    default_text = st.session_state.get("transcript_text", "")
    text_input = st.text_area("Texto a convertir:", value=default_text, height=150)

    c1, c2 = st.columns(2)
    with c1:
        voice = st.selectbox("Voz", ["Lucia", "Conchita", "Mia", "Miguel", "Penelope"])
        engine = st.selectbox("Motor", ["neural", "standard"])
    with c2:
        fmt = st.selectbox("Formato", ["mp3", "ogg_vorbis"])

    if st.button("🎵 Generar Audio", disabled=(not text_input.strip())):
        status_polly = st.container()
        with st.spinner("Generando voz..."):
            try:
                r = requests.post(LAMBDA_POLLY_URL, json={
                    "text": text_input,
                    "voice_id": voice,
                    "engine": engine,
                    "output_format": fmt
                }, timeout=30)
                
                if r.status_code == 200:
                    status_polly.markdown('<div class="status-msg status-success"> Audio generado con AWS Polly</div>', unsafe_allow_html=True)
                    audio_out_b64 = r.json()["audio_base64"]
                    audio_out_bytes = base64.b64decode(audio_out_b64)
                    mime = "audio/mpeg" if fmt == "mp3" else "audio/ogg"
                    
                    st.audio(audio_out_bytes, format=mime)
                    st.download_button("⬇ Descargar", data=audio_out_bytes, file_name=f"polly.{fmt}", mime=mime)
                else:
                    status_polly.markdown('<div class="status-msg status-error"> Error en síntesis de voz</div>', unsafe_allow_html=True)
                    st.markdown(f'<div class="error-debug">{r.text}</div>', unsafe_allow_html=True)
            except Exception as e:
                status_polly.markdown('<div class="status-msg status-error"> Error de conexión</div>', unsafe_allow_html=True)
                st.exception(e)