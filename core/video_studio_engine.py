#!/usr/bin/env python3
"""
NovaShell Video Studio Engine v8.0 — Human-Editor Timeline Architecture
- Layer 1: Spatial Frame Analyzer (Vision pass: obstacles, safe zones, harmonious accents)
- Layer 2: Independent A-Roll Camera Track (wide / instant punch_in / slow_in / slow_out)
- Layer 3: Box-Free Visual Language (kinetic_stamp, lower_third_note) + 9 structured templates
- Layer 4: Word-Locked Event Timing (snaps triggers & roadmap steps to spoken Whisper words)
- Layer 5: Director Style Presets (--director-style auto|omar_maher|ali_abdaal|fireship|minimal)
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

from core.spatial_analyzer import analyze_frame_space
from core.take_cleaner import detect_bad_takes, apply_take_cuts
from core.packaging_engine import generate_publish_package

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
    "انت", "أنت", "انا", "أنا", "نحن", "احنا", "بقي", "بقى", "فعلا",
}

_ARCHETYPE_BUDGET = {
    "story_commentary": (0.14, 0.36),
    "framework_roadmap": (0.34, 0.58),
    "myth_vs_fact": (0.34, 0.56),
    "news_explainer": (0.30, 0.52),
    "data_breakdown": (0.38, 0.62),
    "technical_tutorial": (0.45, 0.72),
}

_DENSITY_OVERRIDE = {
    "minimal": (0.08, 0.25),
    "balanced": (0.28, 0.50),
    "rich": (0.48, 0.74),
}

_DIRECTOR_STYLE_GUIDE = {
    "omar_maher": (
        "أسلوب Omar Maher: هادئ وعميق، يعتمد على كاميرا نظيفة واسعة + شريط lower_third_note أنيق عند المصطلحات "
        "+ كارت side_card زجاجي مع roadmap_path مضيء فقط عند وجود خطوات/منهجية واضحة."
    ),
    "ali_abdaal": (
        "أسلوب Ali Abdaal: حيوي جداً، يستخدم punch_in cuts واضحة عند الإجابات الحاسمة مع kinetic_stamp خاطفة "
        "(1.5-2.4 ثانية بدون صندوق في center_lower) + lower_third_note للمفاهيم + كارت واحد مركز فقط للفكرة الكبرى."
    ),
    "fireship": (
        "أسلوب Fireship: سريع الإيقاع ومكثّف تقنياً، ضربات kinetic_stamp متتالية مع code_terminal وarchitecture_flow وcompare."
    ),
    "minimal": (
        "أسلوب Minimal Documentary: 80% كاميرا نظيفة بحركة punch_in/wide سينمائية، مع 2-3 ضربات kinetic_stamp أو lower_third_note فقط وبدون كروت ثقيلة."
    ),
}

_HEAVY_LAYOUTS = {"side_card", "split", "pip", "full_graphic"}
_LIGHT_LAYOUTS = {"stamp", "lower_third", "callout"}
_VALID_LAYOUTS = {"full", "stamp", "lower_third", "callout", "pip", "split", "full_graphic", "side_card"}
_VALID_TEMPLATES = {
    "none", "kinetic_stamp", "lower_third_note", "kinetic_callout", "compare",
    "status_focus", "steps_flow", "concept_grid", "code_terminal",
    "architecture_flow", "stat_hero", "image_showcase", "screen_spotlight", "roadmap_path",
}
_VALID_ZONES = {"top_left", "top_right", "bottom_left", "bottom_right", "left_mid", "right_mid", "center_lower"}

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


class CameraShotModel(BaseModel):
    start: float = 0.0
    end: float = 3.0
    mode: Literal["wide", "punch_in", "slow_in", "slow_out"] = "wide"


class EditorialBlueprint(BaseModel):
    archetype: Literal[
        "story_commentary", "framework_roadmap", "myth_vs_fact",
        "news_explainer", "data_breakdown", "technical_tutorial",
    ] = "story_commentary"
    director_style: Literal["omar_maher", "ali_abdaal", "fireship", "minimal"] = "ali_abdaal"
    pacing_style: str = "human_editorial"
    layout_grammar: Literal["anchor_left", "anchor_right", "floating_minimal", "mixed_studio", "alternating"] = "floating_minimal"
    card_enter: Literal["slide", "scale", "rise", "fade"] = "fade"
    ambient_style: Literal["grid", "dots", "orbs", "mesh"] = "orbs"
    color_mood: str = "warm studio amber & cyan"
    max_heavy_ratio: float = 0.36
    min_heavy_ratio: float = 0.14
    rationale: str = ""


class SceneModel(BaseModel):
    id: str = "s1"
    layout: Literal["full", "stamp", "lower_third", "callout", "pip", "split", "full_graphic", "side_card"] = "full"
    template: Literal[
        "none", "kinetic_stamp", "lower_third_note", "kinetic_callout", "compare",
        "status_focus", "steps_flow", "concept_grid", "code_terminal",
        "architecture_flow", "stat_hero", "image_showcase", "screen_spotlight", "roadmap_path",
    ] = "none"
    zone: Literal["top_left", "top_right", "bottom_left", "bottom_right", "left_mid", "right_mid", "center_lower"] | None = None
    camera: Literal["wide", "punch_in", "slow_in", "slow_out"] = "wide"
    trigger_phrase: str = ""
    card_side: Literal["auto", "left", "right"] = "auto"
    card_enter: Literal["slide", "scale", "rise", "fade"] = "fade"
    importance: int = 2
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
    focus_box: dict[str, float] | None = None
    cards: list[CardModel] = Field(default_factory=list)
    elements: list[str] = Field(default_factory=list)
    step_times: list[float] = Field(default_factory=list)
    footer_note: str = ""
    faceAnchor: dict[str, float] | None = None
    words: list[dict[str, Any]] = Field(default_factory=list)


class DirectorPlan(BaseModel):
    blueprint: EditorialBlueprint = Field(default_factory=EditorialBlueprint)
    spatial_map: dict[str, Any] = Field(default_factory=dict)
    palette: PaletteModel = Field(default_factory=PaletteModel)
    ambient_style: Literal["grid", "dots", "orbs", "mesh"] = "orbs"
    keywords: list[str] = Field(default_factory=list)
    camera_track: list[CameraShotModel] = Field(default_factory=list)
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
# Environment / Hardware / Brand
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
        m = re.search(r"MemAvailable:\s+(\d+)\s+kB", Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore"))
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
        return (parts[0] if parts else ""), (int(float(parts[1])) if len(parts) > 1 and parts[1].replace(".", "").isdigit() else 0)
    except Exception:
        return "", 0


def _probe_nvenc(ffmpeg_bin: str) -> bool:
    try:
        r = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=0.5:size=320x240:rate=30", "-c:v", "h264_nvenc", "-f", "null", "-"],
            capture_output=True, text=True, timeout=15,
        )
        return r.returncode == 0
    except Exception:
        return False


def _probe_ffmpeg_filter(ffmpeg_bin: str, filter_name: str) -> bool:
    try:
        r = subprocess.run([ffmpeg_bin, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=10)
        return bool(re.search(rf"\b{re.escape(filter_name)}\b", r.stdout))
    except Exception:
        return False


def _detect_hardware() -> HardwareProfile:
    ffmpeg_bin, ffprobe_bin, npx_bin = _which_bin("ffmpeg"), _which_bin("ffprobe"), _which_bin("npx")
    cpu_threads, ram_avail = max(1, os.cpu_count() or 4), _get_available_ram_gb()
    gpu_name, gpu_vram = _probe_gpu()
    cuda_devices = 0
    try:
        import ctranslate2
        cuda_devices = int(ctranslate2.get_cuda_device_count())
    except Exception:
        pass
    nvenc_ok = bool(gpu_name) and _probe_nvenc(ffmpeg_bin)
    has_zscale = _probe_ffmpeg_filter(ffmpeg_bin, "zscale") and _probe_ffmpeg_filter(ffmpeg_bin, "tonemap")
    use_cuda = cuda_devices > 0 and gpu_vram >= 3500
    default_whisper_model = "large-v3-turbo" if (use_cuda and gpu_vram >= 7500) else ("medium" if use_cuda else "small")
    concurrency = 2 if ram_avail < 4.5 else (min(3, max(2, cpu_threads // 2)) if ram_avail < 10.0 else (min(4, max(2, cpu_threads // 2)) if ram_avail < 14.0 else min(8, max(2, cpu_threads - 2))))
    return HardwareProfile(
        os_name=platform.system(), cpu_threads=cpu_threads, ram_available_gb=ram_avail,
        cuda_devices=cuda_devices, gpu_name=gpu_name or "CPU/iGPU", gpu_vram_mb=gpu_vram,
        nvenc_ok=nvenc_ok, ffmpeg_bin=ffmpeg_bin, ffprobe_bin=ffprobe_bin, npx_bin=npx_bin,
        whisper_device="cuda" if use_cuda else "cpu",
        whisper_compute="float16" if use_cuda else "int8",
        default_whisper_model=default_whisper_model,
        video_encoder="h264_nvenc" if nvenc_ok else "libx264",
        remotion_concurrency=concurrency, has_zscale=has_zscale,
    )


def _load_brand_config() -> dict[str, Any]:
    if not BRAND_FILE.exists():
        return {}
    try:
        d = json.loads(BRAND_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception as e:
        _log(f"Ignoring invalid brand.json: {e}")
        return {}


# ---------------------------------------------------------------------------
# Text & Gemini API Helpers
# ---------------------------------------------------------------------------
def _clean_mixed_phrase(text: str) -> str:
    text = re.sub(r"\bوالـ?\s*([A-Za-z0-9])", r"و \1", str(text or ""))
    text = re.sub(r"\bبالـ?\s*([A-Za-z0-9])", r"بـ \1", text)
    text = re.sub(r"\bفالـ?\s*([A-Za-z0-9])", r"فـ \1", text)
    text = re.sub(r"\bكالـ?\s*([A-Za-z0-9])", r"كـ \1", text)
    text = re.sub(r"\bالـ\s*([A-Za-z0-9])", r"\1", text)
    text = re.sub(r"\bال([A-Za-z])", r"\1", text)
    text = re.sub(r"\bللـ?\s*([A-Za-z])", r"لـ \1", text)
    text = re.sub(r"\b([A-Za-z]+)\b", lambda m: _TECH_CASE.get(m.group(1).lower(), m.group(1)), text)
    return re.sub(r"\s+", " ", text).strip()


def _safe_json_loads(raw: str) -> dict[str, Any]:
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", (raw or "").strip(), flags=re.I)
    m = re.search(r"\{.*\}", s, flags=re.S)
    if not m:
        return {}
    blob = m.group(0)
    for cand in (blob, re.sub(r",\s*([}\]])", r"\1", blob)):
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {}


def _tokenize_match(text: str) -> set[str]:
    clean = re.sub(r"[^\w\s\u0600-\u06FF]", " ", (text or "").lower())
    out = set()
    for t in clean.split():
        tn = re.sub(r"^[وفب]?(?:ال)?", "", t) if re.search(r"[\u0600-\u06FF]", t) else t
        if tn in _AR_STOPWORDS:
            continue
        if len(tn) >= 3 or (tn.isascii() and len(tn) >= 2):
            out.add(tn)
    return out


def _find_gemini_api_key() -> str:
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    for env_file in (_NOVA_HOME / ".env", Path.home() / "novashell/.env", Path.home() / ".env"):
        if env_file.exists():
            m = re.search(r"(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*[\"']?([^\s\"'#]+)", env_file.read_text(encoding="utf-8", errors="ignore"))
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
        models = [m for m in dict.fromkeys([preferred, "gemini-2.5-flash"]) if m]
        last_err: Exception | str = ""
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            gen_cfg: dict[str, Any] = {"temperature": temperature, "maxOutputTokens": 8192}
            if json_mode:
                gen_cfg["responseMimeType"] = "application/json"
            payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}], "generationConfig": gen_cfg}).encode("utf-8")
            for attempt in range(3):
                req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    cands = data.get("candidates") or []
                    if cands:
                        parts = cands[0].get("content", {}).get("parts", [])
                        out = "\n".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
                        if out:
                            return out, model
                except urllib.error.HTTPError as e:
                    last_err = f"HTTP {e.code} ({model})"
                    if e.code == 404:
                        break
                    if e.code in (429, 500, 503, 504):
                        time.sleep(2 * (attempt + 1))
                        continue
                    break
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    last_err = f"{model}: {e}"
                    time.sleep(2 * (attempt + 1))
        _log(f"Direct Gemini REST failed ({last_err}); trying core.llm fallback...")
    from core.llm import generate_text
    return generate_text(prompt, temperature=temperature, preferred_model=preferred)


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
    client = genai.Client(api_key=api_key)
    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=[types.Part.from_bytes(data=image_path.read_bytes(), mime_type=mime), prompt],
                config=types.GenerateContentConfig(temperature=0.1),
            )
            return (resp.text or "").strip()
        except Exception:
            if attempt == 2:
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
        subprocess.run([ffmpeg_bin, "-y", "-v", "error", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", str(mp3_path)], check=True)
        if mp3_path.stat().st_size > 14 * 1024 * 1024:
            return ""
        client = genai.Client(api_key=api_key)
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash"),
                    contents=[types.Part.from_bytes(data=mp3_path.read_bytes(), mime_type="audio/mpeg"), prompt],
                    config=types.GenerateContentConfig(temperature=0.05),
                )
                return (resp.text or "").strip()
            except Exception:
                if attempt == 2:
                    return ""
                time.sleep(2 * (attempt + 1))
        return ""
    finally:
        mp3_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Hashing / Caching / Video Probe & Preprocess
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
    dirs = sorted((d for d in CACHE_ROOT.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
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


def _probe_video_meta(video: Path, ffprobe_bin: str) -> dict[str, Any]:
    out = subprocess.check_output(
        [ffprobe_bin, "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,color_space,color_transfer,color_primaries:stream_tags=rotate:stream_side_data=rotation",
         "-of", "json", str(video)], text=True,
    )
    info = json.loads(out)
    v_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a_streams = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    if not v_streams:
        raise RuntimeError(f"No video stream found in {video}")
    st = v_streams[0]
    w, h = int(st["width"]), int(st["height"])
    rot = int(float(st.get("tags", {}).get("rotate", 0) or 0))
    for sd in st.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"]))
    if abs(rot) % 180 == 90:
        w, h = h, w
    is_hdr = str(st.get("color_transfer") or "").lower() in {"smpte2084", "arib-std-b67"} or str(st.get("color_primaries") or "").lower() == "bt2020"
    return {"duration": round(float(info["format"]["duration"]), 3), "width": w, "height": h, "is_hdr": is_hdr, "has_audio": bool(a_streams)}


def _video_encode_args(hw: HardwareProfile, crf: int = 18) -> list[str]:
    return ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", str(crf), "-b:v", "0"] if hw.video_encoder == "h264_nvenc" else ["-c:v", "libx264", "-preset", "fast", "-crf", str(crf)]


def _build_vf_chain(meta: dict[str, Any], target_fps: int, hw: HardwareProfile) -> str:
    parts = []
    if meta.get("is_hdr") and hw.has_zscale:
        parts.append("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv")
    if os.environ.get("STUDIO_COLOR_GRADE", "studio_v2").strip().lower() != "none":
        parts.append("colorbalance=rs=-0.04:gs=-0.01:bs=0.055,eq=contrast=1.04:saturation=0.93")
    return ",".join(parts + ["scale=trunc(iw/2)*2:trunc(ih/2)*2", f"fps={target_fps}", "format=yuv420p"])


def _encode_with_fallback(cmd_builder, hw: HardwareProfile) -> bool:
    if subprocess.run(cmd_builder(hw), capture_output=True, text=True).returncode == 0:
        return True
    if hw.video_encoder != "libx264":
        cpu_hw = HardwareProfile(**{**asdict(hw), "video_encoder": "libx264"})
        return subprocess.run(cmd_builder(cpu_hw), capture_output=True, text=True).returncode == 0
    return False


def _preprocess_video(src: Path, dst: Path, meta: dict[str, Any], hw: HardwareProfile, target_fps: int = 30, enhance_audio: bool = True, trim_silence: bool = True) -> None:
    af_master = "highpass=f=80,afftdn=nf=-25,acompressor=threshold=-18dB:ratio=2.5:attack=15:release=180,loudnorm=I=-14:TP=-1.5:LRA=11"
    vf = _build_vf_chain(meta, target_fps, hw)
    has_audio, duration = bool(meta.get("has_audio", True)), float(meta["duration"])
    tmp_dst = dst.with_name(f"{dst.stem}_tmp.mp4")

    if trim_silence and has_audio:
        probe = subprocess.run([hw.ffmpeg_bin, "-i", str(src), "-af", "silencedetect=noise=-34dB:d=0.65", "-f", "null", "-"], capture_output=True, text=True)
        starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", probe.stderr)]
        ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", probe.stderr)]
        silences = [(max(0.0, s + 0.14), min(duration, (ends[i] if i < len(ends) else duration) - 0.14)) for i, s in enumerate(starts) if (ends[i] if i < len(ends) else duration) - s >= 0.65]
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
                    seg_out, pre = seg_dir / f"seg_{i:04d}.mp4", max(0.0, s - 1.5)
                    def _cmd(h: HardwareProfile, _seg=seg_out, _pre=pre, _post=s - pre, _d=e - s):
                        return [h.ffmpeg_bin, "-y", "-v", "error", "-ss", f"{_pre:.3f}", "-i", str(src), "-ss", f"{_post:.3f}", "-t", f"{_d:.3f}",
                                "-vf", vf, "-af", "aresample=async=1:first_pts=0", *_video_encode_args(h, 18), "-g", str(target_fps),
                                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", str(_seg)]
                    if not _encode_with_fallback(_cmd, hw) or not seg_out.exists():
                        raise RuntimeError(f"Segment {i} failed")
                    seg_files.append(seg_out)
                lf = seg_dir / "concat.txt"
                lf.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
                cc = [hw.ffmpeg_bin, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lf), "-c:v", "copy"] + (["-af", af_master, "-c:a", "aac", "-b:a", "192k"] if enhance_audio else ["-c:a", "copy"]) + ["-movflags", "+faststart", str(tmp_dst)]
                if subprocess.run(cc, capture_output=True, text=True).returncode == 0 and tmp_dst.exists():
                    shutil.move(str(tmp_dst), str(dst))
                    return
            except Exception as e:
                _log(f"Silence trimming skipped ({e}).")
            finally:
                shutil.rmtree(seg_dir, ignore_errors=True)
                tmp_dst.unlink(missing_ok=True)

    _log(f"Preprocessing clip via {hw.video_encoder}...")
    def _single(h: HardwareProfile):
        c = [h.ffmpeg_bin, "-y", "-v", "error", "-i", str(src), "-vf", vf] + _video_encode_args(h, 18) + ["-g", str(target_fps), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        if has_audio:
            c += (["-af", af_master] if enhance_audio else []) + ["-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k"]
        else:
            c += ["-an"]
        return c + ["-movflags", "+faststart", str(tmp_dst)]
    if _encode_with_fallback(_single, hw) and tmp_dst.exists():
        shutil.move(str(tmp_dst), str(dst))
    elif src.resolve() != dst.resolve():
        shutil.copy2(src, dst)


# ---------------------------------------------------------------------------
# Face Tracking
# ---------------------------------------------------------------------------
def _sample_faces_at_times(video: Path, timestamps: list[float]) -> tuple[list[tuple[float, float]], str]:
    try:
        import cv2
    except Exception:
        return [], ""
    cap = cv2.VideoCapture(str(video))
    pts, engine, mp_det, haar = [], "OpenCV-Haar", None, None
    try:
        try:
            import mediapipe as mp
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_detection"):
                mp_det = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=0.45)
                engine = "MediaPipe"
        except Exception:
            mp_det = None
        if mp_det is None:
            xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
            if xml.exists():
                haar = cv2.CascadeClassifier(str(xml))
        for t in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000.0)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            ih, iw = frame.shape[:2]
            if mp_det is not None:
                res = mp_det.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                if res.detections:
                    bb = max(res.detections, key=lambda d: d.location_data.relative_bounding_box.width * d.location_data.relative_bounding_box.height).location_data.relative_bounding_box
                    pts.append(((bb.xmin + bb.width * 0.5) * 100.0, (bb.ymin + bb.height * 0.38) * 100.0))
            elif haar is not None:
                faces = haar.detectMultiScale(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
                if len(faces) > 0:
                    fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                    pts.append((((fx + fw * 0.5) / max(1, iw)) * 100.0, ((fy + fh * 0.38) / max(1, ih)) * 100.0))
    finally:
        if mp_det is not None:
            mp_det.close()
        cap.release()
    return pts, engine


def _detect_face_anchor(video: Path, duration: float) -> dict[str, float]:
    pts, engine = _sample_faces_at_times(video, [max(0.2, min(max(0.2, duration - 0.2), duration * r)) for r in (0.15, 0.30, 0.50, 0.70, 0.85)])
    if pts:
        x, y = max(18.0, min(82.0, statistics.median(p[0] for p in pts))), max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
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
            x, y = max(18.0, min(82.0, statistics.median(p[0] for p in pts))), max(18.0, min(60.0, statistics.median(p[1] for p in pts)))
            sc.faceAnchor = {"x": round(0.75 * x + 0.25 * fallback["x"], 1), "y": round(0.75 * y + 0.25 * fallback["y"], 1)}
            tracked += 1
        else:
            sc.faceAnchor = dict(fallback)
    if tracked:
        _log(f"Dynamic per-scene face tracking attached to {tracked}/{len(plan.scenes)} scene(s).")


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
            subprocess.run([hw.ffmpeg_bin, "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", "-f", "wav", str(wav_path)], check=True)
            with wave.open(str(wav_path), "rb") as wf:
                audio_np = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            segs, _ = model.transcribe(audio_np, language=language or None, word_timestamps=True, vad_filter=True, beam_size=5, initial_prompt=BILINGUAL_WHISPER_PROMPT if (language or "ar").startswith("ar") else None)
            return [{"word": w.word.strip(), "start": round(float(w.start), 2), "end": round(float(w.end), 2)} for seg in segs for w in (seg.words or []) if w.word.strip()]
        finally:
            wav_path.unlink(missing_ok=True)

    try:
        return _run(hw.whisper_device, hw.whisper_compute, resolved_model)
    except Exception as e:
        if hw.whisper_device == "cuda":
            _log(f"CUDA Whisper failed ({e}); retrying CPU small...")
            return _run("cpu", "int8", "small")
        raise


def _proofread_words(words: list[dict[str, Any]], duration: float, video_path: Path | None, hw: HardwareProfile) -> tuple[list[dict[str, Any]], str]:
    if not words:
        return words, ""
    raw_sentence = " ".join(w["word"] for w in words)
    prompt = f"""أنت مدقق لغوي محترف للعامية المصرية والمصطلحات التقنية.
