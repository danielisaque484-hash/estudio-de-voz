import asyncio
import base64
import os
import re
from datetime import datetime

import edge_tts
import streamlit as st

# Catálogo amplo de vozes masculinas do Edge TTS (priorizando pt-BR e mantendo outras masculinas)
VOZES_MASCULINAS_CATALOGO = {
    "pt-BR-AntonioNeural": "Antônio (pt-BR)",
    "pt-BR-DonatoNeural": "Donato (pt-BR)",
    "pt-BR-FabioNeural": "Fábio (pt-BR)",
    "pt-BR-HumbertoNeural": "Humberto (pt-BR)",
    "pt-BR-JulioNeural": "Julio (pt-BR)",
    "pt-BR-NicolashNeural": "Nicolash (pt-BR)",
    "pt-BR-ValerioNeural": "Valério (pt-BR)",
    "pt-PT-DuarteNeural": "Duarte (pt-PT)",
    "en-US-AndrewNeural": "Andrew (en-US)",
    "en-US-AndrewMultilingualNeural": "Andrew Multi (en-US)",
    "en-US-BrianNeural": "Brian (en-US)",
    "en-US-BrianMultilingualNeural": "Brian Multi (en-US)",
    "en-US-ChristopherNeural": "Christopher (en-US)",
    "en-US-EricNeural": "Eric (en-US)",
    "en-US-GuyNeural": "Guy (en-US)",
    "en-US-RogerNeural": "Roger (en-US)",
    "en-US-SteffanNeural": "Steffan (en-US)",
    "en-GB-RyanNeural": "Ryan (en-GB)",
    "en-GB-ThomasNeural": "Thomas (en-GB)",
    "es-ES-AlvaroNeural": "Álvaro (es-ES)",
    "es-MX-JorgeNeural": "Jorge (es-MX)",
    "ja-JP-KeitaNeural": "Keita (ja-JP)",
    "ja-JP-DaichiNeural": "Daichi (ja-JP)",
}

PRESETS_MASCULINOS = {
    "Padrão": (0, 0),
    "Grave / Anime": (6, -16),
    "Rápido / Edit": (18, -10),
    "Narrador Pesado": (-6, -18),
    "Sussurro / Tensão": (-14, -12),
}


def limpar(texto):
    linhas = []
    for linha in texto.splitlines():
        if re.match(r"^\s*\**\s*(t[íi]tulo|hashtags?)\s*\**\s*:", linha, re.I):
            continue
        linha = re.sub(r"#\w+", "", linha).replace("**", "")
        linha = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", linha).strip()
        if linha:
            linhas.append(linha)
    return "\n".join(linhas)


@st.cache_data(ttl=3600, show_spinner=False)
def carregar_vozes_masculinas():
    async def _fetch():
        return await edge_tts.list_voices()

    try:
        vozes = asyncio.run(_fetch())
    except Exception:
        vozes = []

    encontradas = {}
    for v in vozes:
        if v.get("Gender") == "Male":
            short_name = v.get("ShortName", "")
            locale = v.get("Locale", "")
            if short_name:
                encontradas[short_name] = f"{short_name} ({locale})"

    if encontradas:
        return dict(
            sorted(
                encontradas.items(),
                key=lambda item: (not item[0].startswith("pt-BR"), item[1]),
            )
        )
    return VOZES_MASCULINAS_CATALOGO


async def gerar(texto, voz, vel, tom):
    fala = edge_tts.Communicate(texto, voz, rate=f"{vel:+d}%", pitch=f"{tom:+d}Hz")
    audio = bytearray()
    async for parte in fala.stream():
        if parte["type"] == "audio":
            audio.extend(parte["data"])
    return bytes(audio)


