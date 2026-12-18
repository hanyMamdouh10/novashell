#!/usr/bin/env python3
"""
NovaShell Video Studio Engine v4.0 (Cross-platform Ubuntu / Windows)
- Auto hardware profile: RTX CUDA large-v3-turbo/medium + NVENC vs CPU int8 + libx264
- Per-scene dynamic local face tracking (MediaPipe / OpenCV-Haar -> Vision fallback)
- Content-addressed split ASR & preprocess caching
- HDR->SDR safe preprocessing, slice+concat silence trimming, audio mastering (-14 LUFS)
- Optional brand identity preset (~/.novashell/video_studio/brand.json)
- 7 deterministic StudioScenes templates (compare, status_focus, steps_flow, concept_grid,
  code_terminal, architecture_flow, stat_hero) + optional custom TSX mode
- Strict JSON-mode Gemini Director, audio-first Egyptian Arabic proofreading, Visual Judge QA
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field

_NOVA_HOME = Path.home() / ".novashell"
if str(_NOVA_HOME) not in sys.path:
    sys.path.insert(0, str(_NOVA_HOME))

STUDIO_DIR = _NOVA_HOME / "video_studio"
PUBLIC_DIR = STUDIO_DIR / "public"
SRC_DIR = STUDIO_DIR / "src"
CACHE_ROOT = STUDIO_DIR / "cache"
BRAND_FILE = STUDIO_DIR / "brand.json"

RESULT_MARKER = "__NOVA_RESULT__:"

BILINGUAL_WHISPER_PROMPT = (
    "شرح تقني باللهجة المصرية مع مصطلحات إنجليزية بحروف إنجليزية مثل: "
    "Cloud, AWS, EC2, VPC, S3, RDS, Lambda, Server, Serverless, Network, API, REST, "
    "Docker, Kubernetes, Container, Kernel, VM, Linux, Nginx, Redis, SQL, Git, CI/CD, "
    "DevOps, Cybersecurity, Quality, Bitrate, Video, Streaming, Terminal, Pipeline, AI, Python."
)

_TECH_CASE = {
    "quality": "Quality", "bitrate": "Bitrate", "streaming": "Streaming",
    "cloud": "Cloud", "aws": "AWS", "ec2": "EC2", "vpc": "VPC", "s3": "S3",
    "rds": "RDS", "lambda": "Lambda", "api": "API", "rest": "REST", "sql": "SQL",
    "http": "HTTP", "https": "HTTPS", "ssh": "SSH", "git": "Git", "devops": "DevOps",
    "docker": "Docker", "kubernetes": "Kubernetes", "container": "Container",
    "kernel": "Kernel", "linux": "Linux", "windows": "Windows", "nginx": "Nginx",
    "redis": "Redis", "serverless": "Serverless", "vm": "VM", "python": "Python",
    "javascript": "JavaScript", "typescript": "TypeScript", "react": "React",
    "ai": "AI", "llm": "LLM", "cpu": "CPU", "gpu": "GPU", "ram": "RAM",
    "server": "Server", "network": "Network", "video": "Video", "buffer": "Buffer",
}

TEMPLATE_WRAPPER_TSX = """import React from "react";
import { StudioScene, StudioSceneProps } from "./StudioScenes";

export type GeneratedSceneProps = StudioSceneProps;

