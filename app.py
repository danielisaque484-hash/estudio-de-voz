import asyncio
import os
import tempfile
from datetime import datetime

import edge_tts
import streamlit as st

st.set_page_config(
    page_title="Vozes Masculinas em Português — Modo Luffy",
    page_icon="🏴‍☠️",
    layout="centered",
)

st.markdown(
    """
    <style>
        .stApp {
            background: radial-gradient(circle at 50% 0%, rgba(185, 28, 28, 0.25), transparent 55%),
                        linear-gradient(180deg, #06070c, #11080c);
            color: #f4f4f5;
        }
        .luffy-banner {
            border: 1px solid rgba(239, 68, 68, 0.45);
            border-radius: 16px;
            padding: 20px;
            background: linear-gradient(135deg, rgba(127, 29, 29, 0.35), rgba(17, 24, 39, 0.85));
            margin-bottom: 16px;
        }
        .luffy-badge {
            display: inline-block;
            background: #ea580c;
            color: #fff;
            font-weight: 800;
            font-size: 12px;
            padding: 4px 10px;
            border-radius: 999px;
            letter-spacing: 0.04em;
            margin-bottom: 10px;
        }
        .stButton > button, .stDownloadButton > button {
            width: 100%;
            border-radius: 12px !important;
            font-weight: 800 !important;
            background: linear-gradient(135deg, #7f1d1d, #b91c1c) !important;
            color: #fff !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="luffy-banner">
        <div class="luffy-badge">🏴‍☠️ MODO LUFFY • SÓ VOZES MASCULINAS EM PORTUGUÊS</div>
        <h1 style="margin:0; font-size:2.1rem; line-height:1.15;">Estúdio de Voz — Modo Luffy</h1>
        <p style="margin:8px 0 0 0; color:#e4e4e7;">
            Apenas vozes masculinas em português (pt-BR e pt-PT), com variações de voz grossa, fina, grave e aguda.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

ESTILOS_VOZ = {
    "Luffy Épico (Rápido)": {"rate": "+12%", "pitch": "+4Hz"},
    "Grossa / Grave Pesada": {"rate": "-12%", "pitch": "-22Hz"},
    "Grossa / Narrador": {"rate": "-6%", "pitch": "-14Hz"},
    "Média Natural": {"rate": "+0%", "pitch": "+0Hz"},
    "Fina / Aguda": {"rate": "+6%", "pitch": "+14Hz"},
    "Fina / Jovem Rápida": {"rate": "+16%", "pitch": "+20Hz"},
    "Grave Intensa (Impacto)": {"rate": "-18%", "pitch": "-28Hz"},
}


@st.cache_data(ttl=3600, show_spinner=False)
def listar_vozes_masculinas_pt() -> list[dict]:
    async def _buscar():
        voices = await edge_tts.list_voices()
        masc = [
            v
            for v in voices
            if v.get("Locale", "").lower().startswith("pt-")
            and str(v.get("Gender", "")).lower() == "male"
        ]
        masc.sort(key=lambda x: (x.get("Locale", ""), x.get("ShortName", "")))
        return masc

    try:
        vozes = asyncio.run(_buscar())
        if vozes:
            return vozes
    except Exception:
        pass

    return [
        {"ShortName": "pt-BR-AntonioNeural", "Locale": "pt-BR", "Gender": "Male"},
        {"ShortName": "pt-PT-DuarteNeural", "Locale": "pt-PT", "Gender": "Male"},
    ]


async def _gerar_mp3(texto: str, voz: str, rate: str, pitch: str) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        caminho = tmp.name
    try:
        com = edge_tts.Communicate(texto, voz, rate=rate, pitch=pitch)
        await com.save(caminho)
        with open(caminho, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(caminho):
            os.remove(caminho)


vozes_masc = listar_vozes_masculinas_pt()
mapa_vozes = {
    f"{v['ShortName']} ({v.get('Locale', 'pt')})": v["ShortName"]
    for v in vozes_masc
}

col1, col2 = st.columns(2)
regiao = col1.selectbox("Região", ["Todas (pt-BR / pt-PT)", "pt-BR", "pt-PT"])
if regiao != "Todas (pt-BR / pt-PT)":
    filtradas = {k: v for k, v in mapa_vozes.items() if regiao in k} or mapa_vozes
else:
    filtradas = mapa_vozes

estilo_nome = col2.selectbox("Tipo de voz masculina", list(ESTILOS_VOZ.keys()))
voz_label = st.selectbox("Voz base masculina", list(filtradas.keys()))
voz_escolhida = filtradas[voz_label]

cfg = ESTILOS_VOZ[estilo_nome]
ajuste_extra_pitch = st.slider("Ajuste fino de grave / agudo (Hz)", -20, 20, 0, step=2)
ajuste_extra_rate = st.slider("Ajuste fino de velocidade (%)", -25, 25, 0, step=5)

pitch_base = int(cfg["pitch"].replace("Hz", ""))
rate_base = int(cfg["rate"].replace("%", ""))

pitch_final = f"{pitch_base + ajuste_extra_pitch:+d}Hz"
rate_final = f"{rate_base + ajuste_extra_rate:+d}%"

texto = st.text_area(
    "Roteiro em português",
    height=150,
    placeholder="Opa! Eu vou ser o rei dos piratas!",
)

if st.button("🏴‍☠️ Gerar Voz Masculina (Modo Luffy)", type="primary"):
    limpo = texto.strip()
    if not limpo:
        st.warning("Digite um roteiro antes de gerar.")
    else:
        with st.spinner("Gerando áudio..."):
            audio_bytes = asyncio.run(_gerar_mp3(limpo, voz_escolhida, rate_final, pitch_final))
        st.session_state["audio_luffy_masc"] = audio_bytes
        st.success(f"Gerado: {voz_escolhida} • {estilo_nome}")

if st.session_state.get("audio_luffy_masc"):
    st.audio(st.session_state["audio_luffy_masc"], format="audio/mp3")
    st.download_button(
        "📥 Baixar MP3",
        st.session_state["audio_luffy_masc"],
        file_name=f"luffy-voz-masculina-{datetime.now():%H%M%S}.mp3",
        mime="audio/mpeg",
    )
