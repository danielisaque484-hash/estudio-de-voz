import asyncio
import base64
import os
import tempfile
from datetime import datetime

import edge_tts
import streamlit as st

st.set_page_config(
    page_title="Estúdio de Vozes Masculinas (PT)",
    page_icon="🎙️",
    layout="centered",
)

ESTILOS_VOZ = {
    "Grossa / Grave Pesada": {"rate": -14, "pitch": -24},
    "Grossa / Locutor": {"rate": -6, "pitch": -14},
    "Média Natural": {"rate": 0, "pitch": 0},
    "Fina / Aguda": {"rate": 8, "pitch": 14},
    "Fina / Jovem Rápida": {"rate": 18, "pitch": 22},
    "Grave Intensa": {"rate": -20, "pitch": -30},
}

FRASES_TESTE = {
    "Impacto / Trailer": "O mundo inteiro vai ouvir o que está prestes a acontecer.",
    "Narrativa": "Em noites silenciosas, cada palavra pesa mais do que o aço.",
    "Rápida / Dinâmica": "Fala rápido, direto ao ponto, sem perder o ritmo.",
    "Saudação": "Olá meu criador, Isaque, é o meu nome.",
}

if "pitch_hz" not in st.session_state:
    st.session_state["pitch_hz"] = -14
if "rate_pct" not in st.session_state:
    st.session_state["rate_pct"] = -6
if "texto_voz" not in st.session_state:
    st.session_state["texto_voz"] = ""
if "historico_audios" not in st.session_state:
    st.session_state["historico_audios"] = []
if "bg_image_b64" not in st.session_state:
    st.session_state["bg_image_b64"] = None
if "bg_image_mime" not in st.session_state:
    st.session_state["bg_image_mime"] = "image/jpeg"
if "bg_overlay" not in st.session_state:
    st.session_state["bg_overlay"] = 0.72
if "mostrar_menu_fundo" not in st.session_state:
    st.session_state["mostrar_menu_fundo"] = False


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


async def _gerar_mp3(texto: str, voz: str, rate_pct: int, pitch_hz: int) -> bytes:
    rate_str = f"{rate_pct:+d}%"
    pitch_str = f"{pitch_hz:+d}Hz"
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        caminho = tmp.name
    try:
        com = edge_tts.Communicate(texto, voz, rate=rate_str, pitch=pitch_str)
        await com.save(caminho)
        with open(caminho, "rb") as f:
            return f.read()
    finally:
        if os.path.exists(caminho):
            os.remove(caminho)


def aplicar_estilo(nome: str):
    cfg = ESTILOS_VOZ[nome]
    st.session_state["rate_pct"] = cfg["rate"]
    st.session_state["pitch_hz"] = cfg["pitch"]


