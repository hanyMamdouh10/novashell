#!/usr/bin/env python3
"""
NovaShell Video Studio Engine v5.0 (Dynamic Dual-Aspect: 9:16 Reels & 16:9 YouTube)
- Auto hardware profile: RTX CUDA large-v3-turbo/medium + NVENC vs CPU int8 small + libx264
- Dynamic aspect ratio (--aspect auto|9:16|16:9) + speaker-aware floating glass side_card
- 9 deterministic StudioScenes templates incl. Omar Maher-style glowing snake roadmap_path
- Word-timestamp aligned step_times so every node/code line lights up when spoken
- Per-scene dynamic face tracking, ambient style selector, scene accent tints, progressive chimes
- --plan-only review, --auto-clip smart hook cutting, --assets screenshots, brand.json + Outro CTA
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
    "DevOps, Cybersecurity, Problem Solving, Front-End, Developer, AI, Python, Terraform."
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
    "server": "Server", "network": "Network", "video": "Video", "terraform": "Terraform",
    "front-end": "Front-End", "backend": "Backend",
}

_AR_STOPWORDS = {
    "في", "من", "على", "الى", "إلى", "عن", "مع", "هو", "هي", "هم", "ان", "إن",
    "أن", "ده", "دي", "دا", "دول", "اللي", "كل", "بعد", "قبل", "او", "أو", "بس",
    "يعني", "عشان", "لو", "لا", "ما", "مش", "ثم", "كان", "يكون", "هنا", "هناك",
}

TEMPLATE_WRAPPER_TSX = """import React from "react";
import { StudioScene, StudioSceneProps } from "./StudioScenes";

export type GeneratedSceneProps = StudioSceneProps;