export const GeneratedScene: React.FC<GeneratedSceneProps> = (props) => {
  return <StudioScene {...props} />;
};
"""

FALLBACK_GENERATED_TSX = '''import React from "react";
import { DynamicPalette, MixedText, TechIcon, anim, range } from "./motionKit";

export interface GeneratedSceneProps {
  scene: any;
  localFrame: number;
  sceneFrames: number;
  fps: number;
  palette: DynamicPalette;
}

export const GeneratedScene: React.FC<GeneratedSceneProps> = ({ scene, localFrame, palette }) => {
  const enter = anim(localFrame, 0, 10);
  const items: string[] = Array.isArray(scene.elements) ? scene.elements : [];
  return (
    <div dir="rtl" style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 28, opacity: enter, transform: `translateY(${range(enter, 16, 0)}px)` }}>
      <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
        <div style={{ width: 78, height: 78, borderRadius: 22, background: palette.accentSoft, border: `2px solid ${palette.accent}`, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <TechIcon name="layer" color={palette.accent} size={44} />
        </div>
        {scene.title && (
          <div style={{ fontSize: 46, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
            <MixedText text={scene.title} accentLatin={palette.accent} />
          </div>
        )}
      </div>
      <div style={{ width: "100%", display: "grid", gridTemplateColumns: items.length >= 2 ? "1fr 1fr" : "1fr", gap: 20 }}>
        {items.slice(0, 4).map((el, i) => (
          <div key={i} style={{ background: palette.cardBg, border: `2px solid ${palette.cardBorder}`, borderRadius: 24, padding: "28px 24px", fontSize: 32, fontWeight: 800, color: palette.text, textAlign: "center" }}>
            <MixedText text={el} accentLatin={palette.accent} />
          </div>
        ))}
      </div>
    </div>
  );
};
'''


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class PaletteModel(BaseModel):
    bg: str = "radial-gradient(circle at 76% 18%, #1e293b 0%, #0f172a 55%, #070b14 100%)"
    bgFlat: str = "#070b14"
    cardBg: str = "rgba(15, 23, 42, 0.94)"
    cardBorder: str = "rgba(148, 163, 184, 0.25)"
    subBg: str = "rgba(30, 41, 59, 0.92)"
    text: str = "#f8fafc"
    muted: str = "#94a3b8"
    accent: str = "#38bdf8"
    accent2: str = "#34d399"
    accentSoft: str = "rgba(56, 189, 248, 0.16)"
    isDark: bool = True


class CardModel(BaseModel):
    title: str = ""
    subtitle: str = ""
    badge: str = ""
    icon: str = "layer"
    tone: Literal["positive", "negative", "warning", "accent", "neutral"] = "accent"
    level: float = 0.65


class SceneModel(BaseModel):
    id: str = "s1"
    layout: Literal["full", "pip", "split", "full_graphic"] = "full"
    template: Literal[
        "compare",
        "status_focus",
        "steps_flow",
        "concept_grid",
        "code_terminal",
        "architecture_flow",
        "stat_hero",
        "image_showcase",
    ] = "concept_grid"
    zoom: Literal["in", "out", "none"] = "none"
    start: float = 0.0
    end: float = 3.0
    title: str = ""
    subtitle: str = ""
    icon: str = "layer"
    tone: Literal["positive", "negative", "warning", "accent", "neutral"] = "accent"
    gauge_label: str = ""
    gauge_caption: str = ""
    gauge_level: float = 0.5
    stat_value: str = ""
    stat_unit: str = ""
    code_lines: list[str] = Field(default_factory=list)
    image: str = ""
    cards: list[CardModel] = Field(default_factory=list)
    visual_concept: str = ""
    elements: list[str] = Field(default_factory=list)
    footer_note: str = ""
    faceAnchor: dict[str, float] | None = None
    words: list[dict[str, Any]] = Field(default_factory=list)


class DirectorPlan(BaseModel):
    palette: PaletteModel = Field(default_factory=PaletteModel)
    keywords: list[str] = Field(default_factory=list)
    scenes: list[SceneModel] = Field(default_factory=list)


@dataclass
class HardwareProfile:
    os_name: str
    cpu_threads: int
    ram_available_gb: float
    cuda_devices: int
    gpu_name: str
    gpu_vram_mb: int
    nvenc_ok: bool
    ffmpeg_bin: str
    ffprobe_bin: str
    npx_bin: str
    whisper_device: str
    whisper_compute: str
    default_whisper_model: str
    video_encoder: str
    remotion_concurrency: int
    has_zscale: bool


# ---------------------------------------------------------------------------
# Environment / Hardware / Brand Helpers
# ---------------------------------------------------------------------------
def _log(msg: str) -> None:
    print(f"[video_studio] {msg}", flush=True)


def _which_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    if platform.system() == "Windows":
        for ext in (".cmd", ".exe", ".bat"):
            found = shutil.which(name + ext)
            if found:
                return found
    return name


def _get_available_ram_gb() -> float:
    try:
        import psutil
        return round(psutil.virtual_memory().available / (1024 ** 3), 2)
    except Exception:
        pass
    if Path("/proc/meminfo").exists():
        txt = Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"MemAvailable:\s+(\d+)\s+kB", txt)
        if m:
            return round(int(m.group(1)) / (1024 ** 2), 2)
    return 8.0


def _probe_gpu() -> tuple[str, int]:
    if not shutil.which("nvidia-smi"):
        return "", 0
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            text=True, timeout=8, stderr=subprocess.DEVNULL,
        ).strip()
        if not out:
            return "", 0
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        name = parts[0] if parts else ""
        vram = int(float(parts[1])) if len(parts) > 1 and parts[1].replace(".", "").isdigit() else 0
        return name, vram
    except Exception:
        return "", 0


def _probe_nvenc(ffmpeg_bin: str) -> bool:
    try:
        res = subprocess.run(
            [
                ffmpeg_bin, "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "testsrc=duration=0.5:size=320x240:rate=30",
                "-c:v", "h264_nvenc", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=15,
        )
        return res.returncode == 0
    except Exception:
        return False


def _probe_ffmpeg_filter(ffmpeg_bin: str, filter_name: str) -> bool:
    try:
        res = subprocess.run([ffmpeg_bin, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10)
        return bool(re.search(rf"\b{re.escape(filter_name)}\b", res.stdout))
    except Exception:
        return False


def _detect_hardware() -> HardwareProfile:
    ffmpeg_bin = _which_bin("ffmpeg")
    ffprobe_bin = _which_bin("ffprobe")
    npx_bin = _which_bin("npx")
    cpu_threads = max(1, os.cpu_count() or 4)
    ram_avail = _get_available_ram_gb()
    gpu_name, gpu_vram = _probe_gpu()

    cuda_devices = 0
    try:
        import ctranslate2
        cuda_devices = int(ctranslate2.get_cuda_device_count())
    except Exception:
        cuda_devices = 0

    nvenc_ok = bool(gpu_name) and _probe_nvenc(ffmpeg_bin)
    has_zscale = _probe_ffmpeg_filter(ffmpeg_bin, "zscale") and _probe_ffmpeg_filter(ffmpeg_bin, "tonemap")

    # Tiered Whisper selection: RTX (>=7.5GB) -> large-v3-turbo | Mid GPU (>=3.5GB) -> medium | CPU -> small
    use_cuda = cuda_devices > 0 and gpu_vram >= 3500
    whisper_device = "cuda" if use_cuda else "cpu"
    whisper_compute = "float16" if use_cuda else "int8"
    if use_cuda and gpu_vram >= 7500:
        default_whisper_model = "large-v3-turbo"
    elif use_cuda:
        default_whisper_model = "medium"
    else:
        default_whisper_model = "small"

    # Safe Remotion concurrency thresholds
    if ram_avail < 4.5:
        concurrency = 2
    elif ram_avail < 10.0:
        concurrency = min(3, max(2, cpu_threads // 2))
    elif ram_avail < 14.0:
        concurrency = min(4, max(2, cpu_threads // 2))
    else:
        concurrency = min(8, max(2, cpu_threads - 2))

    return HardwareProfile(
        os_name=platform.system(),
        cpu_threads=cpu_threads,
        ram_available_gb=ram_avail,
        cuda_devices=cuda_devices,
        gpu_name=gpu_name or "CPU/iGPU",
        gpu_vram_mb=gpu_vram,
        nvenc_ok=nvenc_ok,
        ffmpeg_bin=ffmpeg_bin,
        ffprobe_bin=ffprobe_bin,
        npx_bin=npx_bin,
        whisper_device=whisper_device,
        whisper_compute=whisper_compute,
        default_whisper_model=default_whisper_model,
        video_encoder="h264_nvenc" if nvenc_ok else "libx264",
        remotion_concurrency=concurrency,
        has_zscale=has_zscale,
    )


def _load_brand_config() -> dict[str, Any]:
    if not BRAND_FILE.exists():
        return {}
    try:
        data = json.loads(BRAND_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as e:
        _log(f"Ignoring invalid brand.json: {e}")
        return {}


# ---------------------------------------------------------------------------
# Text / Keys / Resilient Gemini Calls
# ---------------------------------------------------------------------------
def _clean_mixed_phrase(text: str) -> str:
    text = re.sub(r"\bالـ\s*([A-Za-z0-9])", r"\1", str(text or ""))
    text = re.sub(r"\bال([A-Za-z])", r"\1", text)
    text = re.sub(r"\bللـ?\s*([A-Za-z])", r"لـ \1", text)
    text = re.sub(r"\b([A-Za-z]+)\b", lambda m: _TECH_CASE.get(m.group(1).lower(), m.group(1)), text)
    return re.sub(r"\s+", " ", text).strip()


def _find_gemini_api_key() -> str:
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    for env_file in (_NOVA_HOME / ".env", Path.home() / "novashell/.env", Path.home() / ".env"):
        if env_file.exists():
            txt = env_file.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*[\"']?([^\s\"'#]+)", txt)
            if m:
                return m.group(1)
    cfg = _NOVA_HOME / "config.json"
    if cfg.exists():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            for k in ("gemini_api_key", "api_key", "GEMINI_API_KEY"):
                if data.get(k):
                    return str(data[k]).strip()
        except Exception:
            pass
    return ""


def _llm_text_call(prompt: str, temperature: float = 0.25, json_mode: bool = False) -> tuple[str, str]:
    api_key = _find_gemini_api_key()
    preferred = os.environ.get("GEMINI_STUDIO_MODEL", "gemini-2.5-flash").strip()
    if api_key:
        models = []
        for m in (preferred, "gemini-2.5-flash", "gemini-2.5-flash-lite"):
            if m and m not in models:
                models.append(m)
        last_err: Exception | str = ""
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            gen_cfg: dict[str, Any] = {"temperature": temperature, "maxOutputTokens": 8192}
            if json_mode:
                gen_cfg["responseMimeType"] = "application/json"
            payload = json.dumps(
                {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}
            ).encode("utf-8")
            for attempt in range(3):
                req = urllib.request.Request(
                    url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
                )
                try:
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    cands = data.get("candidates") or []
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        texts = [p["text"] for p in parts if p.get("text") and not p.get("thought")]
                        out = "\n".join(texts).strip()
                        if out:
                            return out, model
                except urllib.error.HTTPError as e:
                    body = e.read().decode("utf-8", errors="ignore")
                    last_err = f"HTTP {e.code} ({model}): {body[:180]}"
                    if e.code == 404:
                        break
                    if e.code in (429, 500, 503, 504):
                        time.sleep(2 * (attempt + 1))
                        continue
                    break
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    last_err = f"{model}: {e}"
                    time.sleep(2 * (attempt + 1))
                    continue
        _log(f"Direct Gemini REST failed ({last_err}); trying core.llm fallback...")

    try:
        from core.llm import generate_text
        return generate_text(prompt, temperature=temperature, preferred_model=preferred)
    except Exception as e:
        raise RuntimeError(f"Gemini text generation failed: {e}")


def _vision_call(prompt: str, image_path: Path) -> str:
    api_key = _find_gemini_api_key()
    if not api_key or not image_path.exists():
        return ""
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return ""

    model_name = os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash")
    mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
    img_bytes = image_path.read_bytes()
    client = genai.Client(api_key=api_key)
    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=[types.Part.from_bytes(data=img_bytes, mime_type=mime), prompt],
                config=types.GenerateContentConfig(temperature=0.1),
            )
            return (resp.text or "").strip()
        except Exception as e:
            if attempt == 2:
                _log(f"Vision call skipped: {e}")
                return ""
            time.sleep(2 * (attempt + 1))
    return ""


def _audio_call(prompt: str, video_path: Path, ffmpeg_bin: str) -> str:
    api_key = _find_gemini_api_key()
    if not api_key or not video_path.exists():
        return ""
    try:
        from google import genai
        from google.genai import types
    except Exception:
        return ""

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        mp3_path = Path(tf.name)
    try:
        subprocess.run(
            [
                ffmpeg_bin, "-y", "-v", "error", "-i", str(video_path),
                "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(mp3_path),
            ],
            check=True,
        )
        if mp3_path.stat().st_size > 14 * 1024 * 1024:
            _log("Audio MP3 > 14MB; skipping inline audio proofread and falling back to text.")
            return ""
        audio_bytes = mp3_path.read_bytes()
        model_name = os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash")
        client = genai.Client(api_key=api_key)
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=[types.Part.from_bytes(data=audio_bytes, mime_type="audio/mpeg"), prompt],
                    config=types.GenerateContentConfig(temperature=0.05),
                )
                return (resp.text or "").strip()
            except Exception as e:
                if attempt == 2:
                    _log(f"Audio-grounded proofread fallback to text: {e}")
                    return ""
                time.sleep(2 * (attempt + 1))
        return ""
    finally:
        mp3_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Hashing / Caching / Output Naming
# ---------------------------------------------------------------------------
def _fast_file_hash(path: Path) -> str:
    size = path.stat().st_size
    h = hashlib.sha256()
    h.update(str(size).encode())
    chunk = 2 * 1024 * 1024
    with path.open("rb") as f:
        h.update(f.read(chunk))
        if size > chunk:
            f.seek(max(0, size - chunk))
            h.update(f.read(chunk))
    return h.hexdigest()[:16]


def _short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def _prune_old_caches(max_keep: int = 8) -> None:
    if not CACHE_ROOT.exists():
        return
    dirs = [d for d in CACHE_ROOT.iterdir() if d.is_dir()]
    dirs.sort(key=lambda d: d.stat().st_mtime, reverse=True)
    for old in dirs[max_keep:]:
        shutil.rmtree(old, ignore_errors=True)


def _next_output_path(video: Path, suffix: str = "_STUDIO") -> Path:
    base = video.with_name(f"{video.stem}{suffix}.mp4")
    if not base.exists():
        return base
    idx = 2
    while True:
        cand = video.with_name(f"{video.stem}{suffix}_v{idx}.mp4")
        if not cand.exists():
            return cand
        idx += 1


# ---------------------------------------------------------------------------
# Video Probe & Preprocessing
# ---------------------------------------------------------------------------
def _probe_video_meta(video: Path, ffprobe_bin: str) -> dict[str, Any]:
    out = subprocess.check_output(
        [
            ffprobe_bin, "-v", "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_space,color_transfer,color_primaries:stream_tags=rotate:stream_side_data=rotation",
            "-of", "json", str(video),
        ],
        text=True,
    )
    info = json.loads(out)
    dur = float(info["format"]["duration"])
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams:
        raise RuntimeError(f"No video stream found in {video}")

    st = v_streams[0]
    w, h = int(st["width"]), int(st["height"])
    rot = 0
    if isinstance(st.get("tags"), dict) and st["tags"].get("rotate"):
        rot = int(float(st["tags"]["rotate"]))
    for sd in st.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if abs(rot) % 180 == 90:
        w, h = h, w

    color_transfer = str(st.get("color_transfer") or "")
    color_primaries = str(st.get("color_primaries") or "")
    is_hdr = (
        color_transfer.lower() in {"smpte2084", "arib-std-b67"}
        or color_primaries.lower() == "bt2020"
    )
    fps_raw = str(st.get("r_frame_rate") or "30/1")
    try:
        num, den = fps_raw.split("/")
        src_fps = round(float(num) / max(1.0, float(den)), 2)
    except Exception:
        src_fps = 30.0

    return {
        "duration": round(dur, 3),
        "width": w,
        "height": h,
        "src_fps": src_fps,
        "pix_fmt": str(st.get("pix_fmt") or ""),
        "codec": str(st.get("codec_name") or ""),
        "is_hdr": is_hdr,
        "has_audio": bool(a_streams),
    }


def _video_encode_args(hw: HardwareProfile, crf: int = 18) -> list[str]:
    if hw.video_encoder == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", str(crf), "-b:v", "0"]
    return ["-c:v", "libx264", "-preset", "fast", "-crf", str(crf)]


def _build_vf_chain(meta: dict[str, Any], target_fps: int, hw: HardwareProfile) -> str:
    parts = []
    if meta.get("is_hdr") and hw.has_zscale:
        parts.append(
            "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
            "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"
        )
    if os.environ.get("STUDIO_COLOR_GRADE", "studio_v2").strip().lower() != "none":
        parts.append("colorbalance=rs=-0.04:gs=-0.01:bs=0.055,eq=contrast=1.04:saturation=0.93")
    parts.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")
    parts.append(f"fps={target_fps}")
    parts.append("format=yuv420p")
    return ",".join(parts)


def _encode_with_fallback(cmd_builder, hw: HardwareProfile) -> bool:
    res = subprocess.run(cmd_builder(hw), capture_output=True, text=True)
    if res.returncode == 0:
        return True
    if hw.video_encoder != "libx264":
        _log(f"{hw.video_encoder} failed; falling back to libx264...")
        cpu_hw = HardwareProfile(**{**asdict(hw), "video_encoder": "libx264"})
        res2 = subprocess.run(cmd_builder(cpu_hw), capture_output=True, text=True)
        if res2.returncode == 0:
            return True
        _log(f"FFmpeg stderr: {res2.stderr[-600:]}")
        return False
    _log(f"FFmpeg stderr: {res.stderr[-600:]}")
    return False


def _preprocess_video(
    src: Path,
    dst: Path,
    meta: dict[str, Any],
    hw: HardwareProfile,
    target_fps: int = 30,
    enhance_audio: bool = True,
    trim_silence: bool = True,
) -> None:
    af_clean = "highpass=f=80,afftdn=nf=-25,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180"
    af_master = f"{af_clean},loudnorm=I=-14:TP=-1.5:LRA=11"
    vf = _build_vf_chain(meta, target_fps, hw)
    has_audio = bool(meta.get("has_audio", True))
    duration = float(meta["duration"])
    tmp_dst = dst.with_name(f"{dst.stem}_tmp.mp4")

    if trim_silence and has_audio:
        probe = subprocess.run(
            [hw.ffmpeg_bin, "-i", str(src), "-af", "silencedetect=noise=-34dB:d=0.65", "-f", "null", "-"],
            capture_output=True, text=True,
        )
        starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", probe.stderr)]
        ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", probe.stderr)]
        silences = []
        for idx, s in enumerate(starts):
            e = ends[idx] if idx < len(ends) else duration
            if e - s >= 0.65:
                silences.append((max(0.0, s + 0.14), min(duration, e - 0.14)))

        keep, cursor = [], 0.0
        for s, e in silences:
            if s > cursor + 0.12:
                keep.append((cursor, s))
            cursor = max(cursor, e)
        if duration > cursor + 0.12:
            keep.append((cursor, duration))

        kept_total = sum(e - s for s, e in keep)
        if keep and kept_total >= 1.5 and kept_total < duration - 0.5:
            _log(f"Trimming {len(silences)} silence segment(s) ({duration:.1f}s -> ~{kept_total:.1f}s)...")
            seg_dir = Path(tempfile.mkdtemp(prefix="nova_segs_"))
            try:
                seg_files = []
                for i, (s, e) in enumerate(keep):
                    seg_out = seg_dir / f"seg_{i:04d}.mp4"
                    pre_seek = max(0.0, s - 1.5)
                    post_seek = s - pre_seek
                    seg_dur = e - s

                    def _cmd(h: HardwareProfile, _seg=seg_out, _pre=pre_seek, _post=post_seek, _d=seg_dur):
                        return [
                            h.ffmpeg_bin, "-y", "-v", "error",
                            "-ss", f"{_pre:.3f}", "-i", str(src),
                            "-ss", f"{_post:.3f}", "-t", f"{_d:.3f}",
                            "-vf", vf,
                            "-af", "aresample=async=1:first_pts=0",
                            *_video_encode_args(h, crf=18),
                            "-g", str(target_fps),
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
                            str(_seg),
                        ]

                    if not _encode_with_fallback(_cmd, hw) or not seg_out.exists():
                        raise RuntimeError(f"Failed encoding segment {i}")
                    seg_files.append(seg_out)

                list_file = seg_dir / "concat.txt"
                list_lines = [f"file '{p.as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in seg_files]
                list_file.write_text("\n".join(list_lines), encoding="utf-8")

                concat_cmd = [
                    hw.ffmpeg_bin, "-y", "-v", "error",
                    "-f", "concat", "-safe", "0", "-i", str(list_file),
                    "-c:v", "copy",
                ]
                if enhance_audio:
                    concat_cmd += ["-af", af_master, "-c:a", "aac", "-b:a", "192k"]
                else:
                    concat_cmd += ["-c:a", "copy"]
                concat_cmd += ["-movflags", "+faststart", str(tmp_dst)]

                res = subprocess.run(concat_cmd, capture_output=True, text=True)
                if res.returncode == 0 and tmp_dst.exists():
                    shutil.move(str(tmp_dst), str(dst))
                    return
                _log(f"Silence concat failed; falling back to single-pass: {res.stderr[-300:]}")
            except Exception as e:
                _log(f"Silence trimming skipped ({e}); using full clip.")
            finally:
                shutil.rmtree(seg_dir, ignore_errors=True)
                tmp_dst.unlink(missing_ok=True)

    _log(
        f"Preprocessing clip ({'HDR->SDR + ' if meta.get('is_hdr') else ''}"
        f"{'audio master' if (enhance_audio and has_audio) else 'CFR normalize'}) via {hw.video_encoder}..."
    )

    def _single_cmd(h: HardwareProfile):
        c = [h.ffmpeg_bin, "-y", "-v", "error", "-i", str(src), "-vf", vf]
        c += _video_encode_args(h, crf=18)
        c += ["-g", str(target_fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        if has_audio:
            if enhance_audio:
                c += ["-af", af_master]
            c += ["-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k"]
        else:
            c += ["-an"]
        c += ["-movflags", "+faststart", str(tmp_dst)]
        return c

    if _encode_with_fallback(_single_cmd, hw) and tmp_dst.exists():
        shutil.move(str(tmp_dst), str(dst))
        return
    tmp_dst.unlink(missing_ok=True)
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)


# ---------------------------------------------------------------------------
# Local Multi-Frame & Per-Scene Dynamic Face Tracking
# ---------------------------------------------------------------------------
def _norm_percent(val: float, default: float) -> float:
    if val <= 0:
        return default
    if val <= 1.0:
        return val * 100.0
    if val > 100.0:
        return val / 10.0
    return val


def _sample_faces_at_times(video: Path, timestamps: list[float]) -> tuple[list[tuple[float, float]], str]:
    try:
        import cv2
    except Exception:
        return [], ""

    cap = cv2.VideoCapture(str(video))
    pts: list[tuple[float, float]] = []
    engine = "OpenCV-Haar"
    mp_detector = None
    haar = None
    try:
        try:
            import mediapipe as mp
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_detection"):
                mp_detector = mp.solutions.face_detection.FaceDetection(
                    model_selection=1, min_detection_confidence=0.45
                )
                engine = "MediaPipe"
        except Exception:
            mp_detector = None

        if mp_detector is None:
            xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            if xml.exists():
                haar = cv2.CascadeClassifier(str(xml))

        for t in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000.0)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            ih, iw = frame.shape[:2]
            if mp_detector is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = mp_detector.process(rgb)
                if res.detections:
                    best = max(
                        res.detections,
                        key=lambda d: d.location_data.relative_bounding_box.width
                        * d.location_data.relative_bounding_box.height,
                    )
                    bb = best.location_data.relative_bounding_box
                    pts.append(((bb.xmin + bb.width * 0.5) * 100.0, (bb.ymin + bb.height * 0.38) * 100.0))
            elif haar is not None:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
                if len(faces) > 0:
                    fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                    pts.append((((fx + fw * 0.5) / max(1, iw)) * 100.0, ((fy + fh * 0.38) / max(1, ih)) * 100.0))
    finally:
        if mp_detector is not None:
            mp_detector.close()
        cap.release()
    return pts, engine


def _detect_face_anchor(video: Path, duration: float, hw: HardwareProfile) -> dict[str, float]:
    times = [max(0.2, min(max(0.2, duration - 0.2), duration * r)) for r in (0.15, 0.30, 0.50, 0.70, 0.85)]
    pts, engine = _sample_faces_at_times(video, times)
    if pts:
        x = max(20.0, min(80.0, statistics.median(p[0] for p in pts)))
        y = max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
        _log(f"Local face anchor ({engine}, {len(pts)}/5 frames): x={x:.1f}%, y={y:.1f}%")
        return {"x": round(x, 1), "y": round(y, 1)}

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
        jpg = Path(tf.name)
    try:
        t = min(max(0.5, duration * 0.25), max(0.5, duration - 0.5))
        subprocess.run(
            [hw.ffmpeg_bin, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", "-q:v", "4", str(jpg)],
            check=True,
        )
        raw = _vision_call(
            "Look at the main speaker in this video frame and locate the center of their EYES / FACE (not chest or hands). "
            'Return ONLY JSON with decimal fractions between 0.00 and 1.00: {"eyes_x": 0.50, "eyes_y": 0.44}.',
            jpg,
        )
        m = re.search(r"\{.*?\}", raw, flags=re.S)
        if m:
            d = json.loads(m.group(0))
            rx = float(d.get("eyes_x", d.get("x", 0.50)))
            ry = float(d.get("eyes_y", d.get("y", 0.44)))
            x = max(20.0, min(80.0, _norm_percent(rx, 50.0)))
            y = max(18.0, min(60.0, _norm_percent(ry, 44.0)))
            _log(f"Vision face anchor: x={x:.1f}%, y={y:.1f}%")
            return {"x": round(x, 1), "y": round(y, 1)}
    except Exception:
        pass
    finally:
        jpg.unlink(missing_ok=True)
    return {"x": 50.0, "y": 42.0}


def _attach_scene_face_anchors(video: Path, plan: DirectorPlan, fallback: dict[str, float]) -> None:
    """Computes smooth per-scene face anchors so moving speakers stay centered across 16:9->9:16 cuts."""
    tracked = 0
    for sc in plan.scenes:
        if sc.layout == "full_graphic":
            sc.faceAnchor = dict(fallback)
            continue
        dur_s = max(0.4, sc.end - sc.start)
        times = [sc.start + dur_s * r for r in (0.22, 0.50, 0.78)]
        pts, _ = _sample_faces_at_times(video, times)
        if pts:
            x = max(20.0, min(80.0, statistics.median(p[0] for p in pts)))
            y = max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
            # Gentle blend with global anchor to prevent jitter from a single outlier
            bx = round(0.75 * x + 0.25 * fallback["x"], 1)
            by = round(0.75 * y + 0.25 * fallback["y"], 1)
            sc.faceAnchor = {"x": bx, "y": by}
            tracked += 1
        else:
            sc.faceAnchor = dict(fallback)
    if tracked:
        _log(f"Dynamic per-scene face tracking attached to {tracked}/{len(plan.scenes)} scene(s).")


# ---------------------------------------------------------------------------
# Transcription & Audio-First Proofreading
# ---------------------------------------------------------------------------
def _transcribe_words(
    video: Path, hw: HardwareProfile, language: str = "ar", model_name: str = "auto"
) -> list[dict[str, Any]]:
    from faster_whisper import WhisperModel

    resolved_model = hw.default_whisper_model if model_name in ("", "auto") else model_name

    def _run(dev: str, ctype: str, m_name: str) -> list[dict[str, Any]]:
        _log(f"Transcribing with faster-whisper ({m_name}, device={dev}, compute={ctype})...")
        model = WhisperModel(m_name, device=dev, compute_type=ctype)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            wav_path = Path(tf.name)
        try:
            subprocess.run(
                [
                    hw.ffmpeg_bin, "-y", "-v", "error", "-i", str(video),
                    "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", "-f", "wav", str(wav_path),
                ],
                check=True,
            )
            with wave.open(str(wav_path), "rb") as wf:
                audio_np = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            segs, _ = model.transcribe(
                audio_np,
                language=language or None,
                word_timestamps=True,
                vad_filter=True,
                beam_size=5,
                initial_prompt=BILINGUAL_WHISPER_PROMPT if (language or "ar").startswith("ar") else None,
            )
            words = []
            for seg in segs:
                for w in (seg.words or []):
                    txt = w.word.strip()
                    if txt:
                        words.append({"word": txt, "start": round(float(w.start), 2), "end": round(float(w.end), 2)})
            return words
        finally:
            wav_path.unlink(missing_ok=True)

    try:
        return _run(hw.whisper_device, hw.whisper_compute, resolved_model)
    except Exception as e:
        if hw.whisper_device == "cuda":
            _log(f"CUDA Whisper failed ({e}); retrying on CPU int8 (small)...")
            return _run("cpu", "int8", "small")
        raise


def _proofread_words(
    words: list[dict[str, Any]],
    duration: float,
    video_path: Path | None,
    hw: HardwareProfile,
) -> tuple[list[dict[str, Any]], str]:
    if not words:
        return words, ""
    raw_sentence = " ".join(w["word"] for w in words)
    prompt = f"""أنت مدقق لغوي محترف للعامية المصرية والمصطلحات التقنية.