استمع للصوت المرفق أولاً قبل الاعتماد على تهجئة Whisper، وصحّح أي تشويه في العامية المصرية (مثل "وياتور" -> "ويطور"، "باهدة" -> "بايظة"، "بتكبرك" -> "بتجبرك").

التفريغ المبدئي للتوقيت:
{json.dumps(words, ensure_ascii=False)}

النص المبدئي: "{raw_sentence}"

أخرج JSON Object واحد فقط:
{{
  "heard_transcript": "النص الصحيح لما تسمعه فعلاً، مع المصطلحات الإنجليزية بحروف إنجليزية بدون ال/الـ قبلها.",
  "words": [نفس العناصر مع تصحيح حقل word وحفظ start/end]
}}"""
    raw = _audio_call("استمع جيداً للتسجيل الصوتي المرفق من بدايته حتى نهايته ونفّذ التعليمات:\n\n" + prompt, video_path, hw.ffmpeg_bin) if video_path else ""
    if raw:
        _log("Audio-first Arabic/English proofreading complete.")
    else:
        try:
            raw, _ = _llm_text_call(prompt, temperature=0.05, json_mode=True)
        except Exception:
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
            pass
    if not isinstance(fixed, list) or not fixed:
        return words, heard_text or raw_sentence
    try:
        pairs = list(zip(words, fixed)) if len(fixed) == len(words) else [(it, it) for it in fixed if isinstance(it, dict) and "start" in it and "end" in it]
        if not pairs:
            return words, heard_text or raw_sentence
        expanded: list[dict[str, Any]] = []
        for orig, item in pairs:
            txt_w = _clean_mixed_phrase(str(item.get("word", "")))
            if not txt_w:
                continue
            parts = txt_w.split()
            s, e = max(0.0, min(duration, float(orig["start"]))), max(0.08, min(duration, float(orig["end"])))
            e = max(s + 0.08, e)
            step = (e - s) / len(parts)
            for idx, part in enumerate(parts):
                expanded.append({"word": part, "start": round(s + idx * step, 2), "end": round(s + (idx + 1) * step, 2)})
        return (expanded, heard_text or " ".join(w["word"] for w in expanded)) if len(expanded) >= max(3, int(len(words) * 0.7)) else (words, heard_text or raw_sentence)
    except Exception:
        return words, heard_text or raw_sentence


# ---------------------------------------------------------------------------
# PASS 1: Spatial-Aware Editorial Blueprint
# ---------------------------------------------------------------------------
def _heuristic_blueprint(transcript: str, aspect: str, density: str, director_style: str, spatial_map: dict[str, Any]) -> EditorialBlueprint:
    low = transcript.lower()
    if any(k in low for k in ("docker", "kubectl", "terraform", "ssh ", "systemctl", "npm ", "git ", "container", "microservices", "kubernetes", "virtualization", "aws", "cloud")):
        arch, dstyle, enter, amb = "technical_tutorial", "fireship", "slide", "grid"
    elif any(k in low for k in ("الفرق بين", "فرق ما بين", "مقابل", " vs ", "عكس", "غلط إنك", "virtual machine")):
        arch, dstyle, enter, amb = "myth_vs_fact", "ali_abdaal", "scale", "dots"
    elif any(k in low for k in ("مراحل", "خطوات", "أول حاجة", "تاني حاجة")):
        arch, dstyle, enter, amb = "framework_roadmap", "omar_maher", "slide", "mesh"
    else:
        arch, dstyle, enter, amb = "story_commentary", "ali_abdaal", "fade", "orbs"
    if director_style in _DIRECTOR_STYLE_GUIDE:
        dstyle = director_style
    lo, hi = _DENSITY_OVERRIDE.get(density, _ARCHETYPE_BUDGET[arch])
    best_side = spatial_map.get("best_side_card", "right")
    grammar = "anchor_right" if best_side == "right" else "anchor_left"
    return EditorialBlueprint(
        archetype=arch, director_style=dstyle, pacing_style=f"{dstyle}_{arch}",  # type: ignore[arg-type]
        layout_grammar=grammar, card_enter=enter, ambient_style=amb,  # type: ignore[arg-type]
        min_heavy_ratio=lo, max_heavy_ratio=hi,
    )


def _analyze_editorial_blueprint(
    transcript: str, duration: float, aspect: str, density: str,
    ambient_override: str, director_style: str, spatial_map: dict[str, Any],
) -> EditorialBlueprint:
    if not transcript.strip():
        return _heuristic_blueprint("", aspect, density, director_style, spatial_map)
    style_hint = f"المستخدم طلب أسلوب `{director_style}`: {_DIRECTOR_STYLE_GUIDE[director_style]}" if director_style in _DIRECTOR_STYLE_GUIDE else "اختر أنسب `director_style` من (`omar_maher` | `ali_abdaal` | `fireship` | `minimal`) حسب إيقاع الفيديو."
    prompt = f"""أنت Senior Film Editor تقرر أسلوب مونتاج بشري مخصص لهذا الفيديو بالتحديد.