export const GeneratedScene: React.FC<GeneratedSceneProps> = (props) => {
  return <StudioScene {...props} />;
};
"""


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
    layout: Literal["full", "pip", "split", "full_graphic", "side_card"] = "full"
    template: Literal[
        "compare",
        "status_focus",
        "steps_flow",
        "concept_grid",
        "code_terminal",
        "architecture_flow",
        "stat_hero",
        "image_showcase",
        "roadmap_path",
    ] = "concept_grid"
    card_side: Literal["auto", "left", "right"] = "auto"
    scene_accent: str = ""
    progress_badge: str = ""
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
    step_times: list[float] = Field(default_factory=list)
    footer_note: str = ""
    faceAnchor: dict[str, float] | None = None
    words: list[dict[str, Any]] = Field(default_factory=list)


class DirectorPlan(BaseModel):
    palette: PaletteModel = Field(default_factory=PaletteModel)
    ambient_style: Literal["grid", "dots", "orbs", "mesh"] = "grid"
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

    use_cuda = cuda_devices > 0 and gpu_vram >= 3500
    whisper_device = "cuda" if use_cuda else "cpu"
    whisper_compute = "float16" if use_cuda else "int8"
    if use_cuda and gpu_vram >= 7500:
        default_whisper_model = "large-v3-turbo"
    elif use_cuda:
        default_whisper_model = "medium"
    else:
        default_whisper_model = "small"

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
# Text / API Helpers (zero retired 404 models)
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
        models: list[str] = []
        for m in (preferred, "gemini-2.5-flash"):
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
# Hashing / Caching / Naming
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
# Probe & Preprocessing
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
    is_hdr = color_transfer.lower() in {"smpte2084", "arib-std-b67"} or color_primaries.lower() == "bt2020"
    fps_raw = str(st.get("r_frame_rate") or "30/1")
    try:
        num, den = fps_raw.split("/")
        src_fps = round(float(num) / max(1.0, float(den)), 2)
    except Exception:
        src_fps = 30.0

    return {
        "duration": round(dur, 3), "width": w, "height": h, "src_fps": src_fps,
        "pix_fmt": str(st.get("pix_fmt") or ""), "codec": str(st.get("codec_name") or ""),
        "is_hdr": is_hdr, "has_audio": bool(a_streams),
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
    parts += ["scale=trunc(iw/2)*2:trunc(ih/2)*2", f"fps={target_fps}", "format=yuv420p"]
    return ",".join(parts)


def _encode_with_fallback(cmd_builder, hw: HardwareProfile) -> bool:
    res = subprocess.run(cmd_builder(hw), capture_output=True, text=True)
    if res.returncode == 0:
        return True
    if hw.video_encoder != "libx264":
        _log(f"{hw.video_encoder} failed; falling back to libx264...")
        cpu_hw = HardwareProfile(**{**asdict(hw), "video_encoder": "libx264"})
        res2 = subprocess.run(cmd_builder(cpu_hw), capture_output=True, text=True)
        return res2.returncode == 0
    _log(f"FFmpeg stderr: {res.stderr[-500:]}")
    return False


def _preprocess_video(
    src: Path, dst: Path, meta: dict[str, Any], hw: HardwareProfile,
    target_fps: int = 30, enhance_audio: bool = True, trim_silence: bool = True,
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
        silences = [
            (max(0.0, s + 0.14), min(duration, (ends[i] if i < len(ends) else duration) - 0.14))
            for i, s in enumerate(starts)
            if (ends[i] if i < len(ends) else duration) - s >= 0.65
        ]
        keep, cursor = [], 0.0
        for s, e in silences:
            if s > cursor + 0.12:
                keep.append((cursor, s))
            cursor = max(cursor, e)
        if duration > cursor + 0.12:
            keep.append((cursor, duration))

        kept_total = sum(e - s for s, e in keep)
        if keep and 1.5 <= kept_total < duration - 0.5:
            _log(f"Trimming {len(silences)} silence segment(s) ({duration:.1f}s -> ~{kept_total:.1f}s)...")
            seg_dir = Path(tempfile.mkdtemp(prefix="nova_segs_"))
            try:
                seg_files = []
                for i, (s, e) in enumerate(keep):
                    seg_out = seg_dir / f"seg_{i:04d}.mp4"
                    pre = max(0.0, s - 1.5)
                    def _cmd(h: HardwareProfile, _seg=seg_out, _pre=pre, _post=s - pre, _d=e - s):
                        return [
                            h.ffmpeg_bin, "-y", "-v", "error", "-ss", f"{_pre:.3f}", "-i", str(src),
                            "-ss", f"{_post:.3f}", "-t", f"{_d:.3f}", "-vf", vf,
                            "-af", "aresample=async=1:first_pts=0", *_video_encode_args(h, crf=18),
                            "-g", str(target_fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                            "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(_seg),
                        ]
                    if not _encode_with_fallback(_cmd, hw) or not seg_out.exists():
                        raise RuntimeError(f"Segment {i} failed")
                    seg_files.append(seg_out)
                list_file = seg_dir / "concat.txt"
                list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
                concat_cmd = [hw.ffmpeg_bin, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c:v", "copy"]
                concat_cmd += (["-af", af_master, "-c:a", "aac", "-b:a", "192k"] if enhance_audio else ["-c:a", "copy"])
                concat_cmd += ["-movflags", "+faststart", str(tmp_dst)]
                res = subprocess.run(concat_cmd, capture_output=True, text=True)
                if res.returncode == 0 and tmp_dst.exists():
                    shutil.move(str(tmp_dst), str(dst))
                    return
            except Exception as e:
                _log(f"Silence trimming skipped ({e}).")
            finally:
                shutil.rmtree(seg_dir, ignore_errors=True)
                tmp_dst.unlink(missing_ok=True)

    _log(f"Preprocessing clip via {hw.video_encoder}...")
    def _single_cmd(h: HardwareProfile):
        c = [h.ffmpeg_bin, "-y", "-v", "error", "-i", str(src), "-vf", vf] + _video_encode_args(h, crf=18)
        c += ["-g", str(target_fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        if has_audio:
            if enhance_audio:
                c += ["-af", af_master]
            c += ["-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k"]
        else:
            c += ["-an"]
        return c + ["-movflags", "+faststart", str(tmp_dst)]
    if _encode_with_fallback(_single_cmd, hw) and tmp_dst.exists():
        shutil.move(str(tmp_dst), str(dst))
    elif src.resolve() != dst.resolve():
        shutil.copy2(src, dst)


# ---------------------------------------------------------------------------
# Dynamic Face Tracking
# ---------------------------------------------------------------------------
def _norm_percent(val: float, default: float) -> float:
    if val <= 0:
        return default
    return val * 100.0 if val <= 1.0 else (val / 10.0 if val > 100.0 else val)


def _sample_faces_at_times(video: Path, timestamps: list[float]) -> tuple[list[tuple[float, float]], str]:
    try:
        import cv2
    except Exception:
        return [], ""
    cap = cv2.VideoCapture(str(video))
    pts: list[tuple[float, float]] = []
    engine, mp_detector, haar = "OpenCV-Haar", None, None
    try:
        try:
            import mediapipe as mp
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_detection"):
                mp_detector = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.45)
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
                res = mp_detector.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                if res.detections:
                    best = max(res.detections, key=lambda d: d.location_data.relative_bounding_box.width * d.location_data.relative_bounding_box.height)
                    bb = best.location_data.relative_bounding_box
                    pts.append(((bb.xmin + bb.width * 0.5) * 100.0, (bb.ymin + bb.height * 0.38) * 100.0))
            elif haar is not None:
                faces = haar.detectMultiScale(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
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
        x = max(18.0, min(82.0, statistics.median(p[0] for p in pts)))
        y = max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
        _log(f"Local face anchor ({engine}, {len(pts)}/5 frames): x={x:.1f}%, y={y:.1f}%")
        return {"x": round(x, 1), "y": round(y, 1)}
    return {"x": 50.0, "y": 42.0}


def _attach_scene_face_anchors(video: Path, plan: DirectorPlan, fallback: dict[str, float]) -> None:
    tracked = 0
    for sc in plan.scenes:
        if sc.layout == "full_graphic":
            sc.faceAnchor = dict(fallback)
            continue
        dur_s = max(0.4, sc.end - sc.start)
        pts, _ = _sample_faces_at_times(video, [sc.start + dur_s * r for r in (0.22, 0.50, 0.78)])
        if pts:
            x = max(18.0, min(82.0, statistics.median(p[0] for p in pts)))
            y = max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
            sc.faceAnchor = {"x": round(0.75 * x + 0.25 * fallback["x"], 1), "y": round(0.75 * y + 0.25 * fallback["y"], 1)}
            tracked += 1
        else:
            sc.faceAnchor = dict(fallback)
    if tracked:
        _log(f"Dynamic per-scene face tracking attached to {tracked}/{len(plan.scenes)} scene(s).")


# ---------------------------------------------------------------------------
# Word-Synced Step Alignment (makes roadmap_path, steps_flow & code light up on cue!)
# ---------------------------------------------------------------------------
def _tokenize_match(text: str) -> set[str]:
    clean = re.sub(r"[^\w\s\u0600-\u06FF]", " ", (text or "").lower())
    out = set()
    for t in clean.split():
        t_norm = re.sub(r"^[وفب]?(?:ال)?", "", t) if re.search(r"[\u0600-\u06FF]", t) else t
        if t_norm in _AR_STOPWORDS:
            continue
        if len(t_norm) >= 3 or (t_norm.isascii() and len(t_norm) >= 2):
            out.add(t_norm)
    return out


def _align_step_times_to_words(plan: DirectorPlan) -> None:
    sync_templates = {"roadmap_path", "steps_flow", "architecture_flow", "code_terminal"}
    synced_count = 0
    for sc in plan.scenes:
        if sc.template not in sync_templates:
            continue
        items_text: list[str] = []
        if sc.template == "code_terminal":
            items_text = sc.code_lines[:7] or sc.elements[:7]
        elif sc.cards:
            items_text = [f"{c.title} {c.subtitle} {c.badge}" for c in sc.cards[:6]]
        else:
            items_text = sc.elements[:6]

        n = len(items_text)
        if n < 2:
            continue

        dur_s = max(1.0, sc.end - sc.start)
        scene_words = sc.words or []
        raw_hits: list[float | None] = []
        last_word_idx = 0

        for txt in items_text:
            keys = _tokenize_match(txt)
            hit_rel: float | None = None
            if keys and scene_words:
                for wi in range(last_word_idx, len(scene_words)):
                    wtoks = _tokenize_match(str(scene_words[wi].get("word", "")))
                    if keys & wtoks:
                        rel_t = max(0.0, min(dur_s - 0.35, float(scene_words[wi]["start"]) - sc.start))
                        hit_rel = round(rel_t, 2)
                        last_word_idx = wi + 1
                        break
            raw_hits.append(hit_rel)

        # Fill unmatched slots smoothly while enforcing strictly increasing timing
        fallback_span = max(0.8, dur_s * 0.74)
        aligned: list[float] = []
        for i in range(n):
            base = round(0.0 if i == 0 else (i / n) * fallback_span, 2)
            cand = raw_hits[i] if raw_hits[i] is not None else base
            if i > 0:
                cand = max(aligned[-1] + 0.35, min(dur_s - 0.25, cand))
            else:
                cand = min(cand, 0.45)
            aligned.append(round(cand, 2))

        sc.step_times = aligned
        if any(h is not None for h in raw_hits):
            synced_count += 1
    if synced_count:
        _log(f"Word-synced progressive step timing aligned on {synced_count} scene(s).")


# ---------------------------------------------------------------------------
# Transcription & Audio-First Proofreading
# ---------------------------------------------------------------------------
def _transcribe_words(video: Path, hw: HardwareProfile, language: str = "ar", model_name: str = "auto") -> list[dict[str, Any]]:
    from faster_whisper import WhisperModel
    resolved_model = hw.default_whisper_model if model_name in ("", "auto") else model_name

    def _run(dev: str, ctype: str, m_name: str) -> list[dict[str, Any]]:
        _log(f"Transcribing with faster-whisper ({m_name}, device={dev}, compute={ctype})...")
        model = WhisperModel(m_name, device=dev, compute_type=ctype)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            wav_path = Path(tf.name)
        try:
            subprocess.run(
                [hw.ffmpeg_bin, "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", "-f", "wav", str(wav_path)],
                check=True,
            )
            with wave.open(str(wav_path), "rb") as wf:
                audio_np = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            segs, _ = model.transcribe(
                audio_np, language=language or None, word_timestamps=True, vad_filter=True, beam_size=5,
                initial_prompt=BILINGUAL_WHISPER_PROMPT if (language or "ar").startswith("ar") else None,
            )
            return [
                {"word": w.word.strip(), "start": round(float(w.start), 2), "end": round(float(w.end), 2)}
                for seg in segs for w in (seg.words or []) if w.word.strip()
            ]
        finally:
            wav_path.unlink(missing_ok=True)

    try:
        return _run(hw.whisper_device, hw.whisper_compute, resolved_model)
    except Exception as e:
        if hw.whisper_device == "cuda":
            _log(f"CUDA Whisper failed ({e}); retrying on CPU int8 (small)...")
            return _run("cpu", "int8", "small")
        raise


def _proofread_words(words: list[dict[str, Any]], duration: float, video_path: Path | None, hw: HardwareProfile) -> tuple[list[dict[str, Any]], str]:
    if not words:
        return words, ""
    raw_sentence = " ".join(w["word"] for w in words)
    prompt = f"""أنت مدقق لغوي محترف للعامية المصرية والمصطلحات التقنية.