مهمتك تبدأ **بالاستماع الفعلي للصوت المرفق أولاً** قبل النظر لتهجئة Whisper، لأن Whisper يخطئ كثيراً في العامية المصرية (قد يسمع "أقل" كـ"أعلى" أو يشوّه العبارات السريعة).

التفريغ المبدئي من Whisper (للتوقيت فقط — لا تثق به ضد ما تسمعه!):
{json.dumps(words, ensure_ascii=False)}

النص المبدئي: "{raw_sentence}"

أخرج JSON Object واحد فقط بالترتيب التالي:
{{
  "heard_transcript": "اكتب النص الحرفي الكامل لما تسمعه فعلاً في الصوت من أول ثانية حتى آخر ثانية (لا تحذف آخر جملة أبداً، واكتب المصطلحات الإنجليزية بحروف إنجليزية بدون ال/الـ قبلها، وتأكد من الكلمات المتضادة مثل أقل مقابل أعلى وسريع مقابل بطيء وأحسن مقابل عشان)",
  "words": [نفس عناصر المصفوفة مع تصحيح حقل word لكل عنصر بناءً على heard_transcript وحفظ start/end قدر الإمكان]
}}

قواعد مهمة:
- لا تمسح كلمات حقيقية مسموعة في آخر الفيديو وتجعلها "" (حتى لو كان Whisper قد شوّه تهجئتها).
- ممنوع كتابة "ال" أو "الـ" قبل أي كلمة إنجليزية (مثلاً "Quality" وليس "الquality").
- **فحص المعنى المنطقي:** إذا نتجت عبارة عامية غريبة أو بلا معنى (بسبب تشويه Whisper)، أعد الاستماع للجملة في الصوت واكتب التعبير المصري الصحيح الواضح في السياق."""

    raw = (
        _audio_call(
            "استمع جيداً للتسجيل الصوتي المرفق من بدايته حتى آخر ثانية ونفّذ التعليمات التالية بدقة:\n\n" + prompt,
            video_path,
            hw.ffmpeg_bin,
        )
        if video_path
        else ""
    )
    if raw:
        _log("Audio-first Arabic/English proofreading complete.")
    else:
        try:
            raw, _ = _llm_text_call(prompt, temperature=0.05, json_mode=True)
        except Exception as e:
            _log(f"Proofread skipped ({e}); using raw transcript.")
            return words, raw_sentence

    heard_text = ""
    fixed: Any = None
    m_obj = re.search(r"\{.*\}", raw, flags=re.S)
    if m_obj:
        try:
            parsed = json.loads(m_obj.group(0))
            if isinstance(parsed, dict):
                heard_text = _clean_mixed_phrase(str(parsed.get("heard_transcript", "")))
                fixed = parsed.get("words")
        except Exception:
            fixed = None

    if not isinstance(fixed, list):
        m_arr = re.search(r"\[.*\]", raw, flags=re.S)
        if m_arr:
            try:
                fixed = json.loads(m_arr.group(0))
            except Exception:
                fixed = None

    if not isinstance(fixed, list) or not fixed:
        return words, heard_text or raw_sentence

    try:
        expanded: list[dict[str, Any]] = []
        if len(fixed) == len(words):
            pairs = list(zip(words, fixed))
        elif abs(len(fixed) - len(words)) <= max(3, int(len(words) * 0.25)):
            pairs = [(item, item) for item in fixed if isinstance(item, dict) and "start" in item and "end" in item]
            if not pairs:
                return words, heard_text or raw_sentence
        else:
            return words, heard_text or raw_sentence

        for orig, item in pairs:
            txt_w = _clean_mixed_phrase(str(item.get("word", "")))
            if not txt_w:
                continue
            parts = txt_w.split()
            s = max(0.0, min(duration, float(orig["start"])))
            e = max(s + 0.08, min(duration, float(orig["end"])))
            if len(parts) == 1:
                expanded.append({"word": parts[0], "start": round(s, 2), "end": round(e, 2)})
            else:
                step = (e - s) / len(parts)
                for idx, part in enumerate(parts):
                    expanded.append({"word": part, "start": round(s + idx * step, 2), "end": round(s + (idx + 1) * step, 2)})

        if not expanded or len(expanded) < max(3, int(len(words) * 0.7)):
            return words, heard_text or raw_sentence
        return expanded, heard_text or " ".join(w["word"] for w in expanded)
    except Exception:
        return words, heard_text or raw_sentence


# ---------------------------------------------------------------------------
# Director Planning & Pydantic Normalization (7 Deterministic Templates)
# ---------------------------------------------------------------------------
_VALID_TEMPLATES = {
    "compare", "status_focus", "steps_flow", "concept_grid",
    "code_terminal", "architecture_flow", "stat_hero", "image_showcase",
}


def _sanitize_tone(val: Any) -> str:
    s = str(val or "accent").strip().lower()
    return s if s in {"positive", "negative", "warning", "accent", "neutral"} else "accent"


def _normalize_plan(
    raw_dict: dict[str, Any],
    words: list[dict[str, Any]],
    duration: float,
    brand_cfg: dict[str, Any],
    available_assets: list[str] | None = None,
) -> DirectorPlan:
    pal_raw = dict(raw_dict.get("palette") if isinstance(raw_dict.get("palette"), dict) else {})
    if isinstance(brand_cfg.get("palette"), dict):
        pal_raw.update(brand_cfg["palette"])
    try:
        palette = PaletteModel.model_validate(pal_raw)
    except Exception:
        palette = PaletteModel()

    keywords = [_clean_mixed_phrase(str(k)) for k in (raw_dict.get("keywords") or []) if str(k).strip()][:8]

    cleaned: list[SceneModel] = []
    for idx, sc in enumerate(raw_dict.get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        layout = str(sc.get("layout", "full")).strip()
        if layout not in {"full", "pip", "split", "full_graphic"}:
            layout = "pip"
        template = str(sc.get("template", "concept_grid")).strip()
        if template not in _VALID_TEMPLATES:
            template = "concept_grid"
        zoom = str(sc.get("zoom", "none")).strip()
        if zoom not in {"in", "out", "none"}:
            zoom = "none"
        try:
            s = max(0.0, min(duration, float(sc.get("start", 0.0))))
            e = max(s + 0.5, min(duration, float(sc.get("end", duration))))
        except Exception:
            continue

        norm_cards: list[CardModel] = []
        for c in (sc.get("cards") or [])[:4]:
            if not isinstance(c, dict):
                continue
            try:
                lvl = float(c.get("level", 0.65))
            except Exception:
                lvl = 0.65
            norm_cards.append(
                CardModel(
                    title=_clean_mixed_phrase(str(c.get("title", ""))),
                    subtitle=_clean_mixed_phrase(str(c.get("subtitle", ""))),
                    badge=_clean_mixed_phrase(str(c.get("badge", "")))[:18],
                    icon=str(c.get("icon", "layer") or "layer").strip().lower(),
                    tone=_sanitize_tone(c.get("tone")),  # type: ignore[arg-type]
                    level=max(0.05, min(1.0, lvl)),
                )
            )

        try:
            g_lvl = float(sc.get("gauge_level", 0.5))
        except Exception:
            g_lvl = 0.5

        code_lines = [str(ln).rstrip() for ln in (sc.get("code_lines") or []) if str(ln).strip()][:7]
        valid_assets = set(available_assets or [])
        img_rel = str(sc.get("image", "") or "").strip()
        if img_rel and img_rel not in valid_assets and not (PUBLIC_DIR / img_rel).exists():
            img_rel = ""
        if template == "image_showcase" and not img_rel:
            template = "concept_grid"

        cleaned.append(
            SceneModel(
                id=f"s{idx + 1}",
                layout=layout,      # type: ignore[arg-type]
                template=template,  # type: ignore[arg-type]
                zoom=zoom,          # type: ignore[arg-type]
                start=round(s, 2),
                end=round(e, 2),
                title=_clean_mixed_phrase(str(sc.get("title", ""))),
                subtitle=_clean_mixed_phrase(str(sc.get("subtitle", ""))),
                icon=str(sc.get("icon", "layer") or "layer").strip().lower(),
                tone=_sanitize_tone(sc.get("tone")),  # type: ignore[arg-type]
                gauge_label=_clean_mixed_phrase(str(sc.get("gauge_label", "")))[:12],
                gauge_caption=_clean_mixed_phrase(str(sc.get("gauge_caption", "")))[:14],
                gauge_level=max(0.05, min(1.0, g_lvl)),
                stat_value=_clean_mixed_phrase(str(sc.get("stat_value", "")))[:12],
                stat_unit=_clean_mixed_phrase(str(sc.get("stat_unit", "")))[:32],
                code_lines=code_lines,
                image=img_rel,
                cards=norm_cards,
                visual_concept=str(sc.get("visual_concept", "")).strip(),
                elements=[_clean_mixed_phrase(str(x)) for x in (sc.get("elements") or []) if str(x).strip()][:4],
                footer_note=_clean_mixed_phrase(str(sc.get("footer_note", ""))),
            )
        )

    if not cleaned:
        cleaned = [SceneModel(id="s1", layout="full", zoom="in", start=0.0, end=round(duration, 2))]

    cleaned.sort(key=lambda s: s.start)
    cleaned[0].start = 0.0

    min_dur = 1.8 if duration >= 4.0 else 0.8
    merged: list[SceneModel] = []
    for sc in cleaned:
        if not merged:
            merged.append(sc)
            continue
        prev = merged[-1]
        sc.start = prev.end
        if sc.end - sc.start < min_dur and duration > min_dur * 2:
            prev.end = round(min(duration, max(prev.end, sc.end)), 2)
        else:
            if sc.end <= sc.start + 0.4:
                continue
            merged.append(sc)

    merged[-1].end = round(duration, 2)

    # Guard 1: Keep speaker visible on opening hook
    if len(merged) >= 2 and merged[0].layout == "full_graphic":
        has_content = bool(merged[0].title or merged[0].cards or merged[0].elements or merged[0].code_lines)
        merged[0].layout = "pip" if has_content else "full"
        if merged[0].layout == "full":
            merged[0].zoom = "in"

    # Guard 2: Prevent consecutive full_graphic scenes
    if len(merged) >= 3:
        for i in range(1, len(merged)):
            if merged[i].layout == "full_graphic" and merged[i - 1].layout == "full_graphic":
                merged[i].layout = "split"

    # Guard 3: Ensure layout variety on clips >= 10s
    if duration >= 10.0 and len(merged) >= 3:
        for i in range(1, len(merged)):
            sc = merged[i]
            has_content = bool(sc.title or sc.cards or sc.elements or sc.gauge_label or sc.code_lines or sc.stat_value or sc.image)
            if sc.layout == "full" and has_content and merged[i - 1].layout == "full":
                sc.layout = "split" if len(sc.cards) >= 2 else "pip"
        vis = [s for s in merged if s.layout != "full"]
        if len(vis) == 1:
            for sc in merged[1:]:
                if sc.layout == "full" and (sc.title or sc.cards or sc.elements or sc.gauge_label):
                    sc.layout = "split" if vis[0].layout != "split" else "pip"
                    break
        elif len(vis) >= 2 and len({s.layout for s in vis}) == 1:
            vis[-1].layout = "full_graphic" if vis[0].layout != "full_graphic" else "split"

    for i, sc in enumerate(merged):
        sc.id = f"s{i + 1}"
        sc.words = [w for w in words if w["start"] >= sc.start - 0.1 and w["start"] < sc.end + 0.05]

    return DirectorPlan(palette=palette, keywords=keywords, scenes=merged)


def _direct_bespoke_plan(
    words: list[dict[str, Any]],
    duration: float,
    style_note: str = "",
    heard_transcript: str = "",
    brand_cfg: dict[str, Any] | None = None,
    available_assets: list[str] | None = None,
) -> DirectorPlan:
    brand_cfg = brand_cfg or {}
    combined_style = " | ".join(
        x for x in (str(brand_cfg.get("style_note", "")).strip(), style_note.strip()) if x
    )
    transcript_timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    source_truth = heard_transcript.strip() or " ".join(w["word"] for w in words)
    assets_list = available_assets or []
    assets_prompt = (
        f"\n   - `image_showcase`: لعرض صورة أو سكرينشوت حقيقية في حقل `image` من القائمة المتاحة فقط: {json.dumps(assets_list, ensure_ascii=False)} (استخدم كل صورة في المشهد الأنسب لها)."
        if assets_list
        else ""
    )

    prompt = f"""أنت Creative Director عالمي لإنتاج فيديوهات Reels تعليمية تقنية بأسلوب Vox و Ali Abdaal و Fireship.
