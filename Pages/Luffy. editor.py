import asyncio
import os
import shutil
import subprocess
import tempfile
from datetime import datetime

import edge_tts
import numpy as np
import streamlit as st

st.set_page_config(page_title="2 • Gerador de Video 3D", page_icon="🧊", layout="centered")

with st.sidebar:
    st.markdown("### 🧭 Navegacao")
    st.page_link("app.py", label="1 • Estudio de Voz (TTS)", icon="🎙️")
    st.page_link("pages/2_Gerador_de_Video_3D.py", label="2 • Gerador de Video 3D", icon="🧊")

st.markdown(
    """
    <style>
        .stApp {
            background: radial-gradient(circle at 50% 0%, rgba(185, 28, 28, 0.25), transparent 55%),
                        linear-gradient(180deg, #06070c, #11080c);
            color: #f4f4f5;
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

st.title("🧊 2 • Gerador de Video 3D (Local • Sem API)")
st.caption(
    "Renderiza um video MP4 com cena 3D procedural (malha/grade em perspectiva + iluminacao dinamica "
    "em NumPy/FFmpeg) e narracao em portugues. Sem chave de API, sem ElevenLabs e sem extensao."
)

ffmpeg_ok = shutil.which("ffmpeg") is not None
if not ffmpeg_ok:
    st.warning("O `ffmpeg` nao foi encontrado no ambiente. Inclua `ffmpeg` no `packages.txt`.")

prompt_3d = st.text_area(
    "Prompt da cena 3D",
    height=130,
    placeholder="Ex.: Tunel sombrio em perspectiva 3D com reflexos vermelhos e tensao de anime...",
)

col1, col2, col3 = st.columns(3)
duracao = col1.slider("Duracao (s)", 4, 30, 10)
estilo_3d = col2.selectbox("Estilo 3D", ["Grade Sombria (Anime)", "Horizonte Neon", "Abismo Dourado"])
formato = col3.selectbox("Formato", ["Vertical 9:16", "Horizontal 16:9"])

usar_audio_tts = st.checkbox(
    "Usar o ultimo audio gerado na Pagina 1",
    value=bool(st.session_state.get("ultimo_audio_tts")),
)


async def _tts_rapido(texto, caminho_mp3):
    com = edge_tts.Communicate(texto, "pt-BR-AntonioNeural", rate="+8%", pitch="-12Hz")
    await com.save(caminho_mp3)


def gerar_frames_3d(out_dir, w, h, fps, total_frames, estilo):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.5, h * 0.42
    dx = (xx - cx) / (w * 0.5)

    horizonte = np.clip((yy - cy) / max(1.0, h - cy), 0.0, 1.0)
    profundidade = 1.0 / np.clip(horizonte, 0.06, 1.0)

    if estilo == "Grade Sombria (Anime)":
        cor_base = np.array([180.0, 24.0, 32.0], dtype=np.float32)
        cor_ceu = np.array([12.0, 8.0, 14.0], dtype=np.float32)
    elif estilo == "Horizonte Neon":
        cor_base = np.array([30.0, 160.0, 220.0], dtype=np.float32)
        cor_ceu = np.array([8.0, 12.0, 24.0], dtype=np.float32)
    else:
        cor_base = np.array([217.0, 145.0, 30.0], dtype=np.float32)
        cor_ceu = np.array([14.0, 10.0, 6.0], dtype=np.float32)

    for f in range(total_frames):
        t = f / fps
        u = dx * profundidade + 0.35 * np.sin(t * 0.7)
        v = profundidade + t * 2.4

        grid_x = np.abs(np.sin(u * np.pi))
        grid_y = np.abs(np.sin(v * np.pi))
        linhas = np.clip((grid_x < 0.07) | (grid_y < 0.07), 0.0, 1.0).astype(np.float32)

        nevoa = np.exp(-0.08 * profundidade)
        brilho = (0.25 + 0.75 * linhas) * horizonte * nevoa

        dist_sol = np.sqrt((xx - cx) ** 2 + (yy - (cy - h * 0.06)) ** 2)
        raio = min(w, h) * (0.11 + 0.015 * np.sin(t * 2.2))
        sol = np.clip(1.0 - dist_sol / max(1.0, raio * 2.2), 0.0, 1.0) ** 2

        frame = cor_ceu[None, None, :] * (1.0 - horizonte[:, :, None] * 0.55)
        frame += cor_base[None, None, :] * brilho[:, :, None] * 1.4
        frame += np.array([255.0, 90.0, 60.0], dtype=np.float32)[None, None, :] * sol[:, :, None] * 0.65

        frame_u8 = np.clip(frame, 0, 255).astype(np.uint8)
        frame_path = os.path.join(out_dir, f"frame_{f:04d}.raw")
        frame_u8.tofile(frame_path)


def renderizar_video_3d(prompt_txt, segs, estilo, fmt, audio_bytes_sessao):
    w, h = (720, 1280) if "9:16" in fmt else (1280, 720)
    fps = 24
    total_frames = segs * fps

    with tempfile.TemporaryDirectory() as tmp:
        frames_dir = os.path.join(tmp, "frames")
        os.makedirs(frames_dir, exist_ok=True)
        mp3_path = os.path.join(tmp, "voz.mp3")
        out_mp4 = os.path.join(tmp, "video_3d.mp4")

        if usar_audio_tts and audio_bytes_sessao:
            with open(mp3_path, "wb") as f:
                f.write(audio_bytes_sessao)
        else:
            texto_fala = (prompt_txt or "Opa, ola, criador, como voce esta?").strip()
            asyncio.run(_tts_rapido(texto_fala, mp3_path))

        gerar_frames_3d(frames_dir, w, h, fps, total_frames, estilo)

        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-pixel_format", "rgb24",
            "-video_size", f"{w}x{h}",
            "-framerate", str(fps),
            "-i", os.path.join(frames_dir, "frame_%04d.raw"),
            "-i", mp3_path,
            "-c:v", "libx264",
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


if st.button("🧊 Gerar video 3D", type="primary"):
    if not ffmpeg_ok:
        st.error("Instale/habilite o `ffmpeg` no ambiente para gerar o MP4.")
    else:
        try:
            with st.spinner("Renderizando cena 3D e sincronizando audio..."):
                mp4_bytes = renderizar_video_3d(
                    prompt_3d,
                    duracao,
                    estilo_3d,
                    formato,
                    st.session_state.get("ultimo_audio_tts"),
                )
            st.session_state.ultimo_video_3d = mp4_bytes
            st.success("Video 3D gerado!")
        except Exception as erro:
            st.error(f"Nao deu para gerar o video 3D: {erro}")

if st.session_state.get("ultimo_video_3d"):
    st.video(st.session_state.ultimo_video_3d)
    st.download_button(
        "📥 Baixar Video 3D (.mp4)",
        st.session_state.ultimo_video_3d,
        file_name=f"video-3d-{datetime.now():%H%M%S}.mp4",
        mime="video/mp4",
    )