استمع للصوت المرفق أولاً قبل الاعتماد على تهجئة Whisper، وصحّح أي تشويه في العامية المصرية (مثل الكلمات المتضادة أو الغريبة).

التفريغ المبدئي للتوقيت:
{json.dumps(words, ensure_ascii=False)}

النص المبدئي: "{raw_sentence}"

أخرج JSON Object واحد فقط:
{{
  "heard_transcript": "النص الحرفي الكامل لما تسمعه فعلاً، مع المصطلحات الإنجليزية بحروف إنجليزية بدون ال/الـ قبلها.",
  "words": [نفس العناصر مع تصحيح حقل word وحفظ start/end]
}}"""

    raw = _audio_call("استمع جيداً للتسجيل الصوتي المرفق من بدايته حتى نهايته ونفّذ التعليمات:\n\n" + prompt, video_path, hw.ffmpeg_bin) if video_path else ""
    if raw:
        _log("Audio-first Arabic/English proofreading complete.")
    else:
        try:
            raw, _ = _llm_text_call(prompt, temperature=0.05, json_mode=True)
        except Exception as e:
            _log(f"Proofread skipped ({e}).")
            return words, raw_sentence

    heard_text, fixed = "", None
    m_obj = re.search(r"\{.*\}", raw, flags=re.S)
    if m_obj:
        try:
            parsed = json.loads(m_obj.group(0))
            if isinstance(parsed, dict):
                heard_text = _clean_mixed_phrase(str(parsed.get("heard_transcript", "")))
                fixed = parsed.get("words")
        except Exception:
            fixed = None

    if not isinstance(fixed, list) or not fixed:
        return words, heard_text or raw_sentence

    try:
        if len(fixed) == len(words):
            pairs = list(zip(words, fixed))
        elif abs(len(fixed) - len(words)) <= max(3, int(len(words) * 0.25)):
            pairs = [(it, it) for it in fixed if isinstance(it, dict) and "start" in it and "end" in it]
        else:
            return words, heard_text or raw_sentence

        expanded: list[dict[str, Any]] = []
        for orig, item in pairs:
            txt_w = _clean_mixed_phrase(str(item.get("word", "")))
            if not txt_w:
                continue
            parts = txt_w.split()
            s = max(0.0, min(duration, float(orig["start"])))
            e = max(s + 0.08, min(duration, float(orig["end"])))
            step = (e - s) / len(parts)
            for idx, part in enumerate(parts):
                expanded.append({"word": part, "start": round(s + idx * step, 2), "end": round(s + (idx + 1) * step, 2)})
        if not expanded or len(expanded) < max(3, int(len(words) * 0.7)):
            return words, heard_text or raw_sentence
        return expanded, heard_text or " ".join(w["word"] for w in expanded)
    except Exception:
        return words, heard_text or raw_sentence


# ---------------------------------------------------------------------------
# Dynamic Director (9 templates + 5 layouts incl. Omar Maher side_card/roadmap_path)
# ---------------------------------------------------------------------------
_VALID_TEMPLATES = {
    "compare", "status_focus", "steps_flow", "concept_grid",
    "code_terminal", "architecture_flow", "stat_hero", "image_showcase", "roadmap_path",
}
_VALID_LAYOUTS = {"full", "pip", "split", "full_graphic", "side_card"}


def _sanitize_tone(val: Any) -> str:
    s = str(val or "accent").strip().lower()
    return s if s in {"positive", "negative", "warning", "accent", "neutral"} else "accent"


def _normalize_plan(
    raw_dict: dict[str, Any], words: list[dict[str, Any]], duration: float,
    brand_cfg: dict[str, Any], aspect: str, ambient_override: str,
    available_assets: list[str] | None = None,
) -> DirectorPlan:
    pal_raw = dict(raw_dict.get("palette") if isinstance(raw_dict.get("palette"), dict) else {})
    if isinstance(brand_cfg.get("palette"), dict):
        pal_raw.update(brand_cfg["palette"])
    try:
        palette = PaletteModel.model_validate(pal_raw)
    except Exception:
        palette = PaletteModel()

    amb = ambient_override if ambient_override in {"grid", "dots", "orbs", "mesh"} else str(raw_dict.get("ambient_style", "grid")).strip().lower()
    if amb not in {"grid", "dots", "orbs", "mesh"}:
        amb = "grid"

    keywords = [_clean_mixed_phrase(str(k)) for k in (raw_dict.get("keywords") or []) if str(k).strip()][:8]
    valid_assets = set(available_assets or [])

    cleaned: list[SceneModel] = []
    for idx, sc in enumerate(raw_dict.get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        layout = str(sc.get("layout", "full")).strip()
        if layout not in _VALID_LAYOUTS:
            layout = "side_card" if aspect == "16:9" else "pip"
        template = str(sc.get("template", "concept_grid")).strip()
        if template not in _VALID_TEMPLATES:
            template = "concept_grid"
        card_side = str(sc.get("card_side", "auto")).strip().lower()
        if card_side not in {"auto", "left", "right"}:
            card_side = "auto"
        accent = str(sc.get("scene_accent", "") or "").strip()
        if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
            accent = ""
        zoom = str(sc.get("zoom", "none")).strip()
        if zoom not in {"in", "out", "none"}:
            zoom = "none"
        try:
            s = max(0.0, min(duration, float(sc.get("start", 0.0))))
            e = max(s + 0.5, min(duration, float(sc.get("end", duration))))
        except Exception:
            continue

        norm_cards: list[CardModel] = []
        for c in (sc.get("cards") or [])[:6]:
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
        img_rel = str(sc.get("image", "") or "").strip()
        if img_rel and img_rel not in valid_assets and not (PUBLIC_DIR / img_rel).exists():
            img_rel = ""
        if template == "image_showcase" and not img_rel:
            template = "concept_grid"

        cleaned.append(
            SceneModel(
                id=f"s{idx + 1}",
                layout=layout,          # type: ignore[arg-type]
                template=template,      # type: ignore[arg-type]
                card_side=card_side,    # type: ignore[arg-type]
                scene_accent=accent,
                progress_badge=_clean_mixed_phrase(str(sc.get("progress_badge", "")))[:20],
                zoom=zoom,              # type: ignore[arg-type]
                start=round(s, 2), end=round(e, 2),
                title=_clean_mixed_phrase(str(sc.get("title", ""))),
                subtitle=_clean_mixed_phrase(str(sc.get("subtitle", ""))),
                icon=str(sc.get("icon", "layer") or "layer").strip().lower(),
                tone=_sanitize_tone(sc.get("tone")),  # type: ignore[arg-type]
                gauge_label=_clean_mixed_phrase(str(sc.get("gauge_label", "")))[:10],
                gauge_caption=_clean_mixed_phrase(str(sc.get("gauge_caption", "")))[:14],
                gauge_level=max(0.05, min(1.0, g_lvl)),
                stat_value=_clean_mixed_phrase(str(sc.get("stat_value", "")))[:12],
                stat_unit=_clean_mixed_phrase(str(sc.get("stat_unit", "")))[:32],
                code_lines=code_lines,
                image=img_rel,
                cards=norm_cards,
                visual_concept=str(sc.get("visual_concept", "")).strip(),
                elements=[_clean_mixed_phrase(str(x)) for x in (sc.get("elements") or []) if str(x).strip()][:6],
                footer_note=_clean_mixed_phrase(str(sc.get("footer_note", ""))),
            )
        )

    if not cleaned:
        cleaned = [SceneModel(id="s1", layout="full", zoom="in", start=0.0, end=round(duration, 2))]

    cleaned.sort(key=lambda s: s.start)
    cleaned[0].start = 0.0
    min_dur = 2.0 if duration >= 4.0 else 0.8
    merged: list[SceneModel] = []
    for sc in cleaned:
        if not merged:
            merged.append(sc)
            continue
        prev = merged[-1]
        sc.start = prev.end
        if sc.end - sc.start < min_dur and duration > min_dur * 2:
            prev.end = round(min(duration, max(prev.end, sc.end)), 2)
        elif sc.end > sc.start + 0.4:
            merged.append(sc)
    merged[-1].end = round(duration, 2)

    if len(merged) >= 2 and merged[0].layout == "full_graphic":
        merged[0].layout = "side_card" if aspect == "16:9" else "pip"

    for i in range(1, len(merged)):
        if merged[i].layout == "full_graphic" and merged[i - 1].layout == "full_graphic":
            merged[i].layout = "side_card" if aspect == "16:9" else "split"

    for i, sc in enumerate(merged):
        sc.id = f"s{i + 1}"
        sc.words = [w for w in words if w["start"] >= sc.start - 0.1 and w["start"] < sc.end + 0.05]

    return DirectorPlan(palette=palette, ambient_style=amb, keywords=keywords, scenes=merged)  # type: ignore[arg-type]


def _direct_bespoke_plan(
    words: list[dict[str, Any]], duration: float, aspect: str = "9:16",
    style_note: str = "", heard_transcript: str = "", brand_cfg: dict[str, Any] | None = None,
    ambient_override: str = "auto", available_assets: list[str] | None = None,
) -> DirectorPlan:
    brand_cfg = brand_cfg or {}
    combined_style = " | ".join(x for x in (str(brand_cfg.get("style_note", "")).strip(), style_note.strip()) if x)
    transcript_timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    source_truth = heard_transcript.strip() or " ".join(w["word"] for w in words)
    assets_list = available_assets or []
    assets_prompt = (
        f"\n   - `image_showcase`: لعرض صورة حقيقية من القائمة المتاحة فقط: {json.dumps(assets_list, ensure_ascii=False)}."
        if assets_list else ""
    )
    layout_guidance = (
        "فيديو عرضي 16:9 (أسلوب Omar Maher / YouTube Studio): اعتمد أساساً على التبديل الديناميكي بين `side_card` (كارت زجاجي عائم جنب المتحدث — المفضل للشرح!) و`full` (للهوك والختام) و`full_graphic` (للخرائط الكاملة)."
        if aspect == "16:9"
        else "فيديو رأسي 9:16 (Reels/Shorts): نوّع بين `full`, `pip`, `split`, `side_card`, `full_graphic` (ممنوع `full_graphic` في `s1` وممنوع مشهدين `full_graphic` متتاليين)."
    )

    prompt = f"""أنت Creative Director عالمي لإنتاج فيديوهات تقنية ديناميكية بأسلوب Omar Maher و Vox و Fireship.