المقاس: {aspect} | المدة: {duration:.1f} ثانية.
تحليل الكادر الفعلي من العين البصرية:
{json.dumps(spatial_map, ensure_ascii=False)}

توجيه الأسلوب: {style_hint}
النص المنطوق:
"{transcript[:5000]}"

أخرج JSON Object واحد فقط:
{{
  "archetype": "story_commentary|framework_roadmap|myth_vs_fact|news_explainer|data_breakdown|technical_tutorial",
  "director_style": "omar_maher|ali_abdaal|fireship|minimal",
  "pacing_style": "وصف قصير",
  "layout_grammar": "anchor_right|anchor_left|floating_minimal|mixed_studio|alternating",
  "card_enter": "fade|rise|slide|scale",
  "ambient_style": "orbs|mesh|dots|grid",
  "color_mood": "متناسق مع ألوان الكادر الحقيقية",
  "rationale": "جملة قصيرة توضح خطة المونتاج البشري لهذا الفيديو"
}}"""
    try:
        d: dict[str, Any] = {}
        model_used = "gemini-2.5-flash"
        for bp_try in range(2):
            raw, model_used = _llm_text_call(prompt, temperature=0.25 if bp_try == 0 else 0.05, json_mode=True)
            d = _safe_json_loads(raw)
            if d:
                break
        if not d:
            raise ValueError("Invalid blueprint JSON")
        arch = str(d.get("archetype", "story_commentary"))
        if arch not in _ARCHETYPE_BUDGET:
            arch = "story_commentary"
        dstyle = director_style if director_style in _DIRECTOR_STYLE_GUIDE else str(d.get("director_style", "ali_abdaal"))
        if dstyle not in _DIRECTOR_STYLE_GUIDE:
            dstyle = "ali_abdaal"
        grammar = str(d.get("layout_grammar", "floating_minimal"))
        if grammar not in {"anchor_left", "anchor_right", "floating_minimal", "mixed_studio", "alternating"}:
            grammar = "anchor_right" if spatial_map.get("best_side_card") == "right" else "anchor_left"
        enter = str(d.get("card_enter", "fade"))
        if enter not in {"slide", "scale", "rise", "fade"}:
            enter = "fade"
        amb = ambient_override if ambient_override in {"grid", "dots", "orbs", "mesh"} else str(d.get("ambient_style", "orbs"))
        if amb not in {"grid", "dots", "orbs", "mesh"}:
            amb = "orbs"
        lo, hi = _DENSITY_OVERRIDE.get(density, _ARCHETYPE_BUDGET[arch])
        if dstyle == "minimal":
            lo, hi = 0.0, 0.16
        bp = EditorialBlueprint(
            archetype=arch, director_style=dstyle,  # type: ignore[arg-type]
            pacing_style=str(d.get("pacing_style", f"{dstyle}_editorial"))[:40],
            layout_grammar=grammar, card_enter=enter, ambient_style=amb,  # type: ignore[arg-type]
            color_mood=str(d.get("color_mood", spatial_map.get("lighting_mood", "warm studio")))[:90],
            min_heavy_ratio=lo, max_heavy_ratio=hi,
            rationale=str(d.get("rationale", ""))[:180],
        )
        _log(f"Editorial Blueprint ({model_used}): style={bp.director_style} | archetype={bp.archetype} | grammar={bp.layout_grammar} | heavy_budget={int(lo*100)}-{int(hi*100)}%")
        if bp.rationale:
            _log(f"  Rationale: {bp.rationale}")
        return bp
    except Exception as e:
        _log(f"Blueprint fallback ({e})")
        return _heuristic_blueprint(transcript, aspect, density, director_style, spatial_map)


# ---------------------------------------------------------------------------
# PASS 2: Word-Locked Timeline + Spatial Safety + Independent Camera Track
# ---------------------------------------------------------------------------
def _word_count(s: str) -> int:
    return len([x for x in (s or "").strip().split() if x])


def _find_phrase_time(phrase: str, all_words: list[dict[str, Any]], approx_start: float, window: float = 4.5) -> float | None:
    keys = _tokenize_match(phrase)
    if not keys or not all_words:
        return None
    best_score, best_t = 0, None
    for i, w in enumerate(all_words):
        wt = float(w.get("start", 0.0))
        if abs(wt - approx_start) > window:
            continue
        # Check 1-to-3 word sliding span starting at i
        span_text = " ".join(str(all_words[j].get("word", "")) for j in range(i, min(len(all_words), i + 3)))
        overlap = len(keys & _tokenize_match(span_text))
        if overlap > best_score:
            best_score, best_t = overlap, wt
    return round(best_t, 2) if best_t is not None else None


def _snap_events_to_words(scenes: list[SceneModel], all_words: list[dict[str, Any]], duration: float) -> int:
    """Locks each graphic event (shifting both start & end into clean A-roll) to the exact spoken cue."""
    snapped = 0
    for i in range(1, len(scenes)):
        sc = scenes[i]
        if sc.layout == "full":
            continue
        query = sc.title if sc.layout == "stamp" else (sc.trigger_phrase or sc.title)
        hit = _find_phrase_time(query, all_words, sc.start, window=6.0)
        if hit is None and sc.trigger_phrase and query != sc.trigger_phrase:
            hit = _find_phrase_time(sc.trigger_phrase, all_words, sc.start, window=6.0)
        if hit is None:
            continue
        prev = scenes[i - 1]
        nxt = scenes[i + 1] if i + 1 < len(scenes) else None
        dur_s = max(1.4, sc.end - sc.start)
        min_start = prev.start + (1.2 if prev.layout == "stamp" else 1.5)
        target = round(max(min_start, hit - 0.06), 2)

        # If stamp/lower_third needs to slide later into adjacent clean 'full' room, shift both start & end
        if sc.layout in ("stamp", "lower_third", "callout") and nxt and nxt.layout == "full":
            max_end = nxt.end - 0.8
            new_end = round(min(max_end, target + dur_s), 2)
            if new_end - target >= 1.2 and abs(target - sc.start) >= 0.12:
                prev.end = target
                sc.start = target
                sc.end = new_end
                nxt.start = new_end
                snapped += 1
                continue

        max_start = sc.end - (1.3 if sc.layout == "stamp" else 2.2)
        target = round(max(min_start, min(max_start, target)), 2)
        if abs(target - sc.start) >= 0.12 and target < sc.end - 1.0:
            prev.end = target
            sc.start = target
            snapped += 1
    return snapped


def _pick_safe_zone(requested: str | None, layout: str, spatial_map: dict[str, Any]) -> str:
    blocked_high = {
        str(o.get("zone", "")).lower()
        for o in (spatial_map.get("obstacles") or [])
        if isinstance(o, dict) and str(o.get("severity", "")).lower() == "high"
    }
    safe_list = [z for z in (spatial_map.get("safe_callout_zones") or []) if z in _VALID_ZONES and z not in blocked_high]
    if not safe_list:
        safe_list = [z for z in ("bottom_right", "top_right", "top_left") if z not in blocked_high] or ["center_lower"]

    if layout == "stamp":
        # Kinetic stamps read cinematically in center_lower (over chest/scrim, away from cluttered shelves)
        return "center_lower"

    if layout == "lower_third":
        bottom_safe = [z for z in safe_list if z.startswith("bottom_")]
        if requested in bottom_safe:
            return requested
        return bottom_safe[0] if bottom_safe else safe_list[0]

    # Callout pill
    if requested in _VALID_ZONES and requested not in blocked_high and requested != "center_lower":
        return requested
    return safe_list[0]


def _build_camera_track(scenes: list[SceneModel], all_words: list[dict[str, Any]], duration: float, bp: EditorialBlueprint) -> list[CameraShotModel]:
    """Builds Track 1 (A-Roll Camera Choreography) with crisp human-editor punch_in / wide cuts."""
    shots: list[CameraShotModel] = []
    for i, sc in enumerate(scenes):
        if sc.layout in _HEAVY_LAYOUTS:
            shots.append(CameraShotModel(start=sc.start, end=sc.end, mode="wide"))
            continue

        seg_dur = sc.end - sc.start
        if sc.layout == "stamp":
            shots.append(CameraShotModel(start=sc.start, end=sc.end, mode="punch_in"))
            continue

        # Long clean A-roll (> 6.5s): inject a natural human jump-cut punch_in at a real speech pause!
        if seg_dur >= 6.5 and bp.director_style in ("ali_abdaal", "omar_maher", "fireship", "minimal"):
            mid_lo, mid_hi = sc.start + 2.6, sc.end - 2.4
            cut_t = round((sc.start + sc.end) * 0.5, 2)
            # Find biggest inter-word pause near midpoint for a seamless editorial cut
            best_gap, best_cut = -1.0, cut_t
            for wi in range(len(all_words) - 1):
                w1, w2 = all_words[wi], all_words[wi + 1]
                t_cut = float(w2["start"])
                if mid_lo <= t_cut <= mid_hi:
                    gap = float(w2["start"]) - float(w1["end"])
                    if gap > best_gap:
                        best_gap, best_cut = gap, round(t_cut, 2)
            first_mode = sc.camera if sc.camera in ("wide", "punch_in") else ("wide" if i % 2 == 0 else "punch_in")
            second_mode = "punch_in" if first_mode == "wide" else "wide"
            shots.append(CameraShotModel(start=sc.start, end=best_cut, mode=first_mode))  # type: ignore[arg-type]
            shots.append(CameraShotModel(start=best_cut, end=sc.end, mode=second_mode))  # type: ignore[arg-type]
        else:
            mode = sc.camera
            if mode == "wide" and sc.layout == "full" and i > 0 and shots and shots[-1].mode == "wide" and seg_dur >= 3.2:
                mode = "slow_in"
            shots.append(CameraShotModel(start=sc.start, end=sc.end, mode=mode))

    # Merge tiny duplicate consecutive modes & ensure exact [0, duration] coverage
    merged: list[CameraShotModel] = []
    for sh in shots:
        if sh.end <= sh.start + 0.2:
            continue
        if merged and merged[-1].mode == sh.mode:
            merged[-1].end = sh.end
        else:
            merged.append(sh)
    if merged:
        merged[0].start = 0.0
        merged[-1].end = round(duration, 2)
    return merged


def _enforce_v7_intelligence(
    scenes: list[SceneModel], all_words: list[dict[str, Any]], duration: float,
    aspect: str, bp: EditorialBlueprint, spatial_map: dict[str, Any],
) -> list[SceneModel]:
    best_side = spatial_map.get("best_side_card", "right")
    if best_side not in ("left", "right"):
        best_side = "right"

    # 1) Copy & template hygiene + strict structural gate for heavy cards
    for sc in scenes:
        spoken_toks = _tokenize_match(" ".join(str(w.get("word", "")) for w in sc.words))

        if sc.layout == "full":
            sc.template = "none"; sc.cards = []; sc.elements = []; sc.footer_note = ""; sc.progress_badge = ""; sc.step_times = []
            continue

        # Structural gate: forbid heavy card if it lacks real multi-item structure
        if sc.layout in _HEAVY_LAYOUTS:
            has_real_structure = (
                (sc.template == "roadmap_path" and len(sc.cards) >= 2)
                or (sc.template == "compare" and len(sc.cards) >= 2)
                or (sc.template == "code_terminal" and len(sc.code_lines) >= 1)
                or (sc.template == "architecture_flow" and len(sc.cards) >= 2)
                or (sc.template == "stat_hero" and bool(sc.stat_value))
                or (sc.template == "image_showcase" and bool(sc.image))
                or (sc.template in ("steps_flow", "concept_grid") and len(sc.cards) >= 2)
                or (sc.template == "status_focus" and bool(sc.gauge_label))
            )
            if not has_real_structure:
                sc.layout = "lower_third"
                sc.template = "lower_third_note"

        if sc.footer_note:
            ft_toks = _tokenize_match(sc.footer_note)
            overlap = (len(ft_toks & spoken_toks) / max(1, len(ft_toks))) if ft_toks else 0.0
            if _word_count(sc.footer_note) > 6 or (len(ft_toks) >= 4 and overlap >= 0.72):
                sc.footer_note = ""

        if _word_count(sc.title) > 5:
            sc.title = " ".join(sc.title.split()[:5])

        if sc.layout == "stamp":
            sc.template = "kinetic_stamp"
            sc.cards = []; sc.elements = []; sc.footer_note = ""; sc.code_lines = []; sc.progress_badge = ""; sc.subtitle = ""
            if _word_count(sc.title) > 3:
                sc.title = " ".join(sc.title.split()[:3])
        elif sc.layout == "lower_third":
            sc.template = "lower_third_note"
            sc.cards = []; sc.elements = []; sc.footer_note = ""; sc.code_lines = []; sc.progress_badge = ""
            if _word_count(sc.title) > 4:
                sc.title = " ".join(sc.title.split()[:4])
            if _word_count(sc.subtitle) > 6:
                sc.subtitle = " ".join(sc.subtitle.split()[:6])
        elif sc.layout == "callout":
            sc.template = "kinetic_callout"
            sc.cards = []; sc.elements = []; sc.footer_note = ""; sc.code_lines = []
            if _word_count(sc.title) > 4:
                sc.title = " ".join(sc.title.split()[:4])

    # 2) Clamp stamp (<= 2.6s) & lower_third/callout (<= 4.8s) so they hit sharply and exit cleanly!
    expanded: list[SceneModel] = []
    for sc in scenes:
        dur_s = sc.end - sc.start
        if sc.layout == "stamp" and dur_s > 2.8:
            cut_t = round(sc.start + 2.2, 2)
            tail = sc.model_copy(deep=True)
            tail.start, tail.end = cut_t, sc.end
            tail.layout, tail.template, tail.title, tail.subtitle, tail.camera = "full", "none", "", "", "wide"
            sc.end = cut_t
            expanded.extend([sc, tail])
        elif sc.layout in ("lower_third", "callout") and dur_s > 5.0:
            cut_t = round(sc.start + 4.2, 2)
            tail = sc.model_copy(deep=True)
            tail.start, tail.end = cut_t, sc.end
            tail.layout, tail.template, tail.title, tail.subtitle, tail.camera = "full", "none", "", "", "wide"
            sc.end = cut_t
            expanded.extend([sc, tail])
        else:
            expanded.append(sc)
    scenes = expanded

    # 3) Enforce heavy-card ratio budget
    if duration >= 18.0:
        budget_sec = duration * bp.max_heavy_ratio
        protected = {"roadmap_path", "code_terminal", "image_showcase", "stat_hero"}
        while sum(max(0.0, s.end - s.start) for s in scenes if s.layout in _HEAVY_LAYOUTS) > budget_sec + 1.2:
            cands = [(i, s) for i, s in enumerate(scenes) if s.layout in _HEAVY_LAYOUTS]
            if len(cands) <= (0 if bp.director_style == "minimal" else 1):
                break
            cands.sort(key=lambda p: (1 if p[1].template in protected else 0, p[1].importance, -(p[1].end - p[1].start)))
            idx, v = cands[0]
            if v.importance >= 3 and v.title:
                v.layout, v.template = "lower_third", "lower_third_note"
                v.title = " ".join(v.title.split()[:4])
                v.subtitle = " ".join((v.footer_note or v.subtitle or "").split()[:5])
                v.cards = []; v.elements = []; v.footer_note = ""; v.code_lines = []; v.step_times = []
            else:
                v.layout, v.template, v.title, v.subtitle = "full", "none", "", ""
                v.cards = []; v.elements = []; v.footer_note = ""; v.step_times = []

    # 4) Spatial Safety Enforcement: lock side_card & zones using Eye-of-the-Editor map!
    for i, sc in enumerate(scenes):
        sc.card_enter = bp.card_enter
        if sc.layout in _LIGHT_LAYOUTS:
            sc.zone = _pick_safe_zone(sc.zone, sc.layout, spatial_map)  # type: ignore[assignment]
        elif sc.layout == "side_card":
            if bp.layout_grammar == "alternating":
                sc.card_side = "right" if i % 2 == 0 else "left"
            else:
                sc.card_side = best_side  # type: ignore[assignment]

    # 5) Snap graphic starts to exact spoken words
    snapped = _snap_events_to_words(scenes, all_words, duration)
    if snapped:
        _log(f"Word-Locked Timing snapped {snapped} graphic event(s) to exact spoken cues.")

    # 6) Enforce readable minimum duration for stamps (>=1.5s) and lower_thirds (>=2.2s)
    for i, sc in enumerate(scenes):
        min_d = 1.55 if sc.layout == "stamp" else (2.2 if sc.layout in ("lower_third", "callout") else 0.0)
        if min_d <= 0 or (sc.end - sc.start) >= min_d:
            continue
        need = min_d - (sc.end - sc.start)
        nxt = scenes[i + 1] if i + 1 < len(scenes) else None
        if nxt and nxt.layout == "full" and (nxt.end - nxt.start) > need + 0.7:
            sc.end = round(sc.end + need, 2)
            nxt.start = sc.end
        elif i > 0 and scenes[i - 1].layout == "full" and (scenes[i - 1].end - scenes[i - 1].start) > need + 0.7:
            sc.start = round(sc.start - need, 2)
            scenes[i - 1].end = sc.start

    # Re-index & re-slice words
    for i, sc in enumerate(scenes):
        sc.id = f"s{i + 1}"
        sc.words = [w for w in all_words if float(w["start"]) >= sc.start - 0.1 and float(w["start"]) < sc.end + 0.05]
    return scenes


def _align_step_times_to_words(plan: DirectorPlan) -> None:
    sync_templates = {"roadmap_path", "steps_flow", "architecture_flow", "code_terminal"}
    synced = 0
    for sc in plan.scenes:
        if sc.layout in ("full", "stamp", "lower_third", "callout") or sc.template not in sync_templates:
            sc.step_times = []
            continue
        items_text = sc.code_lines[:7] if sc.template == "code_terminal" else ([f"{c.title} {c.subtitle} {c.badge}" for c in sc.cards[:6]] if sc.cards else sc.elements[:6])
        n = len(items_text)
        if n < 2:
            continue
        dur_s, scene_words = max(1.0, sc.end - sc.start), sc.words or []
        raw_hits: list[float | None] = []
        last_wi = 0
        for txt in items_text:
            keys, hit = _tokenize_match(txt), None
            if keys and scene_words:
                for wi in range(last_wi, len(scene_words)):
                    if keys & _tokenize_match(str(scene_words[wi].get("word", ""))):
                        hit = round(max(0.0, min(dur_s - 0.35, float(scene_words[wi]["start"]) - sc.start)), 2)
                        last_wi = wi + 1
                        break
            raw_hits.append(hit)
        aligned: list[float] = []
        span = max(0.8, dur_s * 0.74)
        for i in range(n):
            cand = raw_hits[i] if raw_hits[i] is not None else (0.0 if i == 0 else (i / n) * span)
            cand = min(cand, 0.45) if i == 0 else max(aligned[-1] + 0.35, min(dur_s - 0.25, cand))
            aligned.append(round(cand, 2))
        sc.step_times = aligned
        if any(h is not None for h in raw_hits):
            synced += 1
    if synced:
        _log(f"Word-synced progressive step timing aligned on {synced} scene(s).")


def _sanitize_tone(val: Any) -> str:
    s = str(val or "accent").strip().lower()
    return s if s in {"positive", "negative", "warning", "accent", "neutral"} else "accent"


def _direct_bespoke_plan(
    words: list[dict[str, Any]], duration: float, aspect: str,
    bp: EditorialBlueprint, spatial_map: dict[str, Any], style_note: str,
    heard_transcript: str, brand_cfg: dict[str, Any], available_assets: list[str] | None = None,
) -> DirectorPlan:
    transcript_timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    source_truth = heard_transcript.strip() or " ".join(w["word"] for w in words)
    assets_list = available_assets or []
    assets_prompt = f"\n   - `image_showcase`: فقط من القائمة المتاحة: {json.dumps(assets_list, ensure_ascii=False)}." if assets_list else ""
    accents = spatial_map.get("suggested_accents") or ["#f59e0b", "#38bdf8"]

    prompt = f"""أنت مونتير محترف (Human Video Editor) تشتغل على Premiere Timeline — مش مولّد قوالب أوتوماتيك!