مدة الفيديو: {duration:.2f} ثانية.
ملاحظة المستخدم: {combined_style or 'تصميم استوديو عالي التباين، منظم، متماثل بصرياً، وتنوّع ديناميكي حقيقي بين full و pip و split و full_graphic'}

النص الصوتي المسموع حرفياً (المرجع الأساسي الأول للمعنى والكلمات):
"{source_truth}"

التوقيتات التقريبية لكل كلمة:
{transcript_timed[:6500]}

قواعد حاسمة جداً:
1. **إخراج حيّ وممتع:**
   - **المشهد الأول (`s1`):** يجب أن يظهر المتحدث (`full` مع `zoom: "in"` أو `pip`) — **ممنوع `full_graphic` في `s1`**.
   - **تنوّع إلزامي:** لأي فيديو ≥ 10 ثوانٍ، استخدم على الأقل نوعين أو 3 أنواع مختلفة من (`pip`, `split`, `full_graphic`)، وممنوع مشهدين `full_graphic` متتاليين.
2. **الدقة الدلالية واللغوية:** التزم بالمعنى الحرفي للصوت ولا تعكسه أبداً (لو الكلام عن "كواليتي أقل" أو "بطيء" استخدم `tone: "negative"` أو `"warning"` و`gauge_label: "LOW"`). استخدم عربية سليمة ولا تلصق "ال" أو "الـ" قبل الإنجليزي.
3. **ممنوع اختلاق أي أرقام أو نسب أو سرعات** غير مذكورة حرفياً في الكلام.
   - **الإيجاز والعناوين الذكية:** اجعل كل نقطة في `elements` و`footer_note` قصيرة ومباشرة (3 إلى 7 كلمات كحد أقصى — لا تنسخ جملة طويلة كاملة)، واستخدم عناوين محددة بالموضوع (مثل "VM مقابل الكونتينر" لا "المقارنة الأولى").
