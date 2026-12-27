import asyncio
import re
from datetime import datetime

import edge_tts
import streamlit as st

# canal: (voz, velocidade %, tom Hz)
CANAIS = {
    "E Se Fosse Você": ("pt-BR-AntonioNeural", 10, -4),
    "Favela": ("pt-BR-AntonioNeural", 15, -8),
    "História": ("pt-BR-AntonioNeural", 3, -12),
    "Terror": ("pt-BR-AntonioNeural", -10, -18),
}
VOZES = {
    "pt-BR-AntonioNeural": "Antônio (Brasil, masculina)",
    "pt-BR-FranciscaNeural": "Francisca (Brasil, feminina)",
    "pt-BR-ThalitaMultilingualNeural": "Thalita (Brasil, feminina)",
    "pt-PT-DuarteNeural": "Duarte (Portugal, masculina)",
    "pt-PT-RaquelNeural": "Raquel (Portugal, feminina)",
    "en-US-AndrewMultilingualNeural": "Andrew (multilíngue, masculina)",
    "en-US-BrianMultilingualNeural": "Brian (multilíngue, masculina)",
    "fr-FR-RemyMultilingualNeural": "Remy (multilíngue, masculina)",
    "it-IT-GiuseppeMultilingualNeural": "Giuseppe (multilíngue, masculina)",
    "de-DE-FlorianMultilingualNeural": "Florian (multilíngue, masculina)",
    "en-US-AvaMultilingualNeural": "Ava (multilíngue, feminina)",
    "en-US-EmmaMultilingualNeural": "Emma (multilíngue, feminina)",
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


async def gerar(texto, voz, vel, tom):
    fala = edge_tts.Communicate(texto, voz, rate=f"{vel:+d}%", pitch=f"{tom:+d}Hz")
    audio = bytearray()
    async for parte in fala.stream():
        if parte["type"] == "audio":
            audio.extend(parte["data"])
    return bytes(audio)


st.set_page_config(page_title="Estúdio de voz", page_icon="🎙️")
st.title("🎙️ Estúdio de voz")

canal = st.radio("Canal", list(CANAIS), horizontal=True)
voz, vel, tom = CANAIS[canal]
voz = st.selectbox("Voz", list(VOZES), index=list(VOZES).index(voz), format_func=VOZES.get, key=f"voz-{canal}")
vel = st.slider("Velocidade (%)", -50, 50, vel, key=f"vel-{canal}")
tom = st.slider("Tom em Hz (mais baixo = mais grave)", -50, 50, tom, key=f"tom-{canal}")

texto = limpar(st.text_area("Cole o roteiro inteiro", height=250))
if texto:
    st.caption(f"{len(texto.split())} palavras, cerca de {round(len(texto.split()) / 3)} segundos")

if st.button("Gerar voz", type="primary"):
    if not texto:
        st.warning("Cole um roteiro primeiro.")
    else:
        try:
            with st.spinner("Gerando..."):
                st.session_state.audio = asyncio.run(gerar(texto, voz, vel, tom))
            historico = st.session_state.setdefault("historico", [])
            historico.insert(0, (f"{datetime.now():%H-%M-%S}", canal, st.session_state.audio))
            del historico[10:]
        except Exception as erro:
            st.session_state.pop("audio", None)
            st.error(f"Não deu para gerar. Confira a internet. Detalhe: {erro}")

if st.session_state.get("historico"):
    st.subheader("Áudios gerados agora")
    for i, (hora, nome, audio) in enumerate(st.session_state.historico):
        st.write(f"{nome}, {hora}")
        st.audio(audio, format="audio/mp3")
        st.download_button("📥 Baixar MP3", audio, f"narracao-{hora}.mp3", "audio/mpeg", key=f"baixar-{i}-{hora}")