المقاس المستهدف: {aspect} | مدة الفيديو: {duration:.2f} ثانية.
توجيه الإخراج للمقاس: {layout_guidance}
ملاحظة المستخدم: {combined_style or 'تصميم استوديو ديناميكي مظلم عالي التباين مع تنوع بصري وحركة حية متزامنة مع الكلام'}

النص الصوتي المسموع حرفياً:
"{source_truth}"

التوقيتات التقريبية لكل كلمة:
{transcript_timed[:7000]}

قواعد صارمة:
1. استخدم على الأقل 3 قوالب مختلفة؛ وإذا وُجدت فكرة فيها **سلسلة مراحل أو نقاط مترابطة (3 إلى 6 عناصر)** استخدم **`roadmap_path`** ليرسم مساراً متعرجاً مضيئاً ينوّر خطوة بخطوة مع الكلام!
2. ممنوع اختلاق أرقام أو عكس المعنى، وممنوع لصق "ال" أو "لل" قبل الكلمات الإنجليزية.
3. اجعل العناوين محددة وذكية (2–4 كلمات) وكل نقطة في `elements` أو `footer_note` قصيرة (3–7 كلمات).
4. يمكنك تمرير `scene_accent` (Hex مثل "#38bdf8" أو "#34d399" أو "#a78bfa" أو "#fbbf24") للتنويع اللوني الهادئ بين المشاهد.
5. اختر `template` الأنسب لكل مشهد غير `full`:
   - **`roadmap_path`**: مسار مضيء من 3 إلى 6 مراحل مترابطة داخل `cards` (`title`, `subtitle` قصير جداً, `icon`, `tone`) مع `progress_badge` مثل "4 مراحل" أو "خطوة بخطوة".
   - `compare`: مقارنة حالتين متماثلتين (`cards` عنصران).
   - `architecture_flow`: مخطط معماري رأسي بأسهم بيانات متحركة (2–4 عُقد).
   - `code_terminal`: أوامر Terminal أو كود حقيقي (`code_lines`).
   - `stat_hero`: رقم حقيقي مذكور صراحةً في الكلام فقط (`stat_value`, `stat_unit`).
   - `status_focus`: مؤشر دائري (`gauge_label` 3–5 حروف إنجليزية مثل CORE/DEEP/HIGH/FAST، `gauge_caption` كلمة أو كلمتان).
   - `steps_flow`: خطوات مرقّمة متسلسلة (2–4 عناصر).
   - `concept_grid`: شبكة مفاهيم (2–4 عناصر).{assets_prompt}