4. **اختر `template` الأنسب من الـ 7 قوالب التالية لكل مشهد غير `full`:**
   - `compare`: مقارنة حالتين (`cards` فيها عنصران متماثلان مع title, subtitle, badge, icon, tone, level).
   - `architecture_flow`: مخطط معماري أو مسار بيانات (مثل Client -> API -> Server -> DB) مع 2–4 عُقد في `cards` (title, subtitle, badge مثل HTTPS/SQL/Kernel, icon, tone).
   - `code_terminal`: عند ذكر أمر Terminal أو كود أو Config حقيقي (`code_lines`: 2–6 أسطر قصيرة واضحة، `subtitle`: اسم الملف أو bash).
   - `stat_hero`: عند ذكر **رقم حقيقي صريح** في الصوت فقط (`stat_value` مثل "99.9%" أو "3x"، `stat_unit`، `elements`).
   - `status_focus`: التركيز على حالة أو فكرة (`gauge_label` كلمة إنجليزية قصيرة جداً 3 إلى 5 حروف فقط مثل CORE أو HIGH أو FAST أو DEEP، `gauge_caption` كلمة أو كلمتان قصيرتان فقط، `gauge_level`, `elements`, `footer_note`).
   - `steps_flow`: خطوات متسلسلة (2–4 عناصر داخل `cards`).
   - `concept_grid`: شبكة مفاهيم (2–4 عناصر داخل `cards`).{assets_prompt}