def aplicar_css_fundo():
    overlay = st.session_state["bg_overlay"]
    if st.session_state["bg_image_b64"]:
        mime = st.session_state["bg_image_mime"]
        b64 = st.session_state["bg_image_b64"]
        bg_rule = f"""
            background:
                linear-gradient(rgba(7, 8, 13, {overlay}), rgba(17, 11, 16, {overlay})),
                url("data:{mime};base64,{b64}") center center / cover no-repeat fixed;
        """
    else:
        bg_rule = """
            background: radial-gradient(circle at 50% 0%, rgba(220, 38, 38, 0.16), transparent 55%),
                        linear-gradient(180deg, #07080d, #110b10);
        """

    st.markdown(
        f"""
        <style>
            .stApp {{
                {bg_rule}
                color: #f4f4f5;
            }}
            .criador-box {{
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 14px;
                padding: 14px 16px;
                background: rgba(14, 16, 24, 0.78);
                backdrop-filter: blur(6px);
                margin-bottom: 12px;
            }}
            .stButton > button, .stDownloadButton > button {{
                width: 100%;
                border-radius: 12px !important;
                font-weight: 700 !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )


aplicar_css_fundo()

col_topo_txt, col_tres_pontos = st.columns([6, 1])
with col_topo_txt:
    st.markdown(
        """
        <div class="criador-box">
            <div style="font-size:0.95rem; color:#fca5a5; font-weight:700;">
                Olá meu criador, Isaque — é o meu nome.
            </div>
            <h1 style="margin:4px 0 0 0; font-size:1.75rem;">🎙️ Estúdio Interativo — Vozes Masculinas (PT)</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_tres_pontos:
    if st.button("⋯", help="Opções de fundo"):
        st.session_state["mostrar_menu_fundo"] = not st.session_state["mostrar_menu_fundo"]

if st.session_state["mostrar_menu_fundo"]:
    with st.container(border=True):
        st.markdown("**🖼️ Coloca uma foto da sua galeria de fundo**")
        foto_fundo = st.file_uploader(
            "Escolha uma imagem da galeria",
            type=["png", "jpg", "jpeg", "webp"],
            key="uploader_fundo_galeria",
        )
        if foto_fundo is not None:
            st.session_state["bg_image_b64"] = base64.b64encode(foto_fundo.getvalue()).decode("utf-8")
            st.session_state["bg_image_mime"] = foto_fundo.type or "image/jpeg"
            st.rerun()

        st.session_state["bg_overlay"] = st.slider(
            "Escurecimento do fundo para leitura",
            min_value=0.20,
            max_value=0.92,
            value=float(st.session_state["bg_overlay"]),
            step=0.04,
        )
        col_limpar, col_fechar = st.columns(2)
        if col_limpar.button("🗑️ Remover foto de fundo"):
            st.session_state["bg_image_b64"] = None
            st.rerun()
        if col_fechar.button("Fechar menu"):
            st.session_state["mostrar_menu_fundo"] = False
            st.rerun()

st.caption("Apenas vozes masculinas em português (pt-BR e pt-PT) com presets rápidos, teste instantâneo e histórico.")

vozes_masc = listar_vozes_masculinas_pt()
mapa_vozes = {
    f"{v['ShortName']} ({v.get('Locale', 'pt')})": v["ShortName"]
    for v in vozes_masc
}

col_reg, col_voz = st.columns([1, 2])
regiao = col_reg.selectbox("Região", ["Todas (pt-BR / pt-PT)", "pt-BR", "pt-PT"])
if regiao != "Todas (pt-BR / pt-PT)":
    filtradas = {k: v for k, v in mapa_vozes.items() if regiao in k} or mapa_vozes
else:
    filtradas = mapa_vozes

voz_label = col_voz.selectbox("Voz masculina", list(filtradas.keys()))
voz_escolhida = filtradas[voz_label]

st.markdown("### ⚡ Perfis de voz (1 clique)")
cols_estilo = st.columns(3)
for idx, nome_estilo in enumerate(ESTILOS_VOZ):
    with cols_estilo[idx % 3]:
        if st.button(nome_estilo, key=f"btn_estilo_{idx}"):
            aplicar_estilo(nome_estilo)
            st.rerun()

col_p, col_r = st.columns(2)
pitch_hz = col_p.slider("Tom (grave / agudo em Hz)", -40, 40, value=st.session_state["pitch_hz"], step=2)
rate_pct = col_r.slider("Velocidade (%)", -40, 40, value=st.session_state["rate_pct"], step=2)
st.session_state["pitch_hz"] = pitch_hz
st.session_state["rate_pct"] = rate_pct

st.markdown("### 💬 Frases rápidas para testar")
cols_frase = st.columns(4)
for idx, (rotulo, frase) in enumerate(FRASES_TESTE.items()):
    with cols_frase[idx]:
        if st.button(rotulo, key=f"btn_frase_{idx}"):
            st.session_state["texto_voz"] = frase
            st.rerun()

texto = st.text_area(
    "Texto em português",
    value=st.session_state["texto_voz"],
    height=140,
    placeholder="Digite ou cole o texto que você quer transformar em voz masculina...",
)
st.session_state["texto_voz"] = texto

col_gen, col_prev = st.columns([2, 1])
gerar_clicado = col_gen.button("🎙️ Gerar Áudio", type="primary")
previa_clicada = col_prev.button("🔊 Prévia rápida")

if gerar_clicado or previa_clicada:
    base_texto = texto.strip() if gerar_clicado else (texto.strip() or FRASES_TESTE["Saudação"])
    if not base_texto:
        st.warning("Digite um texto antes de gerar o áudio.")
    else:
        with st.spinner("Gerando voz masculina..."):
            audio_bytes = asyncio.run(_gerar_mp3(base_texto, voz_escolhida, rate_pct, pitch_hz))
        registro = {
            "hora": datetime.now().strftime("%H:%M:%S"),
            "voz": voz_escolhida,
            "pitch": f"{pitch_hz:+d}Hz",
            "rate": f"{rate_pct:+d}%",
            "trecho": base_texto[:45] + ("..." if len(base_texto) > 45 else ""),
            "audio": audio_bytes,
        }
        st.session_state["historico_audios"].insert(0, registro)
        st.session_state["historico_audios"] = st.session_state["historico_audios"][:6]

if st.session_state["historico_audios"]:
    atual = st.session_state["historico_audios"][0]
    st.markdown("### 🎧 Resultado atual")
    st.write(f"**{atual['voz']}** • Tom: `{atual['pitch']}` • Velocidade: `{atual['rate']}`")
    st.audio(atual["audio"], format="audio/mp3")
    st.download_button(
        "📥 Baixar MP3 atual",
        atual["audio"],
        file_name=f"voz-masculina-{datetime.now():%H%M%S}.mp3",
        mime="audio/mpeg",
    )

    if len(st.session_state["historico_audios"]) > 1:
        with st.expander(f"🕘 Histórico da sessão ({len(st.session_state['historico_audios'])} áudios)"):
            for i, item in enumerate(st.session_state["historico_audios"]):
                st.markdown(f"**{item['hora']}** — {item['voz']} (`{item['pitch']}`, `{item['rate']}`) — *{item['trecho']}*")
                st.audio(item["audio"], format="audio/mp3")
                st.download_button(
                    f"Baixar #{i + 1}",
                    item["audio"],
                    file_name=f"voz-masculina-{i + 1}-{datetime.now():%H%M%S}.mp3",
                    mime="audio/mpeg",
                    key=f"dl_hist_{i}",
                )