6. الأيقونات المسموحة: `wifi|video|zap|cloud|shield|db|net|code|chart|layer|server`.
7. الإيقاع: كل مشهد بين 3.0 و8.5 ثوانٍ (مشاهد `roadmap_path` تاخد 5 إلى 12 ثانية عشان كل مرحلة تنوّر براحتها وقت الشرح).

أخرج JSON Object واحد فقط:
{{
  "ambient_style": "grid|dots|orbs|mesh",
  "palette": {{"bg": "...", "bgFlat": "#070b14", "cardBg": "rgba(15,23,42,0.92)", "cardBorder": "rgba(148,163,184,0.25)", "subBg": "rgba(30,41,59,0.90)", "text": "#f8fafc", "muted": "#94a3b8", "accent": "#38bdf8", "accent2": "#34d399", "accentSoft": "rgba(56,189,248,0.16)", "isDark": true}},
  "keywords": ["..."],
  "scenes": [
    {{
      "id": "s1",
      "layout": "full|pip|split|full_graphic|side_card",
      "template": "roadmap_path|compare|status_focus|steps_flow|concept_grid|code_terminal|architecture_flow|stat_hero|image_showcase",
      "card_side": "auto|left|right",
      "scene_accent": "#38bdf8",
      "progress_badge": "5 مراحل",
      "zoom": "in|out|none",
      "start": 0.0,
      "end": 5.0,
      "title": "...",
      "subtitle": "",
      "icon": "zap",
      "tone": "positive|negative|warning|accent|neutral",
      "gauge_label": "",
      "gauge_caption": "",
      "gauge_level": 0.6,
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
                _log(f"Director plan generated via {model_used} ({len(parsed['scenes'])} raw scenes, aspect={aspect}).")
                break
            last_err = f"Empty scenes ({raw[:150]})"
        except Exception as e:
            last_err = str(e)
        _log(f"Director attempt {attempt + 1} failed: {last_err}")

    if not raw_dict.get("scenes"):
        raise RuntimeError(f"Director LLM failed: {last_err}")
    return _normalize_plan(raw_dict, words, duration, brand_cfg, aspect, ambient_override, available_assets=assets_list)


# ---------------------------------------------------------------------------
# Dynamic SFX (Whoosh + Pop + Progressive Node Activation Chimes)
# ---------------------------------------------------------------------------
def _build_sfx_track(plan: DirectorPlan, duration: float, out_wav: Path) -> bool:
    if len(plan.scenes) <= 1 and not any(s.step_times for s in plan.scenes):
        return False
    sr = 44100
    total = max(1, int(round(duration * sr)))
    buf = np.zeros(total, dtype=np.float32)
    rng = np.random.default_rng(42)

    def _add_whoosh(at_sec: float) -> None:
        dur_s, start = 0.28, int(at_sec * sr) - int(0.08 * sr)
        n = int(dur_s * sr)
        if 0 <= start < total:
            end = min(total, start + n)
            k = end - start
            if k >= 16:
                noise = rng.normal(0.0, 1.0, k).astype(np.float32)
                ker = np.hanning(31).astype(np.float32)
                ker /= ker.sum()
                env = np.sin(np.linspace(0.0, np.pi, k, dtype=np.float32)) ** 2
                buf[start:end] += np.convolve(noise, ker, mode="same") * env * 0.20

    def _add_pop(at_sec: float) -> None:
        dur_s, start = 0.08, int(at_sec * sr)
        if 0 <= start < total:
            end = min(total, start + int(dur_s * sr))
            k = end - start
            if k >= 16:
                t = np.linspace(0.0, dur_s, k, dtype=np.float32)
                freq = np.linspace(480.0, 210.0, k, dtype=np.float32)
                buf[start:end] += np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 42.0) * 0.075

    def _add_chime(at_sec: float, step_idx: int) -> None:
        dur_s, start = 0.14, int(at_sec * sr)
        if 0 <= start < total:
            end = min(total, start + int(dur_s * sr))
            k = end - start
            if k >= 16:
                t = np.linspace(0.0, dur_s, k, dtype=np.float32)
                base_f = 523.25 * (1.0 + 0.08 * min(step_idx, 5))  # gentle ascending ping
                buf[start:end] += np.sin(2.0 * np.pi * base_f * t) * np.exp(-t * 28.0) * 0.055

    for i, sc in enumerate(plan.scenes):
        if i > 0:
            if plan.scenes[i - 1].layout != sc.layout:
                _add_whoosh(sc.start)
            if sc.layout != "full":
                _add_pop(sc.start + 0.14)
        if sc.template == "roadmap_path" and sc.step_times:
            for si, rel_t in enumerate(sc.step_times[1:], start=1):
                _add_chime(sc.start + rel_t, si)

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
# TSX Wiring, Assets, Preview, Auto-Clip & Visual Judge
# ---------------------------------------------------------------------------
def _activate_studio_template(hw: HardwareProfile) -> bool:
    (SRC_DIR / "GeneratedScenes.tsx").write_text(TEMPLATE_WRAPPER_TSX, encoding="utf-8")
    res = subprocess.run([hw.npx_bin, "tsc", "--noEmit"], cwd=str(STUDIO_DIR), capture_output=True, text=True)
    if res.returncode == 0:
        _log("Dynamic StudioScenes (9 templates incl. roadmap_path) active — TSC OK.")
        return True
    _log(f"TSC error: {(res.stdout + res.stderr)[:320]}")
    return False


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
            continue
        files = sorted(f for f in p.iterdir() if f.suffix.lower() in exts) if p.is_dir() else [p]
        for f in files:
            safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", f.name)
            shutil.copy2(f, dst_dir / safe_name)
            rel = f"assets/{safe_name}"
            if rel not in staged:
                staged.append(rel)
    return staged


def _print_plan_preview(heard_transcript: str, plan: DirectorPlan, aspect: str, props_file: Path, video_path: Path) -> None:
    print("\n" + "=" * 72)
    print(f"  PLAN-ONLY PREVIEW (v5.0 | aspect={aspect} | ambient={plan.ambient_style})")
    print("=" * 72)
    print(f"Transcript: {heard_transcript}\n")
    for s in plan.scenes:
        side = f" ({s.card_side})" if s.layout == "side_card" else ""
        st = f" | steps={s.step_times}" if s.step_times else ""
        print(f"  [{s.id}] {s.start:5.2f}s - {s.end:5.2f}s | {s.layout + side:16s} | {s.template:17s} | {s.title}{st}")
        if s.cards:
            print("       cards:", " -> ".join(c.title for c in s.cards))
        if s.footer_note:
            print(f"       footer: {s.footer_note}")
    print("-" * 72)
    print(f"Edit file : {props_file}")
    print(f"Then run  : {sys.executable} {Path(__file__)} \"{video_path}\" --rerender-only")
    print("=" * 72 + "\n", flush=True)


def _auto_clip_video(video: Path, hw: HardwareProfile, language: str, resolved_model: str, count: int = 1, min_sec: int = 25, max_sec: int = 58) -> list[Path]:
    meta = _probe_video_meta(video, hw.ffprobe_bin)
    duration = float(meta["duration"])
    if duration <= max_sec + 5:
        return [video]
    asr_dir = CACHE_ROOT / f"{_fast_file_hash(video)}_autoclip_asr"
    asr_dir.mkdir(parents=True, exist_ok=True)
    cached_w = asr_dir / f"words_{language}_{resolved_model}.json"
    if cached_w.exists():
        words = json.loads(cached_w.read_text(encoding="utf-8"))
    else:
        words = _transcribe_words(video, hw, language=language, model_name=resolved_model)
        cached_w.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
    if not words:
        return [video]

    timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    prompt = f"""اختر أفضل {count} مقطع/مقاطع مستقلة (مدة كل مقطع بين {min_sec} و{max_sec} ثانية) من الفيديو التالي.
يبدأ ببداية جملة/سؤال قوي وينتهي بنهاية جملة كاملة تماماً.
{timed[:14000]}
أخرج JSON فقط: {{"clips": [{{"start": 15.0, "end": 54.5, "reason": "..."}}]}}"""
    raw, _ = _llm_text_call(prompt, temperature=0.15, json_mode=True)
    m = re.search(r"\{.*\}", raw, flags=re.S)
    clips_spec = (json.loads(m.group(0)).get("clips") if m else []) or []
    out_paths: list[Path] = []
    for idx, c in enumerate(clips_spec[: max(1, count)], start=1):
        s = max(0.0, float(c.get("start", 0.0)) - 0.12)
        e = min(duration, float(c.get("end", min(duration, s + max_sec))) + 0.18)
        if e - s < 10.0:
            continue
        clip_out = video.with_name(f"{video.stem}_clip{idx}.mp4")
        _log(f"Auto-clip #{idx}: {s:.2f}s -> {e:.2f}s ({e - s:.1f}s) | {c.get('reason', '')}")
        def _cut_cmd(h: HardwareProfile, _s=s, _d=e - s, _o=clip_out):
            return [h.ffmpeg_bin, "-y", "-v", "error", "-ss", f"{_s:.3f}", "-i", str(video), "-t", f"{_d:.3f}", *_video_encode_args(h, crf=18), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(_o)]
        if _encode_with_fallback(_cut_cmd, hw) and clip_out.exists():
            out_paths.append(clip_out)
    return out_paths or [video]


def _visual_judge_and_refine(plan: DirectorPlan, props: dict[str, Any], props_file: Path, hw: HardwareProfile, fps: int = 30) -> None:
    if not _find_gemini_api_key():
        return
    visual_scenes = [s for s in plan.scenes if s.layout != "full"]
    if not visual_scenes:
        return
    is_wide = props.get("aspect") == "16:9"
    first_s, last_s = visual_scenes[0], visual_scenes[-1]
    sample_frames = sorted({
        max(1, int(round((first_s.start + min(0.8, (first_s.end - first_s.start) * 0.4)) * fps))),
        max(1, int(round((first_s.start + (first_s.end - first_s.start) * 0.78) * fps))),
        max(1, int(round((last_s.start + (last_s.end - last_s.start) * 0.45) * fps))),
        max(1, int(round((last_s.start + (last_s.end - last_s.start) * 0.85) * fps))),
    })
    tmp_dir = Path(tempfile.mkdtemp(prefix="nova_judge_"))
    try:
        imgs = []
        _log(f"Visual Judge capturing {len(sample_frames)} preview frame(s) ({props.get('aspect')})...")
        for i, fnum in enumerate(sample_frames):
            p = tmp_dir / f"f{i}.png"
            r = subprocess.run([hw.npx_bin, "remotion", "still", "src/index.ts", "ReelVideo", str(p), f"--frame={fnum}", f"--props={props_file}"], cwd=str(STUDIO_DIR), capture_output=True, text=True)
            if r.returncode == 0 and p.exists():
                imgs.append(p)
        if not imgs:
            return
        sheet = tmp_dir / "judge_sheet.jpg"
        if len(imgs) == 1:
            shutil.copy2(imgs[0], sheet)
        else:
            tw, th = (960, 540) if is_wide else (540, 960)
            cmd = [hw.ffmpeg_bin, "-y", "-v", "error"]
            for p in imgs:
                cmd += ["-i", str(p)]
            inputs = "".join(f"[{i}:v]scale={tw}:{th}[v{i}];" for i in range(len(imgs)))
            stack_in = "".join(f"[v{i}]" for i in range(len(imgs)))
            coords = [f"{'0' if i % 2 == 0 else 'w0'}_{'0' if i // 2 == 0 else 'h0'}" for i in range(len(imgs))]
            cmd += ["-filter_complex", f"{inputs}{stack_in}xstack=inputs={len(imgs)}:layout={'|'.join(coords)}", "-q:v", "4", str(sheet)]
            subprocess.run(cmd, check=True)
        raw = _vision_call(
            f'Review these {props.get("aspect")} studio video frames (face framing, no overlap, crisp Arabic/English, clear progressive roadmap/card glow). Return ONLY JSON: {{"score": 90, "face_y_shift": 0, "issues": []}}',
            sheet,
        )
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if not m:
            return
        verdict = json.loads(m.group(0))
        _log(f"Visual Judge score: {verdict.get('score', 90)}/100 | face_y_shift: {verdict.get('face_y_shift', 0)} | issues: {verdict.get('issues', [])}")
        shift = int(verdict.get("face_y_shift", 0))
        if abs(shift) >= 4:
            cur_y = float(props.get("faceAnchor", {}).get("y", 42.0))
            new_y = round(max(18.0, min(60.0, cur_y + shift)), 1)
            props["faceAnchor"]["y"] = new_y
            for sd in props.get("scenes", []):
                if isinstance(sd.get("faceAnchor"), dict):
                    sd["faceAnchor"]["y"] = round(max(18.0, min(60.0, float(sd["faceAnchor"].get("y", cur_y)) + shift)), 1)
            props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        _log(f"Visual Judge skipped: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------
def render_reel(
    video_path: str, language: str = "ar", whisper_model: str = "auto",
    style_note: str = "", brand_handle: str = "", aspect: str = "9:16",
    ambient_style: str = "auto", enhance_audio: bool = True, trim_silence: bool = True,
    enable_judge: bool = True, show_captions: bool = False, enable_sfx: bool = True,
    fps: int = 30, crf: int = 18, force_rebuild: bool = False, rerender_only: bool = False,
    plan_only: bool = False, auto_clip: bool = False, auto_clip_count: int = 1,
    assets: list[str] | None = None, enable_outro: bool = True,
) -> dict[str, Any]:
    if not (STUDIO_DIR / "node_modules/remotion").exists():
        return {"status": "error", "message": f"Remotion not installed in {STUDIO_DIR}"}

    hw = _detect_hardware()
    brand_cfg = _load_brand_config()
    resolved_handle = brand_handle.strip() or str(brand_cfg.get("handle", "")).strip()
    video = Path(video_path).expanduser().resolve()
    if not video.exists():
        return {"status": "error", "message": f"Video not found: {video}"}

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    props_file = STUDIO_DIR / "props.json"
    fps = 60 if int(fps) >= 50 else 30

    if rerender_only and props_file.exists() and (PUBLIC_DIR / "input.mp4").exists():
        props = json.loads(props_file.read_text(encoding="utf-8"))
        asp_tag = "_16x9" if props.get("aspect") == "16:9" else "_STUDIO"
        out_video = _next_output_path(video, suffix=asp_tag)
        _log(f"Re-rendering existing props.json ({props.get('aspect', '9:16')}) -> {out_video.name}...")
        subprocess.run(
            [hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo", str(out_video), f"--props={props_file}",
             f"--concurrency={hw.remotion_concurrency}", "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac"],
            cwd=str(STUDIO_DIR), check=True,
        )
        return {
            "status": "ok", "mode": "rerender_only", "aspect": props.get("aspect", "9:16"),
            "output_video": str(out_video),
            "duration_sec": round(int(props.get("durationInFrames", 300)) / max(1, int(props.get("fps", 30))), 2),
            "props_json": str(props_file),
        }

    resolved_model_early = hw.default_whisper_model if whisper_model in ("", "auto") else whisper_model
    if auto_clip:
        clips = _auto_clip_video(video, hw, language, resolved_model_early, count=max(1, int(auto_clip_count)))
        if len(clips) > 1 or clips[0] != video:
            results = [
                render_reel(
                    video_path=str(cp), language=language, whisper_model=whisper_model, style_note=style_note,
                    brand_handle=brand_handle, aspect=aspect, ambient_style=ambient_style,
                    enhance_audio=enhance_audio, trim_silence=trim_silence, enable_judge=enable_judge,
                    show_captions=show_captions, enable_sfx=enable_sfx, fps=fps, crf=crf,
                    force_rebuild=force_rebuild, rerender_only=False, plan_only=plan_only,
                    auto_clip=False, assets=assets, enable_outro=enable_outro,
                )
                for cp in clips
            ]
            return results[0] if len(results) == 1 else {"status": "ok", "mode": "auto_clip_batch", "clips": results}

    src_meta_raw = _probe_video_meta(video, hw.ffprobe_bin)
    resolved_aspect = ("16:9" if src_meta_raw["width"] > src_meta_raw["height"] else "9:16") if aspect == "auto" else ("16:9" if aspect == "16:9" else "9:16")
    out_w, out_h = (1920, 1080) if resolved_aspect == "16:9" else (1080, 1920)
    out_video = _next_output_path(video, suffix="_16x9_STUDIO" if resolved_aspect == "16:9" else "_STUDIO")

    _log(
        f"Hardware: {hw.os_name} | RAM_free={hw.ram_available_gb}GB | GPU={hw.gpu_name} | "
        f"Encoder={hw.video_encoder} | Whisper={hw.whisper_device}:{resolved_model_early} | Aspect={resolved_aspect} ({out_w}x{out_h})"
    )

    vid_hash = _fast_file_hash(video)
    proc_sig = _short_hash(f"t={trim_silence}|e={enhance_audio}|fps={fps}")
    staged_assets = _stage_assets(assets)
    assets_sig = _short_hash(",".join(staged_assets)) if staged_assets else "noassets"
    brand_sig = _short_hash(json.dumps(brand_cfg, sort_keys=True)) if brand_cfg else "nobrand"
    style_sig = _short_hash(f"v5.0|{resolved_aspect}|{ambient_style}|{brand_sig}|{assets_sig}|{style_note.strip()}")

    cache_dir = CACHE_ROOT / f"{vid_hash}_{proc_sig}"
    asr_cache_dir = CACHE_ROOT / f"{vid_hash}_asr_t{int(trim_silence)}"
    cache_dir.mkdir(parents=True, exist_ok=True)
    asr_cache_dir.mkdir(parents=True, exist_ok=True)
    _prune_old_caches(max_keep=8)

    cached_video, cached_meta, cached_face = cache_dir / "preprocessed.mp4", cache_dir / "meta.json", cache_dir / "face_anchor.json"
    cached_raw_words = asr_cache_dir / f"words_raw_{language}_{resolved_model_early}.json"
    cached_words = asr_cache_dir / f"words_proof_v5_{language}_{resolved_model_early}.json"
    cached_heard = asr_cache_dir / f"heard_v5_{language}_{resolved_model_early}.txt"
    cached_plan = cache_dir / f"plan_{language}_{resolved_model_early}_{style_sig}.json"

    if not force_rebuild and cached_video.exists() and cached_meta.exists():
        meta = json.loads(cached_meta.read_text(encoding="utf-8"))
        _log("Cache hit: preprocessed video.")
    else:
        _preprocess_video(video, cached_video, src_meta_raw, hw, target_fps=fps, enhance_audio=enhance_audio, trim_silence=trim_silence)
        meta = _probe_video_meta(cached_video, hw.ffprobe_bin)
        cached_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    shutil.copy2(cached_video, PUBLIC_DIR / "input.mp4")
    duration = float(meta["duration"])

    if not force_rebuild and cached_face.exists():
        face_anchor = json.loads(cached_face.read_text(encoding="utf-8"))
    else:
        face_anchor = _detect_face_anchor(cached_video, duration, hw)
        cached_face.write_text(json.dumps(face_anchor, indent=2), encoding="utf-8")

    heard_transcript = ""
    if not meta.get("has_audio", True):
        words: list[dict[str, Any]] = []
    else:
        if not force_rebuild and cached_raw_words.exists():
            raw_words = json.loads(cached_raw_words.read_text(encoding="utf-8"))
            _log(f"Cache hit: raw transcript ({len(raw_words)} words).")
        else:
            raw_words = _transcribe_words(cached_video, hw, language=language, model_name=resolved_model_early)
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

    if not force_rebuild and cached_plan.exists():
        plan = DirectorPlan.model_validate(json.loads(cached_plan.read_text(encoding="utf-8")))
        _log(f"Cache hit: director plan ({len(plan.scenes)} scenes, aspect={resolved_aspect}).")
    else:
        plan = _direct_bespoke_plan(
            words, duration, aspect=resolved_aspect, style_note=style_note,
            heard_transcript=heard_transcript, brand_cfg=brand_cfg,
            ambient_override=ambient_style, available_assets=staged_assets,
        )
        _attach_scene_face_anchors(cached_video, plan, face_anchor)
        _align_step_times_to_words(plan)
        cached_plan.write_text(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    _activate_studio_template(hw)
    sfx_file = "sfx.wav" if (enable_sfx and _build_sfx_track(plan, duration, PUBLIC_DIR / "sfx.wav")) else ""
    bgm_file = "bgm.mp3" if (PUBLIC_DIR / "bgm.mp3").exists() else ""

    video_frames = max(30, int(round(duration * fps)))
    outro_cfg = brand_cfg.get("outro") if (enable_outro and isinstance(brand_cfg.get("outro"), dict)) else {}
    outro_enabled = bool(outro_cfg.get("enabled") and (outro_cfg.get("headline") or resolved_handle))
    outro_frames = max(24, int(round(float(outro_cfg.get("durationSec", 1.6)) * fps))) if outro_enabled else 0

    props = {
        "videoFile": "input.mp4", "bgmFile": bgm_file, "sfxFile": sfx_file,
        "aspect": resolved_aspect, "width": out_w, "height": out_h,
        "ambientStyle": plan.ambient_style,
        "fps": fps, "brandHandle": resolved_handle,
        "outro": outro_cfg if outro_enabled else {"enabled": False},
        "videoDurationFrames": video_frames,
        "sourceWidth": int(meta["width"]), "sourceHeight": int(meta["height"]),
        "faceAnchor": face_anchor, "palette": plan.palette.model_dump(),
        "keywords": plan.keywords, "showCaptions": show_captions,
        "durationInFrames": video_frames + outro_frames,
        "words": words, "scenes": [s.model_dump() for s in plan.scenes],
    }
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    if plan_only:
        _print_plan_preview(heard_transcript, plan, resolved_aspect, props_file, video)
        return {
            "status": "plan_ready", "mode": "plan_only", "aspect": resolved_aspect,
            "ambient_style": plan.ambient_style, "props_json": str(props_file),
            "duration_sec": round(duration, 2), "scenes_count": len(plan.scenes),
            "layouts": [s.layout for s in plan.scenes],
            "templates": [s.template for s in plan.scenes if s.layout != "full"],
            "heard_transcript": heard_transcript,
        }

    if enable_judge:
        _visual_judge_and_refine(plan, props, props_file, hw, fps=fps)

    _log(f"Rendering {props['durationInFrames']} frames ({out_w}x{out_h} @ {fps}fps) -> {out_video.name}...")
    subprocess.run(
        [hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo", str(out_video), f"--props={props_file}",
         f"--concurrency={hw.remotion_concurrency}", "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac"],
        cwd=str(STUDIO_DIR), check=True,
    )
    return {
        "status": "ok", "aspect": resolved_aspect, "resolution": f"{out_w}x{out_h}",
        "output_video": str(out_video), "duration_sec": round((video_frames + outro_frames) / fps, 2),
        "fps": fps, "frames": props["durationInFrames"], "face_anchor": props["faceAnchor"],
        "scenes_count": len(plan.scenes), "layouts": [s.layout for s in plan.scenes],
        "templates": [s.template for s in plan.scenes if s.layout != "full"],
        "props_json": str(props_file),
    }


def _build_cli() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NovaShell Video Studio Engine v5.0")
    p.add_argument("video_path", nargs="?", default="")
    p.add_argument("--language", default="ar")
    p.add_argument("--whisper-model", default="auto")
    p.add_argument("--aspect", default="9:16", choices=["auto", "9:16", "16:9"])
    p.add_argument("--ambient", default="auto", choices=["auto", "grid", "dots", "orbs", "mesh"])
    p.add_argument("--style-note", default="")
    p.add_argument("--brand-handle", default="")
    p.add_argument("--fps", type=int, default=30, choices=[30, 60])
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--enhance-audio", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--trim-silence", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-judge", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--show-captions", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-sfx", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--outro", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--force-rebuild", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--rerender-only", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--plan-only", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--auto-clip", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--auto-clip-count", type=int, default=1)
    p.add_argument("--assets", nargs="*", default=[])
    p.add_argument("--probe-only", action="store_true")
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
            language=args.language, whisper_model=args.whisper_model,
            style_note=args.style_note, brand_handle=args.brand_handle,
            aspect=args.aspect, ambient_style=args.ambient,
            enhance_audio=args.enhance_audio, trim_silence=args.trim_silence,
            enable_judge=args.enable_judge, show_captions=args.show_captions,
            enable_sfx=args.enable_sfx, enable_outro=args.outro,
            fps=args.fps, crf=args.crf, force_rebuild=args.force_rebuild,
            rerender_only=args.rerender_only, plan_only=args.plan_only,
            auto_clip=args.auto_clip, auto_clip_count=args.auto_clip_count,
            assets=args.assets,
        )
        print(RESULT_MARKER + json.dumps(res, ensure_ascii=False), flush=True)
    except Exception as exc:
        print(RESULT_MARKER + json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), flush=True)
        sys.exit(1)