5. **الإيقاع:** كل مشهد بين 2.5 و6.5 ثوانٍ. الأيقونات المسموحة: `wifi|video|zap|cloud|shield|db|net|code|chart|layer|server`.

أخرج JSON Object واحد فقط بالشكل التالي:
{{
  "palette": {{"bg": "...", "bgFlat": "#...", "cardBg": "rgba(...,0.94)", "cardBorder": "...", "subBg": "...", "text": "#...", "muted": "#...", "accent": "#...", "accent2": "#...", "accentSoft": "rgba(...,0.16)", "isDark": true}},
  "keywords": ["..."],
  "scenes": [
    {{
      "id": "s1",
      "layout": "full|pip|split|full_graphic",
      "template": "compare|status_focus|steps_flow|concept_grid|code_terminal|architecture_flow|stat_hero|image_showcase",
      "zoom": "in|out|none",
      "start": 0.0,
      "end": 3.5,
      "title": "عنوان محدد 2-4 كلمات",
      "subtitle": "",
      "icon": "server",
      "tone": "positive|negative|warning|accent|neutral",
      "gauge_label": "",
      "gauge_caption": "",
      "gauge_level": 0.5,
      "stat_value": "",
      "stat_unit": "",
      "code_lines": [],
      "image": "",
      "cards": [{{"title": "...", "subtitle": "...", "badge": "...", "icon": "...", "tone": "...", "level": 0.8}}],
      "elements": ["..."],
      "footer_note": ""
    }}
  ]
}}"""

    raw_dict: dict[str, Any] = {}
    last_err = ""
    for attempt in range(2):
        try:
            raw, model_used = _llm_text_call(prompt, temperature=0.2 if attempt == 0 else 0.1, json_mode=True)
            try:
                parsed = json.loads(raw)
            except Exception:
                m = re.search(r"\{.*\}", raw, flags=re.S)
                parsed = json.loads(m.group(0)) if m else {}
            if isinstance(parsed, dict) and parsed.get("scenes"):
                raw_dict = parsed
                _log(f"Director plan generated via {model_used} ({len(parsed['scenes'])} raw scenes).")
                break
            last_err = f"Empty scenes in JSON response ({raw[:160]})"
        except Exception as e:
            last_err = str(e)
        _log(f"Director attempt {attempt + 1} failed: {last_err}")

    if not raw_dict.get("scenes"):
        raise RuntimeError(f"Director LLM failed to produce valid scenes JSON after 2 attempts: {last_err}")
    return _normalize_plan(raw_dict, words, duration, brand_cfg, available_assets=assets_list)


# ---------------------------------------------------------------------------
# Subtle Local Transition SFX Synthesizer
# ---------------------------------------------------------------------------
def _build_sfx_track(plan: DirectorPlan, duration: float, out_wav: Path) -> bool:
    if len(plan.scenes) <= 1 or duration <= 0.5:
        return False
    sr = 44100
    total = max(1, int(round(duration * sr)))
    buf = np.zeros(total, dtype=np.float32)
    rng = np.random.default_rng(42)

    def _add_whoosh(at_sec: float) -> None:
        dur_s = 0.28
        n = int(dur_s * sr)
        start = int(at_sec * sr) - int(0.08 * sr)
        if start < 0 or start >= total:
            return
        end = min(total, start + n)
        k = end - start
        if k < 16:
            return
        noise = rng.normal(0.0, 1.0, k).astype(np.float32)
        kernel = np.hanning(31).astype(np.float32)
        kernel /= kernel.sum()
        soft = np.convolve(noise, kernel, mode="same")
        env = np.sin(np.linspace(0.0, np.pi, k, dtype=np.float32)) ** 2
        buf[start:end] += soft * env * 0.22

    def _add_pop(at_sec: float) -> None:
        dur_s = 0.085
        n = int(dur_s * sr)
        start = int(at_sec * sr)
        if start < 0 or start >= total:
            return
        end = min(total, start + n)
        k = end - start
        if k < 16:
            return
        t = np.linspace(0.0, dur_s, k, dtype=np.float32)
        freq = np.linspace(480.0, 190.0, k, dtype=np.float32)
        tone = np.sin(2.0 * np.pi * np.cumsum(freq) / sr)
        env = np.exp(-t * 42.0) * np.sin(np.linspace(0.0, np.pi, k, dtype=np.float32))
        buf[start:end] += tone * env * 0.08

    for i in range(1, len(plan.scenes)):
        prev_l = plan.scenes[i - 1].layout
        curr_l = plan.scenes[i].layout
        cut_t = plan.scenes[i].start
        if prev_l != curr_l:
            _add_whoosh(cut_t)
        if curr_l in {"pip", "split", "full_graphic"}:
            _add_pop(cut_t + 0.16)

    peak = float(np.max(np.abs(buf)))
    if peak < 1e-4:
        return False
    if peak > 0.18:
        buf *= 0.18 / peak
    pcm = np.clip(buf * 32767.0, -32767, 32767).astype(np.int16)

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return True


# ---------------------------------------------------------------------------
# TSX Wiring & Visual Judge QA
# ---------------------------------------------------------------------------
def _check_tsc(hw: HardwareProfile) -> tuple[bool, str]:
    res = subprocess.run([hw.npx_bin, "tsc", "--noEmit"], cwd=str(STUDIO_DIR), capture_output=True, text=True)
    return res.returncode == 0, (res.stdout + "\n" + res.stderr).strip()


def _activate_studio_template(hw: HardwareProfile) -> bool:
    target = SRC_DIR / "GeneratedScenes.tsx"
    target.write_text(TEMPLATE_WRAPPER_TSX, encoding="utf-8")
    ok, err = _check_tsc(hw)
    if ok:
        _log("Deterministic StudioScenes (7 templates) active — TSC OK.")
        return True
    _log(f"StudioScenes TSC error ({err[:280]}); using safe fallback.")
    target.write_text(FALLBACK_GENERATED_TSX, encoding="utf-8")
    return False


def _visual_judge_and_refine(
    plan: DirectorPlan, props: dict[str, Any], props_file: Path, hw: HardwareProfile, fps: int = 30
) -> None:
    if not _find_gemini_api_key():
        return
    visual_scenes = [s for s in plan.scenes if s.layout != "full"]
    if not visual_scenes:
        return

    sample_frames: list[int] = []
    if len(visual_scenes) == 1:
        s = visual_scenes[0]
        dur_s = max(1.0, s.end - s.start)
        for frac in (0.15, 0.45, 0.72, 0.90):
            sample_frames.append(max(1, int(round((s.start + dur_s * frac) * fps))))
    else:
        first_s = visual_scenes[0]
        last_s = visual_scenes[-1]
        sample_frames.append(max(1, int(round((first_s.start + min(0.55, (first_s.end - first_s.start) * 0.35)) * fps))))
        sample_frames.append(max(1, int(round((first_s.start + (first_s.end - first_s.start) * 0.72) * fps))))
        sample_frames.append(max(1, int(round((last_s.start + min(0.65, (last_s.end - last_s.start) * 0.30)) * fps))))
        sample_frames.append(max(1, int(round((last_s.start + (last_s.end - last_s.start) * 0.78) * fps))))
    sample_frames = sorted(set(sample_frames))
    transcript_ref = " | ".join(
        f"{s.id} ({s.layout}/{s.template}): " + " ".join(str(w.get("word", "")) for w in s.words)
        for s in visual_scenes
    )

    tmp_dir = Path(tempfile.mkdtemp(prefix="nova_judge_"))
    try:
        imgs = []
        _log(f"Visual Judge capturing {len(sample_frames)} preview frame(s)...")
        for idx, fnum in enumerate(sample_frames):
            out_png = tmp_dir / f"f{idx}.png"
            res = subprocess.run(
                [
                    hw.npx_bin, "remotion", "still", "src/index.ts", "ReelVideo",
                    str(out_png), f"--frame={fnum}", f"--props={props_file}",
                ],
                cwd=str(STUDIO_DIR), capture_output=True, text=True,
            )
            if res.returncode == 0 and out_png.exists():
                imgs.append(out_png)
        if not imgs:
            return

        sheet = tmp_dir / "judge_sheet.jpg"
        if len(imgs) == 1:
            shutil.copy2(imgs[0], sheet)
        else:
            cmd = [hw.ffmpeg_bin, "-y", "-v", "error"]
            for p in imgs:
                cmd += ["-i", str(p)]
            inputs = "".join(f"[{i}:v]scale=540:960[v{i}];" for i in range(len(imgs)))
            stack_in = "".join(f"[v{i}]" for i in range(len(imgs)))
            coords = [f"{'0' if i % 2 == 0 else 'w0'}_{'0' if i // 2 == 0 else 'h0'}" for i in range(len(imgs))]
            fc = f"{inputs}{stack_in}xstack=inputs={len(imgs)}:layout={'|'.join(coords)}"
            cmd += ["-filter_complex", fc, "-q:v", "4", str(sheet)]
            subprocess.run(cmd, check=True)

        judge_prompt = f"""You are a strict Motion Graphics Creative Director reviewing preview frames of a 9:16 (1080x1920) vertical video.
Spoken script reference per scene:
{transcript_ref}

Check 4 things:
1. SPEAKER FACE FRAMING (in PiP circle & Split-Screen): Full head and eyes centered? Negative "face_y_shift" (-15..-22) if cut off at top; positive (+12) if way too much empty wall above head; else 0.
2. NO BLANK ENTRANCE: Main graphic card visible immediately.
3. FACTUAL & VERBATIM CLEANLINESS: No hallucinated numbers or reversed meaning.
4. LEGIBILITY & STAGE FILL: Crisp Arabic + clean English, no overflow.