def carregar_imagem_fundo_base64(uploaded_file):
    # 1) Imagem enviada pelo usuário na interface
    if uploaded_file is not None:
        raw = uploaded_file.getvalue()
        mime = uploaded_file.type or "image/png"
        return base64.b64encode(raw).decode("utf-8"), mime

    # 2) Arquivos locais opcionais no repositório (ex.: assets/luffy_bg.png ou luffy.jpg)
    candidatos = [
        ("assets/luffy_bg.png", "image/png"),
        ("assets/luffy_bg.jpg", "image/jpeg"),
        ("assets/luffy.png", "image/png"),
        ("assets/luffy.jpg", "image/jpeg"),
        ("luffy.png", "image/png"),
        ("luffy.jpg", "image/jpeg"),
    ]
    for caminho, mime in candidatos:
        if os.path.exists(caminho):
            with open(caminho, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8"), mime
    return None, None


def aplicar_tema_luffy(bg_b64, mime, escurecimento, blur_px):
    if bg_b64:
        bg_css = f"""
            background-image:
                linear-gradient(180deg, rgba(10, 12, 20, {escurecimento}), rgba(18, 10, 14, {min(1.0, escurecimento + 0.14)})),
                url("data:{mime};base64,{bg_b64}");
            background-size: cover;
            background-position: center top;
            background-attachment: fixed;
        """
    else:
        bg_css = f"""
            background:
                radial-gradient(circle at 18% 12%, rgba(255, 59, 48, 0.30), transparent 42%),
                radial-gradient(circle at 85% 18%, rgba(255, 196, 0, 0.22), transparent 40%),
                linear-gradient(160deg, rgba(10, 12, 20, {escurecimento}), rgba(22, 10, 16, 0.96));
        """

    st.markdown(
        f"""
        <style>
            .stApp {{
                {bg_css}
                color: #f8fafc;
            }}
            .block-container {{
                max-width: 920px;
                padding-top: 2rem;
                padding-bottom: 3rem;
            }}
            .luffy-hero {{
                background: rgba(15, 18, 29, 0.72);
                backdrop-filter: blur({blur_px}px);
                border: 1px solid rgba(255, 204, 0, 0.35);
                border-left: 6px solid #ff3b30;
                border-radius: 18px;
                padding: 18px 22px;
                margin-bottom: 18px;
                box-shadow: 0 14px 36px rgba(0, 0, 0, 0.45);
            }}
            .luffy-badge {{
                display: inline-block;
                background: linear-gradient(90deg, #ff3b30, #ff9500);
                color: #fff;
                font-weight: 800;
                font-size: 0.75rem;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                padding: 4px 10px;
                border-radius: 999px;
                margin-bottom: 8px;
            }}
            .luffy-title {{
                margin: 0;
                font-size: 2rem;
                font-weight: 900;
                letter-spacing: -0.02em;
                color: #fff;
                text-shadow: 0 2px 14px rgba(255, 59, 48, 0.45);
            }}
            .luffy-sub {{
                margin: 6px 0 0 0;
                color: #e2e8f0;
                font-size: 0.95rem;
            }}
            div[data-testid="stVerticalBlock"] > div:has(div.stTextArea),
            div[data-testid="stExpander"] {{
                background: rgba(15, 18, 29, 0.70);
                backdrop-filter: blur({blur_px}px);
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 16px;
                padding: 10px;
            }}
            .stTextInput input, .stTextArea textarea, div[data-baseweb="select"] > div {{
                background-color: rgba(10, 13, 22, 0.85) !important;
                color: #f8fafc !important;
                border-color: rgba(255, 204, 0, 0.35) !important;
                border-radius: 12px !important;
            }}
            .stButton > button, .stDownloadButton > button {{
                width: 100%;
                border: none !important;
                border-radius: 12px !important;
                padding: 0.65rem 1.1rem !important;
                font-weight: 800 !important;
                letter-spacing: 0.02em;
                color: #fff !important;
                background: linear-gradient(135deg, #d90429 0%, #ff5400 60%, #ffb703 100%) !important;
                box-shadow: 0 8px 22px rgba(217, 4, 41, 0.35) !important;
                transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease !important;
            }}
            .stButton > button:hover, .stDownloadButton > button:hover {{
                transform: translateY(-2px) scale(1.01);
                filter: brightness(1.08);
                box-shadow: 0 12px 28px rgba(255, 183, 3, 0.45) !important;
            }}
            .stButton > button:active, .stDownloadButton > button:active {{
                transform: translateY(0px) scale(0.99);
            }}
            .audio-card {{
                background: rgba(15, 18, 29, 0.78);
                backdrop-filter: blur({blur_px}px);
                border: 1px solid rgba(255, 183, 3, 0.32);
                border-radius: 16px;
                padding: 14px 16px;
                margin-bottom: 12px;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


st.set_page_config(page_title="Estúdio de Voz • Gear 5 Studio", page_icon="🏴‍☠️", layout="centered")

with st.sidebar:
    st.markdown("### 🎨 Fundo & Visual")
    upload_bg = st.file_uploader("Enviar foto do Luffy (PNG/JPG)", type=["png", "jpg", "jpeg", "webp"])
    escurecimento = st.slider("Escurecer fundo", 0.35, 0.92, 0.72, 0.02)
    blur_px = st.slider("Vidro fosco (blur)", 0, 18, 8, 1)
    st.caption("Dica: salve a imagem em `assets/luffy_bg.png` no GitHub para carregar automático.")

bg_b64, mime = carregar_imagem_fundo_base64(upload_bg)
aplicar_tema_luffy(bg_b64, mime, escurecimento, blur_px)

st.markdown(
    """
    <div class="luffy-hero">
        <div class="luffy-badge">🏴‍☠️ Vozes Masculinas • Edge TTS</div>
        <h1 class="luffy-title">Estúdio de Voz — Modo Luffy</h1>
        <p class="luffy-sub">Cole seu roteiro, escolha uma voz masculina e gere seu MP3 com visual personalizado.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

vozes_disponiveis = carregar_vozes_masculinas()

with st.expander("🔎 Filtros e presets rápidos", expanded=True):
    filtro_idioma = st.text_input("Filtrar por idioma/código (ex.: pt-BR, en-, es-, ja-)", value="").strip().lower()
    opcoes_ids = [
        k for k, label in vozes_disponiveis.items()
        if not filtro_idioma or filtro_idioma in k.lower() or filtro_idioma in label.lower()
    ]
    if not opcoes_ids:
        opcoes_ids = list(vozes_disponiveis.keys())

    st.caption(f"{len(opcoes_ids)} vozes masculinas carregadas")

    col_p, col_v = st.columns([1, 2])
    with col_p:
        preset_nome = st.selectbox("Preset", list(PRESETS_MASCULINOS))
    vel_padrao, tom_padrao = PRESETS_MASCULINOS[preset_nome]

    with col_v:
        default_idx = opcoes_ids.index("pt-BR-AntonioNeural") if "pt-BR-AntonioNeural" in opcoes_ids else 0
        voz = st.selectbox(
            "Escolha uma voz masculina",
            opcoes_ids,
            index=default_idx,
            format_func=lambda k: vozes_disponiveis.get(k, VOZES_MASCULINAS_CATALOGO.get(k, k)),
        )

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        vel = st.slider("Velocidade (%)", -50, 50, vel_padrao)
    with col_s2:
        tom = st.slider("Tom em Hz (mais baixo = mais grave)", -50, 50, tom_padrao)

texto_bruto = st.text_area("📜 Cole o roteiro inteiro", height=230, placeholder="Digite ou cole seu roteiro aqui...")
texto = limpar(texto_bruto)
if texto:
    c1, c2 = st.columns(2)
    c1.metric("Palavras", len(texto.split()))
    c2.metric("Duração estimada", f"~{round(len(texto.split()) / 3)}s")

if st.button("⚡ Gerar voz", type="primary"):
    if not texto:
        st.warning("Cole um roteiro primeiro.")
    else:
        try:
            with st.spinner("Gerando áudio..."):
                audio_bytes = asyncio.run(gerar(texto, voz, vel, tom))
            historico = st.session_state.setdefault("historico", [])
            historico.insert(0, (f"{datetime.now():%H-%M-%S}", voz, audio_bytes))
            del historico[10:]
            st.success("Áudio gerado com sucesso!")
        except Exception as erro:
            st.error(f"Não deu para gerar. Detalhe: {erro}")

if st.session_state.get("historico"):
    st.markdown("### 🎧 Áudios gerados agora")
    for i, (hora, nome, audio) in enumerate(st.session_state.historico):
        st.markdown(f'<div class="audio-card"><strong>{nome}</strong> • {hora}', unsafe_allow_html=True)
        st.audio(audio, format="audio/mp3")
        st.download_button(
            "📥 Baixar MP3",
            audio,
            f"narracao-{nome}-{hora}.mp3",
            "audio/mpeg",
            key=f"baixar-{i}-{hora}",
        )
        st.markdown("</div>", unsafe_allow_html=True)
