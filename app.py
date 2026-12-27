import asyncio
import os
import shutil
import subprocess
import tempfile
from datetime import datetime

import edge_tts
import numpy as np
import streamlit as st

st.set_page_config(
    page_title="Estúdio de Voz & Vídeo 3D — Modo Luffy",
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
        <div class="luffy-badge">🏴‍☠️ VOZES EM PORTUGUÊS • EDGE TTS + VÍDEO 3D LOCAL</div>
        <h1 style="margin:0; font-size:2.1rem; line-height:1.15;">Estúdio de Voz — Modo Luffy</h1>
        <p style="margin:8px 0 0 0; color:#e4e4e7;">
            Cole seu roteiro, escolha uma voz em português e gere seu MP3 ou vídeo 3D de 30s–60s sem API paga.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

PRESETS = {
    "Padrão": {"rate": "+0%", "pitch": "+0Hz"},
    "Luffy Épico (Rápido)": {"rate": "+12%", "pitch": "+4Hz"},
    "Narrador Sombrio": {"rate": "-6%", "pitch": "-12Hz"},
    "Anime Intenso": {"rate": "+18%", "pitch": "+8Hz"},
}


@st.cache_data(ttl=3600, show_spinner=False)
def listar_vozes_pt() -> list[dict]:
    async def _buscar():
        voices = await edge_tts.list_voices()
        pt = [v for v in voices if v.get("Locale", "").lower().startswith("pt-")]
        pt.sort(key=lambda x: (x.get("Locale", ""), x.get("ShortName", "")))
        return pt

    try:
        return asyncio.run(_buscar())
    except Exception:
        return [
            {"ShortName": "pt-BR-AntonioNeural", "Locale": "pt-BR", "Gender": "Male"},
            {"ShortName": "pt-BR-FranciscaNeural", "Locale": "pt-BR", "Gender": "Female"},
            {"ShortName": "pt-PT-DuarteNeural", "Locale": "pt-PT", "Gender": "Male"},
            {"ShortName": "pt-PT-RaquelNeural", "Locale": "pt-PT", "Gender": "Female"},
        ]


async def _gerar_tts_bytes(texto: str, voz: str, rate: str, pitch: str) -> bytes:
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


def gerar_frames_3d(out_dir: str, w: int, h: int, fps: int, total_frames: int, estilo: str, energia: float):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.42
    dx = (xx - cx) / (w * 0.5)

    horizonte = np.clip((yy - cy) / max(1.0, h - cy), 0.0, 1.0)
    profundidade = 1.0 / np.clip(horizonte, 0.06, 1.0)

    if estilo == "Grade Sombria (Anime)":
        cor_base = np.array([185.0, 24.0, 32.0], dtype=np.float32)
        cor_ceu = np.array([12.0, 8.0, 14.0], dtype=np.float32)
    elif estilo == "Horizonte Neon":
        cor_base = np.array([30.0, 165.0, 225.0], dtype=np.float32)
        cor_ceu = np.array([8.0, 12.0, 24.0], dtype=np.float32)
    else:
        cor_base = np.array([220.0, 145.0, 30.0], dtype=np.float32)
        cor_ceu = np.array([14.0, 10.0, 6.0], dtype=np.float32)

    for f in range(total_frames):
        t = f / fps
        u = dx * profundidade + 0.35 * np.sin(t * 0.7)
        v = profundidade + t * (2.2 * energia)

        grid_x = np.abs(np.sin(u * np.pi))
        grid_y = np.abs(np.sin(v * np.pi))
        linhas = np.clip((grid_x < 0.07) | (grid_y < 0.07), 0.0, 1.0).astype(np.float32)

        nevoa = np.exp(-0.08 * profundidade)
        brilho = (0.25 + 0.75 * linhas) * horizonte * nevoa

        dist_sol = np.sqrt((xx - cx) ** 2 + (yy - (cy - h * 0.06)) ** 2)
        raio = min(w, h) * (0.11 + 0.02 * np.sin(t * 2.2))
        sol = np.clip(1.0 - dist_sol / max(1.0, raio * 2.2), 0.0, 1.0) ** 2

        frame = cor_ceu[None, None, :] * (1.0 - horizonte[:, :, None] * 0.55)
        frame += cor_base[None, None, :] * brilho[:, :, None] * (1.35 * energia)
        frame += np.array([255.0, 90.0, 60.0], dtype=np.float32)[None, None, :] * sol[:, :, None] * 0.65

        frame_u8 = np.clip(frame, 0, 255).astype(np.uint8)
        frame_u8.tofile(os.path.join(out_dir, f"frame_{f:04d}.raw"))


def renderizar_video_3d(
    texto_narracao: str,
    voz: str,
    rate: str,
    pitch: str,
    segs: int,
    estilo: str,
    fmt: str,
    energia: float,
    audio_sessao: bytes | None,
    usar_audio_tts: bool,
) -> bytes:
    w, h = (720, 1280) if "9:16" in fmt else (1280, 720)
    fps = 24
    total_frames = segs * fps

    with tempfile.TemporaryDirectory() as tmp:
        frames_dir = os.path.join(tmp, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        mp3_path = os.path.join(tmp, "voz.mp3")
        out_mp4 = os.path.join(tmp, "video_3d.mp4")

        if usar_audio_tts and audio_sessao:
            with open(mp3_path, "wb") as f:
                f.write(audio_sessao)
        else:
            fala = (texto_narracao or "Opa! Eu vou ser o rei dos piratas!").strip()
            mp3_bytes = asyncio.run(_gerar_tts_bytes(fala, voz, rate, pitch))
            with open(mp3_path, "wb") as f:
                f.write(mp3_bytes)

        gerar_frames_3d(frames_dir, w, h, fps, total_frames, estilo, energia)

        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", f"{w}x{h}",
            "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "frame_%04d.raw"),
            "-i", mp3_path,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-t", str(segs),
            "-shortest",
            out_mp4,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr[-600:] or "Falha no ffmpeg")

        with open(out_mp4, "rb") as f:
            return f.read()


vozes_pt = listar_vozes_pt()
opcoes_vozes = {
    f"{v['ShortName']} ({v.get('Locale', 'pt')} • {v.get('Gender', '')})": v["ShortName"]
    for v in vozes_pt
}

with st.expander("🎛️ Filtros e presets rápidos (Só Português)", expanded=True):
    filtro_regiao = st.selectbox("Região", ["Todas (pt-BR / pt-PT)", "pt-BR", "pt-PT"])
    if filtro_regiao != "Todas (pt-BR / pt-PT)":
        filtradas = {k: v for k, v in opcoes_vozes.items() if filtro_regiao in k} or opcoes_vozes
    else:
        filtradas = opcoes_vozes

    st.caption(f"{len(filtradas)} vozes em português carregadas")
    preset_nome = st.selectbox("Preset", list(PRESETS.keys()))
    voz_label = st.selectbox("Escolha uma voz em português", list(filtradas.keys()))
    voz_selecionada = filtradas[voz_label]

preset_cfg = PRESETS[preset_nome]
rate_val = preset_cfg["rate"]
pitch_val = preset_cfg["pitch"]

aba_voz, aba_video = st.tabs(["🎙️ 1 • Estúdio de Voz (TTS)", "🧊 2 • Gerador de Vídeo 3D (30s–60s)"])

with aba_voz:
    roteiro = st.text_area(
        "Roteiro em português",
        height=150,
        placeholder="Digite ou cole seu roteiro aqui...",
    )
    if st.button("🎙️ Gerar MP3", type="primary"):
        texto_limpo = roteiro.strip()
        if not texto_limpo:
            st.warning("Digite um roteiro antes de gerar o áudio.")
        else:
            with st.spinner("Gerando voz em português..."):
                audio_bytes = asyncio.run(_gerar_tts_bytes(texto_limpo, voz_selecionada, rate_val, pitch_val))
            st.session_state["ultimo_audio_tts"] = audio_bytes
            st.session_state["ultimo_roteiro_tts"] = texto_limpo
            st.success("Áudio MP3 gerado!")

    if st.session_state.get("ultimo_audio_tts"):
        st.audio(st.session_state["ultimo_audio_tts"], format="audio/mp3")
        st.download_button(
            "📥 Baixar Áudio (.mp3)",
            st.session_state["ultimo_audio_tts"],
            file_name=f"voz-luffy-{datetime.now():%H%M%S}.mp3",
            mime="audio/mpeg",
        )

with aba_video:
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    if not ffmpeg_ok:
        st.warning("O `ffmpeg` não foi encontrado. Confirme que `ffmpeg` está no `packages.txt` na raiz.")

    prompt_3d = st.text_area(
        "Roteiro / Prompt da cena 3D",
        value=st.session_state.get("ultimo_roteiro_tts", ""),
        height=130,
        placeholder="Ex.: O Gear 5 desperta em meio às chamas e o mar treme...",
    )

    col1, col2, col3 = st.columns(3)
    duracao = col1.slider("Duração (segundos)", min_value=10, max_value=60, value=40, step=5)
    estilo_3d = col2.selectbox("Estilo 3D", ["Grade Sombria (Anime)", "Horizonte Neon", "Abismo Dourado"])
    formato = col3.selectbox("Formato", ["Vertical 9:16", "Horizontal 16:9"])

    energia = st.slider("Intensidade da câmera / grade 3D", min_value=0.5, max_value=2.0, value=1.1, step=0.1)
    usar_audio_tts = st.checkbox(
        "Usar o último áudio gerado na aba de Voz",
        value=bool(st.session_state.get("ultimo_audio_tts")),
    )

    if st.button("🧊 Gerar Vídeo 3D (Gratuito / Local)", type="primary"):
        if not ffmpeg_ok:
            st.error("Sem `ffmpeg` no ambiente não dá para exportar MP4.")
        else:
            try:
                with st.spinner(f"Renderizando vídeo 3D de {duracao}s com áudio em português..."):
                    mp4_bytes = renderizar_video_3d(
                        prompt_3d,
                        voz_selecionada,
                        rate_val,
                        pitch_val,
                        duracao,
                        estilo_3d,
                        formato,
                        energia,
                        st.session_state.get("ultimo_audio_tts"),
                        usar_audio_tts,
                    )
                st.session_state["ultimo_video_3d"] = mp4_bytes
                st.success(f"Vídeo 3D de {duracao}s gerado!")
            except Exception as erro:
                st.error(f"Não deu para gerar o vídeo 3D: {erro}")

    if st.session_state.get("ultimo_video_3d"):
        st.video(st.session_state["ultimo_video_3d"])
        st.download_button(
            "📥 Baixar Vídeo 3D (.mp4)",
            st.session_state["ultimo_video_3d"],
            file_name=f"video-3d-{duracao}s-{datetime.now():%H%M%S}.mp4",
            mime="video/mp4",
        )