Return ONLY JSON:
{{"score": <0-100>, "face_y_shift": <integer -25..25>, "issues": ["specific fix 1"]}}"""

        raw = _vision_call(judge_prompt, sheet)
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if not m:
            return
        verdict = json.loads(m.group(0))
        score = int(verdict.get("score", 90))
        face_shift = int(verdict.get("face_y_shift", 0))
        issues = verdict.get("issues") or []
        _log(f"Visual Judge score: {score}/100 | face_y_shift: {face_shift} | issues: {issues}")

        if abs(face_shift) >= 4:
            cur_y = float(props.get("faceAnchor", {}).get("y", 42.0))
            new_y = round(max(18.0, min(60.0, cur_y + face_shift)), 1)
            props["faceAnchor"]["y"] = new_y
            for sc_dict in props.get("scenes", []):
                if isinstance(sc_dict.get("faceAnchor"), dict):
                    sy = float(sc_dict["faceAnchor"].get("y", cur_y))
                    sc_dict["faceAnchor"]["y"] = round(max(18.0, min(60.0, sy + face_shift)), 1)
            props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
            _log(f"Auto-corrected faceAnchor.y: {cur_y}% -> {new_y}%")
    except Exception as e:
        _log(f"Visual Judge skipped: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

def _stage_assets(assets: list[str] | None) -> list[str]:
    if not assets:
        return []
    dst_dir = PUBLIC_DIR / "assets"
    dst_dir.mkdir(parents=True, exist_ok=True)
    staged: list[str] = []
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    for raw_item in assets:
        p = Path(raw_item).expanduser().resolve()
        if not p.exists():
            _log(f"Asset not found (skipped): {p}")
            continue
        files = sorted(f for f in p.iterdir() if f.suffix.lower() in exts) if p.is_dir() else [p]
        for f in files:
            if f.suffix.lower() not in exts:
                continue
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", f.name)
            shutil.copy2(f, dst_dir / safe_name)
            rel = f"assets/{safe_name}"
            if rel not in staged:
                staged.append(rel)
    if staged:
        _log(f"Staged {len(staged)} image asset(s) for image_showcase: {staged}")
    return staged


def _print_plan_preview(heard_transcript: str, plan: DirectorPlan, props_file: Path, video_path: Path) -> None:
    print("\n" + "=" * 68)
    print("  PLAN-ONLY PREVIEW — Review & edit props.json before rendering")
    print("=" * 68)
    print(f"Transcript: {heard_transcript}\n")
    for s in plan.scenes:
        extra = f" | image={s.image}" if s.image else (f" | stat={s.stat_value}" if s.stat_value else "")
        print(f"  [{s.id}] {s.start:5.2f}s - {s.end:5.2f}s | {s.layout:12s} | {s.template:17s} | {s.title}{extra}")
        if s.cards:
            print("       cards:", " / ".join(f"{c.title} ({c.badge})" if c.badge else c.title for c in s.cards))
        if s.elements:
            print("       elements:", " | ".join(s.elements))
        if s.code_lines:
            print("       code:", " ; ".join(s.code_lines[:3]))
        if s.footer_note:
            print(f"       footer: {s.footer_note}")
    print("-" * 68)
    print(f"Edit file : {props_file}")
    print(f"Then run  : {sys.executable} {Path(__file__)} \"{video_path}\" --rerender-only")
    print("=" * 68 + "\n", flush=True)


def _auto_clip_video(
    video: Path,
    hw: HardwareProfile,
    language: str,
    resolved_model: str,
    count: int = 1,
    min_sec: int = 25,
    max_sec: int = 55,
) -> list[Path]:
    meta = _probe_video_meta(video, hw.ffprobe_bin)
    duration = float(meta["duration"])
    if duration <= max_sec + 5:
        _log(f"Auto-clip skipped: video is already {duration:.1f}s (<= {max_sec + 5}s).")
        return [video]

    vid_hash = _fast_file_hash(video)
    asr_dir = CACHE_ROOT / f"{vid_hash}_autoclip_asr"
    asr_dir.mkdir(parents=True, exist_ok=True)
    cached_w = asr_dir / f"words_{language}_{resolved_model}.json"
    if cached_w.exists():
        words = json.loads(cached_w.read_text(encoding="utf-8"))
        _log(f"Auto-clip cache hit: {len(words)} words.")
    else:
        words = _transcribe_words(video, hw, language=language, model_name=resolved_model)
        cached_w.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")

    if not words:
        return [video]

    timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    prompt = f"""أنت مونتير Reels محترف. لديك فيديو طويل مدته {duration:.1f} ثانية.
اختر أفضل {count} مقطع/مقاطع مستقلة وذات قيمة عالية (مدة كل مقطع بين {min_sec} و{max_sec} ثانية).
قواعد صارمة:
1. يبدأ كل مقطع ببداية جملة أو سؤال قوي (Hook) وينتهي بنهاية جملة كاملة تماماً (ممنوع القص في منتصف الجملة أبداً).
2. التوقيتات start و end يجب أن تطابق التوقيتات الموجودة في النص بالثانية.
3. لا تجعل المقاطع تتداخل مع بعضها.

النص بالتوقيتات:
{timed[:14000]}

