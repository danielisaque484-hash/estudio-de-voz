import asyncio
import os
import re
from datetime import datetime

import edge_tts
import requests
import streamlit as st

PROMPT_VOZ_EDIT = (
    "Narração em pt-BR grave, seca, irônica e acelerada, com pausas curtas "
    "nas quebras de cena e ênfase nas punchlines, no estilo do edit enviado."
)

# canal: (voz_edge, velocidade %, tom Hz)
CANAIS = {
    "Edit / Vazio": ("pt-BR-AntonioNeural", 18, -14),
    "E Se Fosse Você": ("pt-BR-AntonioNeural", 10, -4),
    "Favela": ("pt-BR-AntonioNeural", 15, -8),
    "História": ("pt-BR-AntonioNeural", 3, -12),
    "Terror": ("pt-BR-AntonioNeural", -10, -18),
}

ELEVEN_PRESETS = {
    "Edit / Vazio": {
        "voice_id": "",
        "model_id": "eleven_multilingual_v2",
        "stability": 0.30,
        "similarity": 0.85,
        "style": 0.45,
        "prompt": PROMPT_VOZ_EDIT,
    },
    "Padrão": {
        "voice_id": "",
        "model_id": "eleven_multilingual_v2",
        "stability": 0.35,
        "similarity": 0.85,
        "style": 0.25,
        "prompt": "",
    },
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


async def gerar_edge(texto, voz, vel, tom):
    fala = edge_tts.Communicate(texto, voz, rate=f"{vel:+d}%", pitch=f"{tom:+d}Hz")
    audio = bytearray()
    async for parte in fala.stream():
        if parte["type"] == "audio":
            audio.extend(parte["data"])
    return bytes(audio)


def gerar_elevenlabs(texto, api_key, voice_id, model_id, stability, similarity, style):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": texto,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity,
            "style": style,
        },
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()
    return resp.content


st.set_page_config(page_title="Estúdio de voz", page_icon="🎙️")
st.title("🎙️ Estúdio de voz")

motor = st.radio("Motor de voz", ["Edge TTS (grátis)", "ElevenLabs (API)"], horizontal=True)

canal = st.radio("Canal", list(CANAIS), horizontal=True)
voz_padrao, vel_padrao, tom_padrao = CANAIS[canal]

if motor == "Edge TTS (grátis)":
    voz = st.selectbox(
        "Voz",
        list(VOZES),
        index=list(VOZES).index(voz_padrao),
        format_func=VOZES.get,
        key=f"voz-{canal}",
    )
    vel = st.slider("Velocidade (%)", -50, 50, vel_padrao, key=f"vel-{canal}")
    tom = st.slider("Tom em Hz (mais baixo = mais grave)", -50, 50, tom_padrao, key=f"tom-{canal}")
else:
    preset_nome = "Edit / Vazio" if canal == "Edit / Vazio" else "Padrão"
    preset = ELEVEN_PRESETS[preset_nome]

    api_key_env = os.getenv("ELEVENLABS_API_KEY", "")
    api_key = st.text_input("ELEVENLABS_API_KEY", value=api_key_env, type="password")
    voice_id = st.text_input(
        "Voice ID do ElevenLabs",
        value=os.getenv("ELEVENLABS_VOICE_ID", preset["voice_id"]),
        placeholder="Cole aqui o ID da voz do ElevenLabs",
    )
    modelos = ["eleven_multilingual_v2", "eleven_turbo_v2_5", "eleven_flash_v2_5"]
    model_id = st.selectbox("Modelo", modelos, index=modelos.index(preset["model_id"]))
    col_a, col_b, col_c = st.columns(3)
    stability = col_a.slider("Stability", 0.0, 1.0, preset["stability"], 0.05)
    similarity = col_b.slider("Similarity", 0.0, 1.0, preset["similarity"], 0.05)
    style = col_c.slider("Style", 0.0, 1.0, preset["style"], 0.05)
    if preset["prompt"]:
        st.caption(f"Referência de estilo do edit: {preset['prompt']}")

texto = limpar(st.text_area("Cole o roteiro ou prompt de narração", height=250))
if texto:
    st.caption(f"{len(texto.split())} palavras, cerca de {round(len(texto.split()) / 3)} segundos")

if st.button("Gerar voz", type="primary"):
    if not texto:
        st.warning("Cole um roteiro primeiro.")
    elif motor == "ElevenLabs (API)" and (not api_key.strip() or not voice_id.strip()):
        st.warning("Preencha a API Key e o Voice ID do ElevenLabs.")
    else:
        try:
            with st.spinner("Gerando..."):
                if motor == "Edge TTS (grátis)":
                    audio_bytes = asyncio.run(gerar_edge(texto, voz, vel, tom))
                else:
                    audio_bytes = gerar_elevenlabs(
                        texto,
                        api_key.strip(),
                        voice_id.strip(),
                        model_id,
                        stability,
                        similarity,
                        style,
                    )
            st.session_state.audio = audio_bytes
            historico = st.session_state.setdefault("historico", [])
            historico.insert(0, (f"{datetime.now():%H-%M-%S}", f"{canal} ({motor})", audio_bytes))
            del historico[10:]
        except Exception as erro:
            st.session_state.pop("audio", None)
            st.error(f"Não deu para gerar. Detalhe: {erro}")

if st.session_state.get("historico"):
    st.subheader("Áudios gerados agora")
    for i, (hora, nome, audio) in enumerate(st.session_state.historico):
        st.write(f"{nome}, {hora}")
        st.audio(audio, format="audio/mp3")
        st.download_button(
            "📥 Baixar MP3",
            audio,
            f"narracao-{hora}.mp3",
            "audio/mpeg",
            key=f"baixar-{i}-{hora}",
        )