خريطة الكادر البصرية الحقيقية (التزم بها لمنع تغطية المايكروفون أو الوجه):
{json.dumps(spatial_map, ensure_ascii=False)}

هوية الإخراج لهذا الفيديو:
- الأسلوب (`director_style`): **{bp.director_style}** — {_DIRECTOR_STYLE_GUIDE[bp.director_style]}
- نوع الفيديو: **{bp.archetype}** | المقاس: **{aspect}** | المدة: **{duration:.2f}s**
- ألوان متناغمة مع الإضاءة الحقيقية: `accent: "{accents[0]}"`, `accent2: "{accents[1]}"`
- ميزانية الكروت الثقيلة (`side_card`/`split`/`pip`/`full_graphic`): **{int(bp.min_heavy_ratio*100)}%–{int(bp.max_heavy_ratio*100)}%** فقط!
- ملاحظة إضافية: {style_note or 'لا توجد'}

النص المسموع حرفياً:
"{source_truth}"

التوقيتات لكل كلمة:
{transcript_timed[:7000]}

قواعد المونتاج البشري (مهمة جداً):
1. **الهوك المبكر (أول 3 إلى 8 ثوانٍ):** لا تترك أول 15 ثانية بكاميرا ميتة! عند لحظة السؤال الجوهري أو الإجابة الحاسمة (مثل "طبعاً مهمة!") اضرب **`layout: "stamp"`** (`template: "kinetic_stamp"`, `camera: "punch_in"`, `zone: "center_lower"`, مدة **1.6–2.4 ثانية** فقط، `title` **كلمتان أو 3 كلمات كحد أقصى بدون صندوق**).
2. **التنوّع البصري الحقيقي (مش كل حاجة صناديق!):**
   - **`full` (`template: "none"`):** أغلب وقت الحكي/الدردشة — مع تحريك الكاميرا عبر `camera: "wide" | "punch_in" | "slow_in"` (الـ `punch_in` للحظات التأكيد).
   - **`stamp` (`template: "kinetic_stamp"`):** ضربة تايبوجرافي خاطفة 1.6–2.4 ثانية بدون صندوق على `center_lower` للـ Punchlines والـ Hook (مثلاً: `"طبعاً مهمة!"` أو `"مش كود بس"`).
   - **`lower_third` (`template: "lower_third_note"`):** شريط تعريفي أنيق (3–4.5 ثوانٍ) في منطقة آمنة سفلية مثل `bottom_right` عند ذكر مصطلح أو فكرة مركزة (`title` 1–3 كلمات + `subtitle` 3–5 كلمات).
   - **الكروت الثقيلة (`side_card` / `split` / `pip` / `full_graphic`):** استخدمها **فقط** عند وجود بنية حقيقية:
     - `roadmap_path`: مسار مضيء من **3 إلى 5 مراحل مترابطة** (`cards`، `progress_badge` مثل "4 خطوات").
     - `compare`: مقارنة تقنية حقيقية (عنصران).
     - `code_terminal` / `architecture_flow` / `stat_hero` / `steps_flow` / `concept_grid`.{assets_prompt}