أخرج JSON Object واحد فقط:
{{"clips": [{{"start": 15.0, "end": 54.5, "reason": "سؤال قوي مع إجابة مكتملة"}}]}}"""

    raw, _ = _llm_text_call(prompt, temperature=0.15, json_mode=True)
    m = re.search(r"\{.*\}", raw, flags=re.S)
    parsed = json.loads(m.group(0)) if m else {}
    clips_spec = parsed.get("clips") or []
    out_paths: list[Path] = []
    for idx, c in enumerate(clips_spec[: max(1, count)], start=1):
        s = max(0.0, float(c.get("start", 0.0)) - 0.12)
        e = min(duration, float(c.get("end", min(duration, s + max_sec))) + 0.18)
        if e - s < 10.0:
            continue
        clip_out = video.with_name(f"{video.stem}_clip{idx}.mp4")
        _log(f"Auto-clip #{idx}: {s:.2f}s -> {e:.2f}s ({e - s:.1f}s) | {c.get('reason', '')}")

        def _cut_cmd(h: HardwareProfile, _s=s, _d=e - s, _o=clip_out):
            return [
                h.ffmpeg_bin, "-y", "-v", "error",
                "-ss", f"{_s:.3f}", "-i", str(video), "-t", f"{_d:.3f}",
                *_video_encode_args(h, crf=18),
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(_o),
            ]

        if _encode_with_fallback(_cut_cmd, hw) and clip_out.exists():
            out_paths.append(clip_out)
    return out_paths or [video]


def render_reel(
    video_path: str,
    language: str = "ar",
    whisper_model: str = "auto",
    style_note: str = "",
    brand_handle: str = "",
    enhance_audio: bool = True,
    trim_silence: bool = True,
    enable_judge: bool = True,
    show_captions: bool = False,
    enable_sfx: bool = True,
    fps: int = 30,
    crf: int = 18,
    force_rebuild: bool = False,
    rerender_only: bool = False,
    plan_only: bool = False,
    auto_clip: bool = False,
    auto_clip_count: int = 1,
    assets: list[str] | None = None,
    enable_outro: bool = True,
) -> dict[str, Any]:
    if not (STUDIO_DIR / "node_modules/remotion").exists():
        return {"status": "error", "message": f"Remotion is not installed in {STUDIO_DIR}"}

    hw = _detect_hardware()
    brand_cfg = _load_brand_config()
    resolved_handle = brand_handle.strip() or str(brand_cfg.get("handle", "")).strip()

    _log(
        f"Hardware: {hw.os_name} | CPU={hw.cpu_threads} | RAM_free={hw.ram_available_gb}GB | "
        f"GPU={hw.gpu_name} ({hw.gpu_vram_mb}MB) | Encoder={hw.video_encoder} | "
        f"Whisper={hw.whisper_device}/{hw.whisper_compute}:{hw.default_whisper_model} | Concurrency={hw.remotion_concurrency}"
    )

    video = Path(video_path).expanduser().resolve()
    if not video.exists():
        return {"status": "error", "message": f"Video not found: {video}"}

    resolved_model_early = hw.default_whisper_model if whisper_model in ("", "auto") else whisper_model
    if auto_clip and not rerender_only:
        clips = _auto_clip_video(video, hw, language, resolved_model_early, count=max(1, int(auto_clip_count)))
        if len(clips) > 1 or clips[0] != video:
            results = []
            for cp in clips:
                results.append(
                    render_reel(
                        video_path=str(cp),
                        language=language,
                        whisper_model=whisper_model,
                        style_note=style_note,
                        brand_handle=brand_handle,
                        enhance_audio=enhance_audio,
                        trim_silence=trim_silence,
                        enable_judge=enable_judge,
                        show_captions=show_captions,
                        enable_sfx=enable_sfx,
                        fps=fps,
                        crf=crf,
                        force_rebuild=force_rebuild,
                        rerender_only=False,
                        plan_only=plan_only,
                        auto_clip=False,
                        assets=assets,
                        enable_outro=enable_outro,
                    )
                )
            return results[0] if len(results) == 1 else {"status": "ok", "mode": "auto_clip_batch", "clips": results}

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    props_file = STUDIO_DIR / "props.json"
    out_video = _next_output_path(video, suffix="_STUDIO")
    fps = 60 if int(fps) >= 50 else 30

    if rerender_only and props_file.exists() and (PUBLIC_DIR / "input.mp4").exists():
        _log(f"Re-rendering existing props.json -> {out_video.name}...")
        subprocess.run(
            [
                hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo",
                str(out_video), f"--props={props_file}",
                f"--concurrency={hw.remotion_concurrency}",
                "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac",
            ],
            cwd=str(STUDIO_DIR), check=True,
        )
        props = json.loads(props_file.read_text(encoding="utf-8"))
        return {
            "status": "ok",
            "mode": "rerender_only",
            "output_video": str(out_video),
            "duration_sec": round(int(props.get("durationInFrames", 300)) / max(1, int(props.get("fps", 30))), 2),
            "props_json": str(props_file),
        }

    vid_hash = _fast_file_hash(video)
    color_grade = os.environ.get("STUDIO_COLOR_GRADE", "studio_v2").strip().lower()
    proc_sig = _short_hash(f"t={trim_silence}|e={enhance_audio}|fps={fps}|cg={color_grade}")
    brand_sig = _short_hash(json.dumps(brand_cfg, sort_keys=True)) if brand_cfg else "nobrand"
    staged_assets = _stage_assets(assets)
    assets_sig = _short_hash(",".join(staged_assets)) if staged_assets else "noassets"
    style_sig = _short_hash(f"v4.5|{brand_sig}|{assets_sig}|{style_note.strip()}")
    resolved_model = hw.default_whisper_model if whisper_model in ("", "auto") else whisper_model

    cache_dir = CACHE_ROOT / f"{vid_hash}_{proc_sig}"
    asr_cache_dir = CACHE_ROOT / f"{vid_hash}_asr_t{int(trim_silence)}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    asr_cache_dir.mkdir(parents=True, exist_ok=True)
    _prune_old_caches(max_keep=8)

    cached_video = cache_dir / "preprocessed.mp4"
    cached_meta = cache_dir / "meta.json"
    cached_face = cache_dir / "face_anchor.json"
    cached_raw_words = asr_cache_dir / f"words_raw_{language}_{resolved_model}.json"
    cached_words = asr_cache_dir / f"words_proof_v4_{language}_{resolved_model}.json"
    cached_heard = asr_cache_dir / f"heard_v4_{language}_{resolved_model}.txt"
    cached_plan = cache_dir / f"plan_{language}_{resolved_model}_{style_sig}.json"

    # Stage 1: Probe + Preprocess
    if not force_rebuild and cached_video.exists() and cached_meta.exists():
        _log("Cache hit: preprocessed video & metadata.")
        meta = json.loads(cached_meta.read_text(encoding="utf-8"))
    else:
        src_meta = _probe_video_meta(video, hw.ffprobe_bin)
        _preprocess_video(
            video, cached_video, src_meta, hw,
            target_fps=fps, enhance_audio=enhance_audio, trim_silence=trim_silence,
        )
        meta = _probe_video_meta(cached_video, hw.ffprobe_bin)
        cached_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    shutil.copy2(cached_video, PUBLIC_DIR / "input.mp4")
    duration = float(meta["duration"])

    # Stage 2: Global Face Anchor
    if not force_rebuild and cached_face.exists():
        face_anchor = json.loads(cached_face.read_text(encoding="utf-8"))
        _log(f"Cache hit: face_anchor={face_anchor}")
    else:
        face_anchor = _detect_face_anchor(cached_video, duration, hw)
        cached_face.write_text(json.dumps(face_anchor, indent=2), encoding="utf-8")

    # Stage 3: Transcription + Audio-First Proofreading
    heard_transcript = ""
    if not meta.get("has_audio", True):
        words: list[dict[str, Any]] = []
    else:
        if not force_rebuild and cached_raw_words.exists():
            raw_words = json.loads(cached_raw_words.read_text(encoding="utf-8"))
            _log(f"Cache hit: raw transcript ({len(raw_words)} words).")
        else:
            raw_words = _transcribe_words(cached_video, hw, language=language, model_name=resolved_model)
            cached_raw_words.write_text(json.dumps(raw_words, ensure_ascii=False, indent=2), encoding="utf-8")

        if not force_rebuild and cached_words.exists() and cached_heard.exists():
            words = json.loads(cached_words.read_text(encoding="utf-8"))
            heard_transcript = cached_heard.read_text(encoding="utf-8").strip()
            _log(f"Cache hit: proofread transcript ({len(words)} words).")
        else:
            words, heard_transcript = _proofread_words(raw_words, duration, cached_video, hw)
            cached_words.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
            cached_heard.write_text(heard_transcript, encoding="utf-8")
            _log(f"Heard transcript: {heard_transcript}")

    # Stage 4: Director Plan + Dynamic Per-Scene Face Tracking
    if not force_rebuild and cached_plan.exists():
        plan = DirectorPlan.model_validate(json.loads(cached_plan.read_text(encoding="utf-8")))
        _log(f"Cache hit: director plan ({len(plan.scenes)} scenes).")
    else:
        plan = _direct_bespoke_plan(
            words, duration, style_note=style_note, heard_transcript=heard_transcript, brand_cfg=brand_cfg, available_assets=staged_assets
        )
        _attach_scene_face_anchors(cached_video, plan, face_anchor)
        cached_plan.write_text(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    # Stage 5: Activate Deterministic StudioScenes (7 templates)
    _activate_studio_template(hw)

    # Stage 6: SFX & BGM
    sfx_file = ""
    if enable_sfx and _build_sfx_track(plan, duration, PUBLIC_DIR / "sfx.wav"):
        sfx_file = "sfx.wav"
    bgm_file = "bgm.mp3" if (PUBLIC_DIR / "bgm.mp3").exists() else ""

    video_frames = max(30, int(round(duration * fps)))
    outro_cfg = brand_cfg.get("outro") if (enable_outro and isinstance(brand_cfg.get("outro"), dict)) else {}
    outro_enabled = bool(outro_cfg.get("enabled") and (outro_cfg.get("headline") or resolved_handle))
    outro_frames = max(24, int(round(float(outro_cfg.get("durationSec", 1.6)) * fps))) if outro_enabled else 0

    props = {
        "videoFile": "input.mp4",
        "bgmFile": bgm_file,
        "sfxFile": sfx_file,
        "fps": fps,
        "brandHandle": resolved_handle,
        "outro": outro_cfg if outro_enabled else {"enabled": False},
        "videoDurationFrames": video_frames,
        "sourceWidth": int(meta["width"]),
        "sourceHeight": int(meta["height"]),
        "faceAnchor": face_anchor,
        "palette": plan.palette.model_dump(),
        "keywords": plan.keywords,
        "showCaptions": show_captions,
        "durationInFrames": video_frames + outro_frames,
        "words": words,
        "scenes": [s.model_dump() for s in plan.scenes],
    }
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    (cache_dir / "props.json").write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    if plan_only:
        _print_plan_preview(heard_transcript, plan, props_file, video)
        return {
            "status": "plan_ready",
            "mode": "plan_only",
            "props_json": str(props_file),
            "duration_sec": round(duration, 2),
            "outro_enabled": outro_enabled,
            "scenes_count": len(plan.scenes),
            "layouts": [s.layout for s in plan.scenes],
            "templates": [s.template for s in plan.scenes if s.layout != "full"],
            "heard_transcript": heard_transcript,
            "next_step": f"Edit {props_file} if needed, then re-run with --rerender-only",
        }

    # Stage 7: Visual Judge QA
    if enable_judge:
        _visual_judge_and_refine(plan, props, props_file, hw, fps=fps)

    # Stage 8: Final Remotion Render
    _log(f"Rendering {props['durationInFrames']} frames @ {fps}fps -> {out_video.name}...")
    subprocess.run(
        [
            hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo",
            str(out_video),
            f"--props={props_file}",
            f"--concurrency={hw.remotion_concurrency}",
            "--codec=h264",
            "--pixel-format=yuv420p",
            f"--crf={crf}",
            "--audio-codec=aac",
        ],
        cwd=str(STUDIO_DIR), check=True,
    )

    return {
        "status": "ok",
        "output_video": str(out_video),
        "duration_sec": round(duration, 2),
        "fps": fps,
        "frames": props["durationInFrames"],
        "hardware": f"{hw.gpu_name} / {hw.video_encoder} / whisper={hw.whisper_device}:{resolved_model}",
        "face_anchor": props["faceAnchor"],
        "scenes_count": len(plan.scenes),
        "layouts": [s.layout for s in plan.scenes],
        "templates": [s.template for s in plan.scenes if s.layout != "full"],
        "cache_dir": str(cache_dir),
        "props_json": str(props_file),
    }


def _build_cli() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NovaShell Video Studio Engine v4.0")
    p.add_argument("video_path", nargs="?", default="", help="Path to source video")
    p.add_argument("--language", default="ar")
    p.add_argument("--whisper-model", default="auto", help="auto|tiny|base|small|medium|large-v3-turbo")
    p.add_argument("--style-note", default="")
    p.add_argument("--brand-handle", default="")
    p.add_argument("--fps", type=int, default=30, choices=[30, 60])
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--enhance-audio", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--trim-silence", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-judge", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--show-captions", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-sfx", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--force-rebuild", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--rerender-only", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--plan-only", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--auto-clip", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--auto-clip-count", type=int, default=1)
    p.add_argument("--assets", nargs="*", default=[], help="Image files or folder for image_showcase")
    p.add_argument("--outro", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--probe-only", action="store_true", help="Print detected hardware profile and exit")
    return p


if __name__ == "__main__":
    args = _build_cli().parse_args()
    if args.probe_only:
        print(json.dumps(asdict(_detect_hardware()), indent=2))
        sys.exit(0)
    if not args.video_path and not args.rerender_only:
        print(json.dumps({"status": "error", "message": "Provide video_path or --rerender-only"}))
        sys.exit(2)
    try:
        res = render_reel(
            video_path=args.video_path or str(PUBLIC_DIR / "input.mp4"),
            language=args.language,
            whisper_model=args.whisper_model,
            style_note=args.style_note,
            brand_handle=args.brand_handle,
            enhance_audio=args.enhance_audio,
            trim_silence=args.trim_silence,
            enable_judge=args.enable_judge,
            show_captions=args.show_captions,
            enable_sfx=args.enable_sfx,
            fps=args.fps,
            crf=args.crf,
            force_rebuild=args.force_rebuild,
            rerender_only=args.rerender_only,
            plan_only=args.plan_only,
            auto_clip=args.auto_clip,
            auto_clip_count=args.auto_clip_count,
            assets=args.assets,
            enable_outro=args.outro,
        )
        print(RESULT_MARKER + json.dumps(res, ensure_ascii=False), flush=True)
    except Exception as exc:
        print(RESULT_MARKER + json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), flush=True)
        sys.exit(1)