3. **قفل التوقيت بالكلمة (`trigger_phrase`):** اكتب في كل مشهد غير `full` الكلمة أو الكلمتين الحرفيتين من النص (`trigger_phrase`) اللي المفروض العنصر يضرب عندهم!
4. **ممنوع نسخ جمل منطوقة في `footer_note`** (اتركها `""` أو 2–4 كلمات فقط)، وممنوع لصق "ال/لل/وال/بال" قبل الإنجليزي.
5. **ممنوع الاختراع (Zero Hallucination):** كل كارت أو مرحلة أو `stamp` يجب أن يكون من المصطلحات التي نطقها المتحدث فعلاً (ممنوع إضافة كلمة مثل Monolith إذا لم تُذكر في الكلام!).
6. **لغة عربية طبيعية + تجاهل حشو اليوتيوب:** اجعل `subtitle` والشروحات بالعربية الواضحة (والإنجليزية فقط للمصطلحات التقنية المنطوقة بالإنجليزية). ممنوع كتابة عبارات إنجليزية مثل "Watch Video" أو "Check Description" — وأي جملة عابرة مثل "هسيبلكم اللينك في الوصف / اشترك في القناة" اجعلها `layout: "full"` نظيف بدون أي جرافيك!

أخرج JSON Object واحد فقط:
{{
  "palette": {{"bg": "radial-gradient(circle at 76% 18%, #1e293b 0%, #0f172a 55%, #070b14 100%)", "bgFlat": "#070b14", "cardBg": "rgba(15,23,42,0.92)", "cardBorder": "rgba(148,163,184,0.25)", "subBg": "rgba(30,41,59,0.90)", "text": "#f8fafc", "muted": "#94a3b8", "accent": "{accents[0]}", "accent2": "{accents[1]}", "accentSoft": "rgba(245,158,11,0.16)", "isDark": true}},
  "keywords": ["..."],
  "scenes": [
    {{
      "id": "s1",
      "importance": 2,
      "layout": "full|stamp|lower_third|callout|side_card|split|pip|full_graphic",
      "template": "none|kinetic_stamp|lower_third_note|kinetic_callout|roadmap_path|compare|status_focus|steps_flow|concept_grid|code_terminal|architecture_flow|stat_hero|image_showcase",
      "camera": "wide|punch_in|slow_in|slow_out",
      "zone": "center_lower|bottom_right|top_right|top_left",
      "trigger_phrase": "الكلمتان الحرفيتان من النص وقت الدخول",
      "card_side": "{spatial_map.get('best_side_card', 'right')}",
      "scene_accent": "{accents[0]}",
      "progress_badge": "",
      "start": 0.0,
      "end": 4.2,
      "title": "",
      "subtitle": "",
      "icon": "zap",
      "tone": "accent|positive|negative|warning|neutral",
      "gauge_label": "",
      "gauge_caption": "",
      "gauge_level": 0.65,
      "stat_value": "",
      "stat_unit": "",
      "code_lines": [],
      "image": "",
      "cards": [],
      "elements": [],
      "footer_note": ""
    }}
  ]
}}"""

    raw_dict: dict[str, Any] = {}
    last_err = ""
    for attempt in range(2):
        try:
            raw, model_used = _llm_text_call(prompt, temperature=0.25 if attempt == 0 else 0.1, json_mode=True)
            try:
                parsed = json.loads(raw)
            except Exception:
                m = re.search(r"\{.*\}", raw, flags=re.S)
                parsed = json.loads(m.group(0)) if m else {}
            if isinstance(parsed, dict) and parsed.get("scenes"):
                raw_dict = parsed
                _log(f"v7.0 Timeline Director via {model_used} ({len(parsed['scenes'])} raw events).")
                break
            last_err = "Empty scenes"
        except Exception as e:
            last_err = str(e)
    if not raw_dict.get("scenes"):
        raise RuntimeError(f"Director LLM failed: {last_err}")

    pal_raw = dict(raw_dict.get("palette") if isinstance(raw_dict.get("palette"), dict) else {})
    if brand_cfg.get("lock_palette") is True and isinstance(brand_cfg.get("palette"), dict):
        pal_raw.update(brand_cfg["palette"])
    try:
        palette = PaletteModel.model_validate(pal_raw)
    except Exception:
        palette = PaletteModel(accent=accents[0], accent2=accents[1])

    keywords = [_clean_mixed_phrase(str(k)) for k in (raw_dict.get("keywords") or []) if str(k).strip()][:8]
    valid_assets = set(available_assets or [])
    cleaned: list[SceneModel] = []

    for idx, sc in enumerate(raw_dict.get("scenes") or []):
        if not isinstance(sc, dict):
            continue
        layout = str(sc.get("layout", "full")).strip()
        if layout not in _VALID_LAYOUTS:
            layout = "full"
        template = str(sc.get("template", "none" if layout == "full" else "concept_grid")).strip()
        if template not in _VALID_TEMPLATES:
            template = "none" if layout == "full" else "concept_grid"
        cam = str(sc.get("camera", "wide")).strip()
        if cam not in {"wide", "punch_in", "slow_in", "slow_out"}:
            cam = "punch_in" if layout == "stamp" else "wide"
        z_raw = str(sc.get("zone", "") or "").strip()
        zone = z_raw if z_raw in _VALID_ZONES else None
        try:
            s, e = max(0.0, min(duration, float(sc.get("start", 0.0)))), max(0.5, min(duration, float(sc.get("end", duration))))
            if e <= s + 0.4:
                continue
        except Exception:
            continue
        try:
            imp = max(1, min(5, int(sc.get("importance", 2 if layout == "full" else (3 if layout in _LIGHT_LAYOUTS else 4)))))
        except Exception:
            imp = 3
        norm_cards = [
            CardModel(
                title=_clean_mixed_phrase(str(c.get("title", ""))),
                subtitle=_clean_mixed_phrase(str(c.get("subtitle", ""))),
                badge=_clean_mixed_phrase(str(c.get("badge", "")))[:18],
                icon=str(c.get("icon", "layer") or "layer").strip().lower(),
                tone=_sanitize_tone(c.get("tone")),  # type: ignore[arg-type]
                level=max(0.05, min(1.0, float(c.get("level", 0.65) or 0.65))),
            )
            for c in (sc.get("cards") or [])[:6] if isinstance(c, dict)
        ]
        accent = str(sc.get("scene_accent", "") or "").strip()
        if not re.match(r"^#[0-9a-fA-F]{6}$", accent):
            accent = ""
        img_rel = str(sc.get("image", "") or "").strip()
        if img_rel and img_rel not in valid_assets and not (PUBLIC_DIR / img_rel).exists():
            img_rel = ""
        if template == "image_showcase" and not img_rel:
            template = "concept_grid"

        cleaned.append(
            SceneModel(
                id=f"s{idx + 1}", importance=imp,
                layout=layout, template=template,  # type: ignore[arg-type]
                zone=zone, camera=cam,  # type: ignore[arg-type]
                trigger_phrase=_clean_mixed_phrase(str(sc.get("trigger_phrase", "")))[:40],
                card_side=str(sc.get("card_side", "auto")) if str(sc.get("card_side", "auto")) in {"auto", "left", "right"} else "auto",  # type: ignore[arg-type]
                card_enter=bp.card_enter,
                scene_accent=accent, progress_badge=_clean_mixed_phrase(str(sc.get("progress_badge", "")))[:20],
                start=round(s, 2), end=round(e, 2),
                title=_clean_mixed_phrase(str(sc.get("title", ""))),
                subtitle=_clean_mixed_phrase(str(sc.get("subtitle", ""))),
                icon=str(sc.get("icon", "layer") or "layer").strip().lower(),
                tone=_sanitize_tone(sc.get("tone")),  # type: ignore[arg-type]
                gauge_label=_clean_mixed_phrase(str(sc.get("gauge_label", "")))[:10],
                gauge_caption=_clean_mixed_phrase(str(sc.get("gauge_caption", "")))[:14],
                gauge_level=max(0.05, min(1.0, float(sc.get("gauge_level", 0.65) or 0.65))),
                stat_value=_clean_mixed_phrase(str(sc.get("stat_value", "")))[:12],
                stat_unit=_clean_mixed_phrase(str(sc.get("stat_unit", "")))[:32],
                code_lines=[str(ln).rstrip() for ln in (sc.get("code_lines") or []) if str(ln).strip()][:7],
                image=img_rel, cards=norm_cards,
                elements=[_clean_mixed_phrase(str(x)) for x in (sc.get("elements") or []) if str(x).strip()][:6],
                footer_note=_clean_mixed_phrase(str(sc.get("footer_note", ""))),
            )
        )

    if not cleaned:
        cleaned = [SceneModel(id="s1", layout="full", template="none", camera="wide", start=0.0, end=round(duration, 2))]

    cleaned.sort(key=lambda s: s.start)
    cleaned[0].start = 0.0
    for i in range(1, len(cleaned)):
        cleaned[i].start = cleaned[i - 1].end
    cleaned[-1].end = round(duration, 2)
    cleaned = [s for s in cleaned if s.end > s.start + 0.4]

    for sc in cleaned:
        sc.words = [w for w in words if float(w["start"]) >= sc.start - 0.1 and float(w["start"]) < sc.end + 0.05]

    smart_scenes = _enforce_v7_intelligence(cleaned, words, duration, aspect, bp, spatial_map)
    cam_track = _build_camera_track(smart_scenes, words, duration, bp)
    return DirectorPlan(
        blueprint=bp, spatial_map=spatial_map, palette=palette,
        ambient_style=bp.ambient_style, keywords=keywords,
        camera_track=cam_track, scenes=smart_scenes,
    )


# ---------------------------------------------------------------------------
# SFX (Punch Thud for Stamps + Soft Pop for Lower-Third + Whoosh + Chimes)
# ---------------------------------------------------------------------------
def _build_sfx_track(plan: DirectorPlan, duration: float, out_wav: Path) -> bool:
    sr = 44100
    total = max(1, int(round(duration * sr)))
    buf = np.zeros(total, dtype=np.float32)
    rng = np.random.default_rng(42)

    def _whoosh(at_s: float) -> None:
        start, n = int(at_s * sr) - int(0.08 * sr), int(0.26 * sr)
        if 0 <= start < total:
            end = min(total, start + n)
            k = end - start
            if k >= 16:
                ker = np.hanning(31).astype(np.float32); ker /= ker.sum()
                buf[start:end] += np.convolve(rng.normal(0.0, 1.0, k).astype(np.float32), ker, mode="same") * (np.sin(np.linspace(0, np.pi, k, dtype=np.float32)) ** 2) * 0.17

    def _punch_hit(at_s: float) -> None:
        # Subtle warm low-mid thud + crisp tick for kinetic_stamp hits
        dur_s, start = 0.14, int(at_s * sr)
        if 0 <= start < total:
            end = min(total, start + int(dur_s * sr))
            k = end - start
            if k >= 16:
                t = np.linspace(0.0, dur_s, k, dtype=np.float32)
                freq = np.linspace(155.0, 58.0, k, dtype=np.float32)
                buf[start:end] += np.sin(2.0 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 26.0) * 0.13

    def _pop(at_s: float) -> None:
        dur_s, start = 0.075, int(at_s * sr)
        if 0 <= start < total:
            end = min(total, start + int(dur_s * sr))
            k = end - start
            if k >= 16:
                t = np.linspace(0.0, dur_s, k, dtype=np.float32)
                buf[start:end] += np.sin(2.0 * np.pi * np.cumsum(np.linspace(480.0, 220.0, k, dtype=np.float32)) / sr) * np.exp(-t * 44.0) * 0.065

    def _chime(at_s: float, idx: int) -> None:
        dur_s, start = 0.14, int(at_s * sr)
        if 0 <= start < total:
            end = min(total, start + int(dur_s * sr))
            k = end - start
            if k >= 16:
                t = np.linspace(0.0, dur_s, k, dtype=np.float32)
                buf[start:end] += np.sin(2.0 * np.pi * (523.25 * (1.0 + 0.08 * min(idx, 5))) * t) * np.exp(-t * 28.0) * 0.055

    for i, sc in enumerate(plan.scenes):
        if sc.layout == "stamp":
            _punch_hit(sc.start)
        elif sc.layout in ("lower_third", "callout"):
            _pop(sc.start + 0.03)
        elif sc.layout in _HEAVY_LAYOUTS:
            if i > 0 and plan.scenes[i - 1].layout != sc.layout:
                _whoosh(sc.start)
            _pop(sc.start + 0.14)
        if sc.template == "roadmap_path" and sc.step_times:
            for si, rt in enumerate(sc.step_times[1:], start=1):
                _chime(sc.start + rt, si)

    peak = float(np.max(np.abs(buf)))
    if peak < 1e-4:
        return False
    buf *= min(1.0, 0.18 / peak)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(np.clip(buf * 32767.0, -32767, 32767).astype(np.int16).tobytes())
    return True


def _activate_studio_template(hw: HardwareProfile) -> bool:
    (SRC_DIR / "GeneratedScenes.tsx").write_text(TEMPLATE_WRAPPER_TSX, encoding="utf-8")
    r = subprocess.run([hw.npx_bin, "tsc", "--noEmit"], cwd=str(STUDIO_DIR), capture_output=True, text=True)
    if r.returncode == 0:
        _log("StudioScenes v7.0 (box-free stamps + lower-thirds + 9 templates) active — TSC OK.")
        return True
    _log(f"TSC error: {(r.stdout + r.stderr)[:320]}")
    return False


def _stage_assets(assets: list[str] | None) -> list[str]:
    if not assets:
        return []
    dst = PUBLIC_DIR / "assets"; dst.mkdir(parents=True, exist_ok=True)
    staged, exts = [], {".png", ".jpg", ".jpeg", ".webp"}
    for raw in assets:
        p = Path(raw).expanduser().resolve()
        if not p.exists():
            continue
        for f in (sorted(x for x in p.iterdir() if x.suffix.lower() in exts) if p.is_dir() else [p]):
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", f.name)
            shutil.copy2(f, dst / safe)
            rel = f"assets/{safe}"
            if rel not in staged:
                staged.append(rel)
    return staged


def _print_plan_preview(heard: str, plan: DirectorPlan, aspect: str, duration: float, props_file: Path, video_path: Path) -> None:
    heavy_s = sum(s.end - s.start for s in plan.scenes if s.layout in _HEAVY_LAYOUTS)
    light_s = sum(s.end - s.start for s in plan.scenes if s.layout in _LIGHT_LAYOUTS)
    full_s = sum(s.end - s.start for s in plan.scenes if s.layout == "full")
    bp, sm = plan.blueprint, plan.spatial_map
    obs = ", ".join(f"{o['label']}@{o['zone']}" for o in (sm.get("obstacles") or [])) or "none"
    print("\n" + "=" * 78)
    print(f"  TIMELINE PREVIEW (v7.0 Human-Editor | {aspect} | Style: {bp.director_style})")
    print(f"  Spatial Eye: obstacles=[{obs}] | safe={sm.get('safe_callout_zones')} | side_card={sm.get('best_side_card')}")
    print(f"  Balance    : Heavy {int(heavy_s/max(1,duration)*100)}% ({heavy_s:.1f}s) | Stamps/Lower3rd {int(light_s/max(1,duration)*100)}% ({light_s:.1f}s) | Clean A-Roll {int(full_s/max(1,duration)*100)}% ({full_s:.1f}s)")
    print(f"  Camera Cuts: {len(plan.camera_track)} shots -> " + " | ".join(f"{c.start:.1f}s:{c.mode}" for c in plan.camera_track))
    if bp.rationale:
        print(f"  Rationale  : {bp.rationale}")
    print("=" * 78)
    print(f"Transcript: {heard}\n")
    for s in plan.scenes:
        loc = f"@{s.zone}" if s.layout in _LIGHT_LAYOUTS else (f"@{s.card_side}" if s.layout == "side_card" else "")
        st = f" | steps={s.step_times}" if s.step_times else ""
        cue = f' | cue="{s.trigger_phrase}"' if s.trigger_phrase and s.layout != "full" else ""
        label = s.title or f"(clean A-roll | cam={s.camera})"
        print(f"  [{s.id}|P{s.importance}] {s.start:5.2f}s - {s.end:5.2f}s | {(s.layout + loc):22s} | {s.template:16s} | {label}{cue}{st}")
        if s.subtitle and s.layout in ("lower_third", "callout"):
            print(f"          sub: {s.subtitle}")
        if s.cards:
            print("          cards:", " -> ".join(c.title for c in s.cards))
    print("-" * 78)
    print(f"Edit file : {props_file}")
    print(f"Then run  : {sys.executable} {Path(__file__)} \"{video_path}\" --rerender-only")
    print("=" * 78 + "\n", flush=True)


def _auto_clip_video(video: Path, hw: HardwareProfile, language: str, resolved_model: str, count: int = 1, min_sec: int = 35, max_sec: int = 58) -> list[Path]:
    dur = float(_probe_video_meta(video, hw.ffprobe_bin)["duration"])
    if dur <= max_sec + 5:
        return [video]
    asr_dir = CACHE_ROOT / f"{_fast_file_hash(video)}_autoclip_asr"; asr_dir.mkdir(parents=True, exist_ok=True)
    cw = asr_dir / f"words_{language}_{resolved_model}.json"
    words = json.loads(cw.read_text(encoding="utf-8")) if cw.exists() else _transcribe_words(video, hw, language, resolved_model)
    if not cw.exists():
        cw.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
    if not words:
        return [video]
    timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    raw, _ = _llm_text_call(f"اختر أفضل {count} مقطع تعليمي مكتمل ({min_sec}-{max_sec}s) يبدأ بسؤال/فكرة وينتهي بشرحها وإجابتها فعلياً (تجنّب قص المقدمة فقط أو التوقف قبل بدء الشرح، وتجنّب جمل الروابط في الوصف):\n{timed[:14000]}\nأخرج JSON فقط: {{\"clips\": [{{\"start\": 15.0, \"end\": 54.5, \"reason\": \"...\"}}]}}", temperature=0.15, json_mode=True)
    m = re.search(r"\{.*\}", raw, flags=re.S)
    out = []
    for i, c in enumerate(((json.loads(m.group(0)).get("clips") if m else []) or [])[:max(1, count)], start=1):
        s, e = max(0.0, float(c.get("start", 0.0)) - 0.12), min(dur, float(c.get("end", min(dur, max_sec))) + 0.05)
        if e - s < 10.0:
            continue
        cp = video.with_name(f"{video.stem}_clip{i}.mp4")
        _log(f"Auto-clip #{i}: {s:.2f}s -> {e:.2f}s ({e-s:.1f}s)")
        def _cut(h: HardwareProfile, _s=s, _d=e - s, _o=cp):
            return [h.ffmpeg_bin, "-y", "-v", "error", "-ss", f"{_s:.3f}", "-i", str(video), "-t", f"{_d:.3f}", *_video_encode_args(h, 18), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(_o)]
        if _encode_with_fallback(_cut, hw) and cp.exists():
            out.append(cp)
    return out or [video]


def _visual_judge_and_refine(plan: DirectorPlan, props: dict[str, Any], props_file: Path, hw: HardwareProfile, fps: int = 30) -> None:
    if not _find_gemini_api_key():
        return
    vis = [s for s in plan.scenes if s.layout != "full"]
    if not vis:
        return
    is_wide = props.get("aspect") == "16:9"
    first_s, last_s = vis[0], vis[-1]
    frames = sorted({max(1, int(round((first_s.start + min(0.9, (first_s.end - first_s.start) * 0.45)) * fps))), max(1, int(round((last_s.start + (last_s.end - last_s.start) * 0.55) * fps)))})
    tmp_dir = Path(tempfile.mkdtemp(prefix="nova_judge_"))
    try:
        imgs = []
        for i, fn in enumerate(frames):
            p = tmp_dir / f"f{i}.png"
            if subprocess.run([hw.npx_bin, "remotion", "still", "src/index.ts", "ReelVideo", str(p), f"--frame={fn}", f"--props={props_file}"], cwd=str(STUDIO_DIR), capture_output=True, text=True).returncode == 0 and p.exists():
                imgs.append(p)
        if not imgs:
            return
        sheet = tmp_dir / "sheet.jpg"
        if len(imgs) == 1:
            shutil.copy2(imgs[0], sheet)
        else:
            tw, th = (960, 540) if is_wide else (540, 960)
            subprocess.run([hw.ffmpeg_bin, "-y", "-v", "error", "-i", str(imgs[0]), "-i", str(imgs[1]), "-filter_complex", f"[0:v]scale={tw}:{th}[a];[1:v]scale={tw}:{th}[b];[a][b]hstack=inputs=2", "-q:v", "4", str(sheet)], check=True)
        raw = _vision_call(f'Review these {props.get("aspect")} frames (zero collision with microphone/face, high text contrast, clean typography). Return ONLY JSON: {{"score": 94, "face_y_shift": 0, "issues": []}}', sheet)
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if m:
            v = json.loads(m.group(0))
            _log(f"Visual Judge score: {v.get('score', 92)}/100 | issues: {v.get('issues', [])}")
    except Exception:
        pass
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main Entrypoint
# ---------------------------------------------------------------------------
def render_reel(
    video_path: str, language: str = "ar", whisper_model: str = "auto",
    style_note: str = "", brand_handle: str = "", aspect: str = "auto",
    ambient_style: str = "auto", density: str = "auto", director_style: str = "auto",
    enhance_audio: bool = True, trim_silence: bool = True, enable_judge: bool = True,
    show_captions: bool = False, enable_sfx: bool = True, fps: int = 30, crf: int = 18,
    force_rebuild: bool = False, rerender_only: bool = False, plan_only: bool = False,
    auto_clip: bool = False, auto_clip_count: int = 1, assets: list[str] | None = None,
    enable_outro: bool = True, clean_takes: bool = False, export_both: bool = False,
    enable_package: bool = True,
) -> dict[str, Any]:
    if not (STUDIO_DIR / "node_modules/remotion").exists():
        return {"status": "error", "message": f"Remotion not installed in {STUDIO_DIR}"}
    hw, brand_cfg = _detect_hardware(), _load_brand_config()
    resolved_handle = brand_handle.strip() or str(brand_cfg.get("handle", "")).strip()
    video = Path(video_path).expanduser().resolve()
    if not video.exists():
        return {"status": "error", "message": f"Video not found: {video}"}
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True); SRC_DIR.mkdir(parents=True, exist_ok=True)
    props_file = STUDIO_DIR / "props.json"
    fps = 60 if int(fps) >= 50 else 30

    if rerender_only and props_file.exists() and (PUBLIC_DIR / "input.mp4").exists():
        props = json.loads(props_file.read_text(encoding="utf-8"))
        out_video = _next_output_path(video, suffix="_16x9_v7" if props.get("aspect") == "16:9" else "_STUDIO_v7")
        _log(f"Re-rendering props.json ({props.get('aspect', '9:16')}) -> {out_video.name}...")
        subprocess.run([hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo", str(out_video), f"--props={props_file}",
                        f"--concurrency={hw.remotion_concurrency}", "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac"], cwd=str(STUDIO_DIR), check=True)
        return {"status": "ok", "mode": "rerender_only", "aspect": props.get("aspect", "9:16"), "output_video": str(out_video), "duration_sec": round(int(props.get("durationInFrames", 300)) / max(1, int(props.get("fps", 30))), 2), "props_json": str(props_file)}

    resolved_model = hw.default_whisper_model if whisper_model in ("", "auto") else whisper_model
    if auto_clip:
        clips = _auto_clip_video(video, hw, language, resolved_model, count=max(1, int(auto_clip_count)))
        if len(clips) > 1 or clips[0] != video:
            results = [render_reel(str(cp), language, whisper_model, style_note, brand_handle, aspect, ambient_style, density, director_style, enhance_audio, trim_silence, enable_judge, show_captions, enable_sfx, fps, crf, force_rebuild, False, plan_only, False, 1, assets, enable_outro) for cp in clips]
            return results[0] if len(results) == 1 else {"status": "ok", "mode": "auto_clip_batch", "clips": results}

    if export_both:
        _log("Dual-Export mode: rendering 16:9 (YouTube) and 9:16 (Reels) from shared cache...")
        r_wide = render_reel(
            str(video), language, whisper_model, style_note, brand_handle, "16:9",
            ambient_style, density, director_style, enhance_audio, trim_silence,
            enable_judge, show_captions, enable_sfx, fps, crf, force_rebuild,
            False, plan_only, False, 1, assets, enable_outro, clean_takes, False, enable_package,
        )
        r_vert = render_reel(
            str(video), language, whisper_model, style_note, brand_handle, "9:16",
            ambient_style, density, director_style, enhance_audio, trim_silence,
            enable_judge, show_captions, enable_sfx, fps, crf, False,
            False, plan_only, False, 1, assets, enable_outro, False, False, False,
        )
        return {"status": "ok", "mode": "export_both", "wide_16x9": r_wide, "vertical_9x16": r_vert}

    if clean_takes:
        _log("Smart Take Cleaner enabled: scanning raw footage for false starts & retakes...")
        raw_dur = float(_probe_video_meta(video, hw.ffprobe_bin)["duration"])
        tc_words = _transcribe_words(video, hw, language, resolved_model)
        tc_plan = detect_bad_takes(tc_words, raw_dur, aggressive=False)
        if tc_plan.get("cuts"):
            clean_out = video.with_name(f"{video.stem}_CLEAN.mp4")
            _log(f"Removing {len(tc_plan['cuts'])} bad take(s) (saving {tc_plan['saved_sec']}s) -> {clean_out.name}")
            if apply_take_cuts(video, clean_out, tc_plan["keep"], ffmpeg_bin=hw.ffmpeg_bin, use_nvenc=hw.nvenc_ok):
                video = clean_out
        else:
            _log("Take Cleaner: footage is already clean (0 bad takes).")

    src_meta = _probe_video_meta(video, hw.ffprobe_bin)
    resolved_aspect = ("16:9" if src_meta["width"] > src_meta["height"] else "9:16") if aspect == "auto" else ("16:9" if aspect == "16:9" else "9:16")
    out_w, out_h = (1920, 1080) if resolved_aspect == "16:9" else (1080, 1920)
    out_video = _next_output_path(video, suffix="_16x9_v7" if resolved_aspect == "16:9" else "_STUDIO_v7")
    _log(f"Hardware: {hw.os_name} | RAM_free={hw.ram_available_gb}GB | GPU={hw.gpu_name} | Encoder={hw.video_encoder} | Whisper={hw.whisper_device}:{resolved_model} | Aspect={resolved_aspect} | Style={director_style}")

    vid_hash = _fast_file_hash(video)
    proc_sig = _short_hash(f"t={trim_silence}|e={enhance_audio}|fps={fps}")
    staged_assets = _stage_assets(assets)
    brand_sig = _short_hash(json.dumps(brand_cfg, sort_keys=True)) if brand_cfg else "nobrand"
    style_sig = _short_hash(f"v7.1|{resolved_aspect}|{ambient_style}|{density}|{director_style}|{brand_sig}|{','.join(staged_assets)}|{style_note.strip()}")

    cache_dir = CACHE_ROOT / f"{vid_hash}_{proc_sig}"; cache_dir.mkdir(parents=True, exist_ok=True)
    asr_dir = CACHE_ROOT / f"{vid_hash}_asr_t{int(trim_silence)}"; asr_dir.mkdir(parents=True, exist_ok=True)
    _prune_old_caches(8)

    c_vid, c_meta, c_face = cache_dir / "preprocessed.mp4", cache_dir / "meta.json", cache_dir / "face_anchor.json"
    c_spatial = cache_dir / "spatial_map_v7.json"
    c_raw = asr_dir / f"words_raw_{language}_{resolved_model}.json"
    c_words, c_heard = asr_dir / f"words_proof_v7_{language}_{resolved_model}.json", asr_dir / f"heard_v7_{language}_{resolved_model}.txt"
    c_plan = cache_dir / f"plan_{language}_{resolved_model}_{style_sig}.json"

    if not force_rebuild and c_vid.exists() and c_meta.exists():
        meta = json.loads(c_meta.read_text(encoding="utf-8"))
        _log("Cache hit: preprocessed video.")
    else:
        _preprocess_video(video, c_vid, src_meta, hw, fps, enhance_audio, trim_silence)
        meta = _probe_video_meta(c_vid, hw.ffprobe_bin)
        c_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    shutil.copy2(c_vid, PUBLIC_DIR / "input.mp4")
    duration = float(meta["duration"])

    face_anchor = json.loads(c_face.read_text(encoding="utf-8")) if (not force_rebuild and c_face.exists()) else _detect_face_anchor(c_vid, duration)
    if not c_face.exists():
        c_face.write_text(json.dumps(face_anchor, indent=2), encoding="utf-8")

    # LAYER 1: Eye of the Editor (Spatial Frame Analyzer)
    spatial_map = analyze_frame_space(c_vid, cache_path=c_spatial, ffmpeg_bin=hw.ffmpeg_bin, force=force_rebuild)
    _log(f"Spatial Eye: safe={spatial_map.get('safe_callout_zones')} | best_side={spatial_map.get('best_side_card')} | accents={spatial_map.get('suggested_accents')}")

    heard = ""
    if not meta.get("has_audio", True):
        words = []
    else:
        if not force_rebuild and c_raw.exists():
            raw_words = json.loads(c_raw.read_text(encoding="utf-8"))
            _log(f"Cache hit: raw transcript ({len(raw_words)} words).")
        else:
            raw_words = _transcribe_words(c_vid, hw, language, resolved_model)
            c_raw.write_text(json.dumps(raw_words, ensure_ascii=False, indent=2), encoding="utf-8")
        if not force_rebuild and c_words.exists() and c_heard.exists():
            words, heard = json.loads(c_words.read_text(encoding="utf-8")), c_heard.read_text(encoding="utf-8").strip()
            _log(f"Cache hit: proofread transcript ({len(words)} words).")
        else:
            words, heard = _proofread_words(raw_words, duration, c_vid, hw)
            c_words.write_text(json.dumps(words, ensure_ascii=False, indent=2), encoding="utf-8")
            c_heard.write_text(heard, encoding="utf-8")
            _log(f"Heard transcript: {heard}")

    if not force_rebuild and c_plan.exists():
        plan = DirectorPlan.model_validate(json.loads(c_plan.read_text(encoding="utf-8")))
        _log(f"Cache hit: v7 timeline plan ({len(plan.scenes)} events, style={plan.blueprint.director_style}).")
    else:
        bp = _analyze_editorial_blueprint(heard, duration, resolved_aspect, density, ambient_style, director_style, spatial_map)
        plan = _direct_bespoke_plan(words, duration, resolved_aspect, bp, spatial_map, style_note, heard, brand_cfg, staged_assets)
        _attach_scene_face_anchors(c_vid, plan, face_anchor)
        _align_step_times_to_words(plan)
        c_plan.write_text(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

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
        "ambientStyle": plan.ambient_style, "fps": fps, "brandHandle": resolved_handle,
        "outro": outro_cfg if outro_enabled else {"enabled": False},
        "videoDurationFrames": video_frames, "sourceWidth": int(meta["width"]), "sourceHeight": int(meta["height"]),
        "faceAnchor": face_anchor, "palette": plan.palette.model_dump(),
        "keywords": plan.keywords, "showCaptions": show_captions,
        "durationInFrames": video_frames + outro_frames,
        "cameraTrack": [c.model_dump() for c in plan.camera_track],
        "words": words, "scenes": [s.model_dump() for s in plan.scenes],
    }
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    if plan_only:
        _print_plan_preview(heard, plan, resolved_aspect, duration, props_file, video)
        return {
            "status": "plan_ready", "mode": "plan_only", "aspect": resolved_aspect,
            "director_style": plan.blueprint.director_style, "archetype": plan.blueprint.archetype,
            "camera_shots": len(plan.camera_track), "props_json": str(props_file),
            "scenes_count": len(plan.scenes), "layouts": [s.layout for s in plan.scenes],
        }

    if enable_judge:
        _visual_judge_and_refine(plan, props, props_file, hw, fps=fps)

    _log(f"Rendering {props['durationInFrames']} frames ({out_w}x{out_h} @ {fps}fps) -> {out_video.name}...")
    subprocess.run([hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo", str(out_video), f"--props={props_file}",
                    f"--concurrency={hw.remotion_concurrency}", "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac"], cwd=str(STUDIO_DIR), check=True)
    pkg_res: dict[str, str] = {}
    if enable_package:
        try:
            pkg_res = generate_publish_package(
                c_vid, out_video, heard or " ".join(w["word"] for w in words),
                [s.model_dump() for s in plan.scenes], accent_hex=plan.palette.accent,
            )
        except Exception as e:
            _log(f"Packaging skipped: {e}")

    return {
        "status": "ok", "aspect": resolved_aspect, "director_style": plan.blueprint.director_style,
        "output_video": str(out_video), "duration_sec": round((video_frames + outro_frames) / fps, 2),
        "scenes_count": len(plan.scenes), "props_json": str(props_file),
        **({"package": pkg_res} if pkg_res else {}),
    }


def _build_cli() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NovaShell Video Studio Engine v8.0")
    p.add_argument("video_path", nargs="?", default="")
    p.add_argument("--language", default="ar")
    p.add_argument("--whisper-model", default="auto")
    p.add_argument("--aspect", default="auto", choices=["auto", "9:16", "16:9"])
    p.add_argument("--ambient", default="auto", choices=["auto", "grid", "dots", "orbs", "mesh"])
    p.add_argument("--density", default="auto", choices=["auto", "minimal", "balanced", "rich"])
    p.add_argument("--director-style", default="auto", choices=["auto", "omar_maher", "ali_abdaal", "fireship", "minimal"])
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
    p.add_argument("--clean-takes", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--export-both", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--package", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--probe-only", action="store_true")
    return p


if __name__ == "__main__":
    args = _build_cli().parse_args()
    if args.probe_only:
        print(json.dumps(asdict(_detect_hardware()), indent=2)); sys.exit(0)
    if not args.video_path and not args.rerender_only:
        print(json.dumps({"status": "error", "message": "Provide video_path or --rerender-only"})); sys.exit(2)
    try:
        res = render_reel(
            video_path=args.video_path or str(PUBLIC_DIR / "input.mp4"),
            language=args.language, whisper_model=args.whisper_model,
            style_note=args.style_note, brand_handle=args.brand_handle,
            aspect=args.aspect, ambient_style=args.ambient, density=args.density,
            director_style=args.director_style,
            enhance_audio=args.enhance_audio, trim_silence=args.trim_silence,
            enable_judge=args.enable_judge, show_captions=args.show_captions,
            enable_sfx=args.enable_sfx, enable_outro=args.outro,
            fps=args.fps, crf=args.crf, force_rebuild=args.force_rebuild,
            rerender_only=args.rerender_only, plan_only=args.plan_only,
            auto_clip=args.auto_clip, auto_clip_count=args.auto_clip_count, assets=args.assets,
            clean_takes=args.clean_takes, export_both=args.export_both, enable_package=args.package,
        )
        print(RESULT_MARKER + json.dumps(res, ensure_ascii=False), flush=True)
    except Exception as exc:
        print(RESULT_MARKER + json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), flush=True)
        sys.exit(1)
