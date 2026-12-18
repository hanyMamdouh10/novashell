#!/usr/bin/env python3
"""
NovaShell Video Studio Engine v2 (Cross-platform Ubuntu / Windows)
- Auto hardware profile (CUDA/NVENC/RAM/CPU concurrency with safe fallbacks)
- Content-addressed stage caching (preprocess, ASR, proofread, plan, TSX)
- HDR->SDR safe preprocessing, slice+concat silence trimming, audio mastering
- Subtle synthesized local transition SFX track (no external downloads needed)
- Multi-frame local face tracking (MediaPipe / OpenCV -> Gemini Vision fallback)
- Pydantic plan validation, pacing guards, anti-hallucination TSX generation
- Resilient Gemini REST + SDK calls with retry/backoff and clean CLI runner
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

# Ensure ~/.novashell is importable when executed directly as a script
_NOVA_HOME = Path.home() / ".novashell"
if str(_NOVA_HOME) not in sys.path:
    sys.path.insert(0, str(_NOVA_HOME))

STUDIO_DIR = _NOVA_HOME / "video_studio"
PUBLIC_DIR = STUDIO_DIR / "public"
SRC_DIR = STUDIO_DIR / "src"
CACHE_ROOT = STUDIO_DIR / "cache"

RESULT_MARKER = "__NOVA_RESULT__:"

BILINGUAL_WHISPER_PROMPT = (
    "شرح تقني باللهجة المصرية مع مصطلحات إنجليزية بحروف إنجليزية مثل: "
    "Cloud, AWS, EC2, VPC, Server, Network, API, Docker, Kubernetes, Linux, "
    "Cybersecurity, Quality, Bitrate, Video, Streaming, Terminal, Pipeline, AI, Python."
)

# Exact safe stage dimensions aligned with ReelVideo.tsx (width = 1080 - 56*2 = 968)
STAGE_BOUNDS_GUIDE = (
    "- `split`: العرض `968px` والارتفاع الآمن `860px` (وزّع العناصر أفقياً أو بشكل مدمج بدون قص).\n"
    "- `pip`: العرض `968px` والارتفاع الآمن `1080px`.\n"
    "- `full_graphic`: العرض `968px` والارتفاع الآمن `1400px` (استغل الارتفاع كله بتصميم غني واضح)."
)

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
  const enter = anim(localFrame, 0, 14);
  const items: string[] = Array.isArray(scene.elements) ? scene.elements : [];
  return (
    <div dir="rtl" style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 30, opacity: enter, transform: `translateY(${range(enter, 24, 0)}px)` }}>
      <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
        <div style={{ width: 82, height: 82, borderRadius: 24, background: palette.accentSoft, border: `2px solid ${palette.accent}`, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <TechIcon name="layer" color={palette.accent} size={46} />
        </div>
        {scene.title && (
          <div style={{ fontSize: 48, fontWeight: 900, color: palette.text, lineHeight: 1.3 }}>
            <MixedText text={scene.title} accentLatin={palette.accent} />
          </div>
        )}
      </div>
      <div style={{ width: "100%", display: "grid", gridTemplateColumns: items.length >= 2 ? "1fr 1fr" : "1fr", gap: 20 }}>
        {items.slice(0, 4).map((el, i) => {
          const p = anim(localFrame, 6 + i * 7, 18 + i * 7);
          return (
            <div key={i} style={{ background: palette.cardBg, border: `2px solid ${palette.cardBorder}`, borderRadius: 26, padding: "32px 28px", fontSize: 34, fontWeight: 800, color: palette.text, opacity: p, transform: `scale(${range(p, 0.92, 1)})`, textAlign: "center" }}>
              <MixedText text={el} accentLatin={palette.accent} />
            </div>
          );
        })}
      </div>
    </div>
  );
};
'''

SCENE_CODER_PROMPT_TEMPLATE = """أنت Senior Motion Graphics Engineer متخصص في Remotion + React + Animated SVG لفيديوهات Reels بدقة عالية 1080×1920.
اكتب ملف TypeScript/React كامل لـ `src/GeneratedScenes.tsx` ينفّذ رسومات Motion Graphics مخصصة ومبهرة لكل مشهد في هذه الخطة (ممنوع الكروت النصية المملة الفارغة!).

خطة المشاهد والألوان (كل مشهد يحتوي على `words` المنطوقة خلاله فقط):
__PLAN_JSON__
__FEEDBACK_BLOCK__

المكتبة المساعدة المتاحة للـ import من `"./motionKit"` فقط:
- `DynamicPalette` (bg, bgFlat, cardBg, cardBorder, subBg, text, muted, accent, accent2, accentSoft, isDark)
- `ARABIC_FONT`, `LATIN_FONT`
- `anim(frame: number, start: number, end: number, mode?: "out" | "inOut" | "linear") => number`
- `range(t: number, outMin: number, outMax: number) => number`
- `MixedText` (`<MixedText text="..." accentLatin={palette.accent} />`)
- `RadialGauge` (`<RadialGauge progress={0.75} valueLabel="..." caption="..." color={palette.accent} textColor={palette.text} size={230} />`)
- `TechIcon` (`<TechIcon name="wifi|video|zap|cloud|shield|db|net|code|chart|layer|server" color={palette.accent} size={48} />`)

قواعد صارمة (لا تكسرها أبداً):
1. **ممنوع اختلاق أي أرقام أو سرعات أو نسب مئوية أو دقّات (مثل GB/s أو KB/s أو 4K أو 1080p أو 85% أو 99%) إلا إذا كانت مكتوبة حرفياً داخل `scene.elements` أو `scene.title` أو `scene.words`!** إن لم توجد أرقام حقيقية في كلام المتحدث، استخدم مؤشرات بصرية/رمزية مثل `HIGH` / `LOW` / `SLOW` / `FAST` / `ON` / `OFF` أو أيقونات وأسهم وأشرطة متحركة بدون أرقام مختلقة.
2. **ظهور فوري وإيقاع متصل بدون Reset:** الكارت/الرسم الرئيسي لازم يوصل `opacity: 1` قبل فريم `10` (ممنوع تماماً تسيب المسرح فاضي وتعرض العنوان بس!). بعدها تدرّج العناصر الثانوية أو الشارات في `Math.round(sceneFrames * 0.35)` و`Math.round(sceneFrames * 0.65)`. **ممنوع منعاً باتاً استخدام `%` (modulo) مع `localFrame` أو `frame`** في أي progress bar أو gauge — استخدم `anim(localFrame, start, end, "out")` فقط عشان الشريط يملا لقدام وميرجعش لورا أبداً.
   - **المقارنة المتماثلة والدقة النصية:** لو بتقارن حالتين (زي سرعة النت)، خلي التسميتين متماثلتين (`FAST / HIGH Quality` مقابل `SLOW / LOW Quality`). التزم حرفياً بالكلمات العربية في `scene.words` (لا تبدّل كلمات زي "أحسن" إلى "عشان"، ولا تسقط جملة أساسية).
3. **المقاسات على كانفاس 1080×1920:**
   - ممنوع أي `fontSize` أصغر من `28`.
   - عناوين المشاهد: `44px` إلى `56px` (`fontWeight: 900`).
   - النصوص الفرعية والشارات: `28px` إلى `36px` (`fontWeight: 700`).
   - `TechIcon`: مقاس `46` إلى `68`. `RadialGauge`: مقاس `210` إلى `250` و`caption` كلمة أو كلمتين (أقل من 12 حرفاً).
   - الكروت بوضوح عالٍ (`opacity >= 0.92` للخلفيات الداخلية) وخطوط ساطعة (`palette.text` و`palette.accent`).
4. **حدود المسرح الحقيقية (مهم لمنع القص):**
__STAGE_BOUNDS__
5. صدّر بالضبط:
   `export interface GeneratedSceneProps { scene: any; localFrame: number; sceneFrames: number; fps: number; palette: DynamicPalette; }`
   `export const GeneratedScene: React.FC<GeneratedSceneProps> = ({ scene, localFrame, sceneFrames, fps, palette }) => { ... }`
6. استخدم `switch (scene.id)` لتصميم رسم SVG متحرك فريد لكل مشهد (`pathLength={1} strokeDasharray={1} strokeDashoffset={1 - t}` للأسهم والمسارات، أعمدة مقارنة رمزية، مخطط عقد، عداد، شاشة مشغل).
7. لا تستورد أي مكتبة غير `React` و`"./motionKit"`. لا تستخدم `interpolate` مباشرة من remotion.
8. استخدم `dir="rtl"` للعربي و`<MixedText />` للنصوص المختلطة، وممنوع "الـ" أو "ال" قبل أي كلمة إنجليزي. أضف `default:` fallback أنيق داخل `switch`.

أخرج كود ملف `GeneratedScenes.tsx` فقط داخل ```tsx ... ``` بدون أي شرح."""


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
    template: Literal["compare", "status_focus", "steps_flow", "concept_grid"] = "concept_grid"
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
    cards: list[CardModel] = Field(default_factory=list)
    visual_concept: str = ""
    elements: list[str] = Field(default_factory=list)
    footer_note: str = ""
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
# Environment / Binaries / Hardware Detection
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
            text=True,
            timeout=8,
            stderr=subprocess.DEVNULL,
        ).strip()
        if not out:
            return "", 0
        line = out.splitlines()[0]
        parts = [p.strip() for p in line.split(",")]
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
            capture_output=True,
            text=True,
            timeout=15,
        )
        return res.returncode == 0
    except Exception:
        return False


def _probe_ffmpeg_filter(ffmpeg_bin: str, filter_name: str) -> bool:
    try:
        res = subprocess.run(
            [ffmpeg_bin, "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=10,
        )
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

    # Decide safe Whisper settings (avoid MX130 2GB VRAM OOM!)
    use_cuda = cuda_devices > 0 and gpu_vram >= 3500
    whisper_device = "cuda" if use_cuda else "cpu"
    whisper_compute = "float16" if use_cuda else "int8"
    default_whisper_model = "medium" if use_cuda else "small"

    # Decide Remotion concurrency safely for available RAM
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


# ---------------------------------------------------------------------------
# Text / Keys / Resilient Gemini Calls
# ---------------------------------------------------------------------------
_TECH_CASE = {
    "quality": "Quality", "bitrate": "Bitrate", "streaming": "Streaming",
    "cloud": "Cloud", "aws": "AWS", "ec2": "EC2", "vpc": "VPC", "api": "API",
    "docker": "Docker", "kubernetes": "Kubernetes", "linux": "Linux",
    "python": "Python", "ai": "AI", "cpu": "CPU", "gpu": "GPU", "ram": "RAM",
    "server": "Server", "network": "Network", "video": "Video", "buffer": "Buffer",
}


def _clean_mixed_phrase(text: str) -> str:
    text = re.sub(r"\bالـ\s*([A-Za-z0-9])", r"\1", str(text or ""))
    text = re.sub(r"\bال([A-Za-z])", r"\1", text)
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
    """Direct resilient REST call preferring confirmed gemini-2.5-flash (or GEMINI_STUDIO_MODEL)."""
    api_key = _find_gemini_api_key()
    preferred = os.environ.get("GEMINI_STUDIO_MODEL", "gemini-2.5-flash").strip()
    if api_key:
        models = []
        for m in (preferred, "gemini-2.5-flash", "gemini-2.0-flash"):
            if m and m not in models:
                models.append(m)
        last_err: Exception | str = ""
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            gen_cfg: dict[str, Any] = {"temperature": temperature, "maxOutputTokens": 8192}
            if json_mode:
                gen_cfg["responseMimeType"] = "application/json"
            payload = json.dumps(
                {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": gen_cfg,
                }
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

    # Fallback to existing core.llm if present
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
    except Exception as e:
        _log(f"google-genai unavailable for vision call: {e}")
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
        # Avoid exceeding safe inline request limits (~14 MB)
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
# Hashing / Caching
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


def _prune_old_caches(max_keep: int = 5) -> None:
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
    color_space = str(st.get("color_space") or "")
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
        "color_space": color_space,
        "color_transfer": color_transfer,
        "color_primaries": color_primaries,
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
    # Optional subtle tungsten/warm-wall balance to blend with cool studio graphics
    if os.environ.get("STUDIO_COLOR_GRADE", "studio_v2").strip().lower() != "none":
        parts.append("colorbalance=rs=-0.04:gs=-0.01:bs=0.055,eq=contrast=1.04:saturation=0.93")
    # Guarantee even dimensions + yuv420p for Remotion & H.264 compatibility
    parts.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")
    parts.append(f"fps={target_fps}")
    parts.append("format=yuv420p")
    return ",".join(parts)


def _encode_with_fallback(cmd_builder, hw: HardwareProfile) -> bool:
    """Runs FFmpeg command using HW encoder first, automatically falling back to libx264."""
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

    # Optional slice+concat silence trimming (safe for long videos, zero flag deprecations)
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
                _log(f"Silence concat failed; falling back to single-pass preprocess: {res.stderr[-300:]}")
            except Exception as e:
                _log(f"Silence trimming skipped ({e}); using full clip.")
            finally:
                shutil.rmtree(seg_dir, ignore_errors=True)
                tmp_dst.unlink(missing_ok=True)

    # Single-pass CFR + SDR + audio master (fast seeking in Remotion)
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
# Multi-Frame Local Face Detection (MediaPipe / OpenCV -> Gemini fallback)
# ---------------------------------------------------------------------------
def _norm_percent(val: float, default: float) -> float:
    if val <= 0:
        return default
    if val <= 1.0:
        return val * 100.0
    if val > 100.0:
        return val / 10.0
    return val


def _detect_face_anchor(video: Path, duration: float, hw: HardwareProfile) -> dict[str, float]:
    # 1) Local multi-frame sampling (free, fast, deterministic)
    try:
        import cv2

        cap = cv2.VideoCapture(str(video))
        try:
            ratios = (0.15, 0.30, 0.50, 0.70, 0.85)
            xs: list[float] = []
            ys: list[float] = []

            mp_detector = None
            try:
                import mediapipe as mp
                if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_detection"):
                    mp_detector = mp.solutions.face_detection.FaceDetection(
                        model_selection=1, min_detection_confidence=0.45
                    )
            except Exception:
                mp_detector = None

            haar = None
            if mp_detector is None:
                xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
                if xml.exists():
                    haar = cv2.CascadeClassifier(str(xml))

            for r in ratios:
                t = max(0.2, min(max(0.2, duration - 0.2), duration * r))
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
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
                        xs.append((bb.xmin + bb.width * 0.5) * 100.0)
                        ys.append((bb.ymin + bb.height * 0.38) * 100.0)
                elif haar is not None:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    faces = haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(48, 48))
                    if len(faces) > 0:
                        fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
                        xs.append(((fx + fw * 0.5) / max(1, iw)) * 100.0)
                        ys.append(((fy + fh * 0.38) / max(1, ih)) * 100.0)

            if mp_detector is not None:
                mp_detector.close()

            if xs and ys:
                x = max(25.0, min(75.0, statistics.median(xs)))
                y = max(18.0, min(60.0, statistics.median(ys)))
                engine = "MediaPipe" if mp_detector is not None else "OpenCV-Haar"
                _log(f"Local face anchor ({engine}, {len(xs)}/5 frames): x={x:.1f}%, y={y:.1f}%")
                return {"x": round(x, 1), "y": round(y, 1)}
        finally:
            cap.release()
    except Exception as e:
        _log(f"Local face detection skipped ({e}); trying Vision API fallback.")

    # 2) Fallback: Gemini Vision on a representative frame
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
            x = max(25.0, min(75.0, _norm_percent(rx, 50.0)))
            y = max(18.0, min(60.0, _norm_percent(ry, 44.0)))
            _log(f"Vision face anchor: x={x:.1f}%, y={y:.1f}%")
            return {"x": round(x, 1), "y": round(y, 1)}
    except Exception:
        pass
    finally:
        jpg.unlink(missing_ok=True)
    return {"x": 50.0, "y": 42.0}


# ---------------------------------------------------------------------------
# Transcription & Audio-Grounded Proofreading
# ---------------------------------------------------------------------------
def _transcribe_words(
    video: Path,
    hw: HardwareProfile,
    language: str = "ar",
    model_name: str = "auto",
) -> list[dict[str, Any]]:
    from faster_whisper import WhisperModel

    resolved_model = hw.default_whisper_model if model_name in ("", "auto") else model_name

    def _run(dev: str, ctype: str) -> list[dict[str, Any]]:
        _log(f"Transcribing with faster-whisper ({resolved_model}, device={dev}, compute={ctype})...")
        model = WhisperModel(resolved_model, device=dev, compute_type=ctype)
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
        return _run(hw.whisper_device, hw.whisper_compute)
    except Exception as e:
        if hw.whisper_device == "cuda":
            _log(f"CUDA Whisper failed ({e}); retrying on CPU int8...")
            return _run("cpu", "int8")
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
مهمتك تبدأ **بالاستماع الفعلي للصوت المرفق أولاً** قبل النظر لتهجئة Whisper، لأن Whisper يخطئ كثيراً في العامية المصرية (قد يسمع "أقل" كـ"أعلى" أو يشوّه آخر جملة في الفيديو).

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
            raw, _ = _llm_text_call(prompt, temperature=0.05)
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
            pairs = [
                (item, item)
                for item in fixed
                if isinstance(item, dict) and "start" in item and "end" in item
            ]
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
                    expanded.append(
                        {"word": part, "start": round(s + idx * step, 2), "end": round(s + (idx + 1) * step, 2)}
                    )

        # Protect against accidentally wiping the tail/ending
        if not expanded or len(expanded) < max(3, int(len(words) * 0.7)):
            return words, heard_text or raw_sentence
        return expanded, heard_text or " ".join(w["word"] for w in expanded)
    except Exception:
        return words, heard_text or raw_sentence


def _sanitize_tone(val: Any) -> str:
    s = str(val or "accent").strip().lower()
    return s if s in {"positive", "negative", "warning", "accent", "neutral"} else "accent"


def _normalize_plan(raw_dict: dict[str, Any], words: list[dict[str, Any]], duration: float) -> DirectorPlan:
    pal_raw = raw_dict.get("palette") if isinstance(raw_dict.get("palette"), dict) else {}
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
        if template not in {"compare", "status_focus", "steps_flow", "concept_grid"}:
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

        cleaned.append(
            SceneModel(
                id=f"s{idx + 1}",
                layout=layout,  # type: ignore[arg-type]
                template=template,  # type: ignore[arg-type]
                zoom=zoom,  # type: ignore[arg-type]
                start=round(s, 2),
                end=round(e, 2),
                title=_clean_mixed_phrase(str(sc.get("title", ""))),
                subtitle=_clean_mixed_phrase(str(sc.get("subtitle", ""))),
                icon=str(sc.get("icon", "layer") or "layer").strip().lower(),
                tone=_sanitize_tone(sc.get("tone")),  # type: ignore[arg-type]
                gauge_label=_clean_mixed_phrase(str(sc.get("gauge_label", "")))[:12],
                gauge_caption=_clean_mixed_phrase(str(sc.get("gauge_caption", "")))[:14],
                gauge_level=max(0.05, min(1.0, g_lvl)),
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

    # Guard 1: Keep speaker visible on the opening hook (never hide behind full_graphic at s1)
    if len(merged) >= 2 and merged[0].layout == "full_graphic":
        has_content = bool(merged[0].title or merged[0].cards or merged[0].elements)
        merged[0].layout = "pip" if has_content else "full"
        if merged[0].layout == "full":
            merged[0].zoom = "in"

    # Guard 2: Prevent consecutive full_graphic scenes
    if len(merged) >= 3:
        for i in range(1, len(merged)):
            if merged[i].layout == "full_graphic" and merged[i - 1].layout == "full_graphic":
                merged[i].layout = "split"

    # Guard 3: Avoid leaving bare `full` scenes back-to-back if they already have graphic content
    if duration >= 10.0 and len(merged) >= 3:
        for i in range(1, len(merged)):
            sc = merged[i]
            has_content = bool(sc.title or sc.cards or sc.elements or sc.gauge_label)
            if sc.layout == "full" and has_content and merged[i - 1].layout == "full":
                sc.layout = "split" if len(sc.cards) >= 2 else "pip"
        # Ensure at least 2 distinct visual layouts when content exists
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
) -> DirectorPlan:
    transcript_timed = " ".join(f"[{w['start']}s]{w['word']}" for w in words)
    source_truth = heard_transcript.strip() or " ".join(w["word"] for w in words)
    prompt = f"""أنت Creative Director عالمي لإنتاج فيديوهات Reels تعليمية تقنية بأسلوب Vox و Ali Abdaal.
مدة الفيديو: {duration:.2f} ثانية.
ملاحظة المستخدم: {style_note or 'تصميم استوديو عالي التباين، منظم، متماثل بصرياً، وتنوّع ديناميكي حقيقي بين full و pip و split و full_graphic'}

النص الصوتي المسموع حرفياً (المرجع الأساسي الأول للمعنى والكلمات):
"{source_truth}"

التوقيتات التقريبية لكل كلمة:
{transcript_timed[:6500]}

قواعد حاسمة جداً:
1. **إخراج حيّ وممتع (ممنوع الملل أو إخفاء المتحدث في البداية):**
   - **المشهد الأول (`s1`):** يجب أن يكون المتحدث ظاهراً (`full` مع `zoom: "in"` أو `pip`) ليكون Hook إنساني جذاب — **ممنوع `full_graphic` في `s1`**.
   - **تنوّع إلزامي بين الـ Layouts:** لأي فيديو مدته 10 ثوانٍ فأكثر، استخدم على الأقل **نوعين أو 3 أنواع مختلفة** من (`pip`, `split`, `full_graphic`) بعد البداية، ولا تترك أكثر من ~5 ثوانٍ متصلة `full` بدون جرافيك يخدم الشرح.
   - ممنوع مشهدين `full_graphic` ورا بعض.
   - املأ `title` و`cards` أو `elements` لكل مشهد حتى لو كان `pip` أو `split` أو `full_graphic`.
2. **الدقة الدلالية واللغوية:** التزم بالنص الصوتي المسموع حرفياً! لا تقلب المعنى أبداً (مثلاً: لو الكلام عن "كواليتي أقل" أو "نت بطيء"، يجب أن تكون `tone`: "negative" أو "warning" و`gauge_label`: "LOW" و`gauge_level`: 0.25–0.35 وليس "HIGH/STABLE"!). استخدم عربية سليمة ("رهان المنصات الرقمية") ولا تلصق "ال" أو "الـ" قبل الإنجليزي، وغطِّ نهاية الفيديو بالكامل في `footer_note` (مثل "أحسن ما تقفل الفيديو" إن قيلت).
3. **ممنوع اختلاق أي أرقام أو سرعات أو نسب** غير مذكورة حرفياً في الكلام.
   - **الإيجاز والعناوين الذكية:** اجعل كل نقطة في `elements` و`footer_note` قصيرة ومباشرة (3 إلى 7 كلمات كحد أقصى — لا تنسخ جملة طويلة كاملة)، واستخدم عناوين محددة بالموضوع (مثل "VM مقابل الكونتينر" بدلاً من عناوين عامة مثل "المقارنة الأولى").
4. **اختيار `template` لكل مشهد غير `full`:**
   - `compare`: مقارنة حالتين (`cards` فيها عنصران متماثلان: title, subtitle, badge مثل "HIGH Quality"/"LOW Quality", icon, tone, level من 0.1 إلى 1.0).
   - `status_focus`: فكرة/حالة واحدة مع `gauge_label` (مثل "LOW" أو "ON" أو "FAST") و`gauge_caption` (كلمة واحدة) و`gauge_level` (0.1..1.0) و`elements` (1–2 جملة من الكلام الحقيقي) و`footer_note`.
   - `steps_flow`: خطوات متسلسلة (2–4 عناصر داخل `cards`).
   - `concept_grid`: شبكة أفكار (2–4 عناصر داخل `cards`).
5. **الإيقاع:** كل مشهد بين 2.5 و6 ثوانٍ تقريباً. الأيقونات المسموحة: `wifi|video|zap|cloud|shield|db|net|code|chart|layer|server`.

أخرج JSON Object واحد فقط بالشكل التالي:
{{
  "palette": {{"bg": "...", "bgFlat": "#...", "cardBg": "rgba(...,0.94)", "cardBorder": "...", "subBg": "...", "text": "#...", "muted": "#...", "accent": "#...", "accent2": "#...", "accentSoft": "rgba(...,0.16)", "isDark": true}},
  "keywords": ["..."],
  "scenes": [
    {{
      "id": "s1",
      "layout": "full|pip|split|full_graphic",
      "template": "compare|status_focus|steps_flow|concept_grid",
      "zoom": "in|out|none",
      "start": 0.0,
      "end": 3.5,
      "title": "عنوان سليم لغوياً 2-4 كلمات",
      "subtitle": "",
      "icon": "wifi",
      "tone": "positive|negative|warning|accent|neutral",
      "gauge_label": "",
      "gauge_caption": "",
      "gauge_level": 0.5,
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
    return _normalize_plan(raw_dict, words, duration)


# ---------------------------------------------------------------------------
# Subtle Local Transition SFX Synthesizer (no external files required)
# ---------------------------------------------------------------------------
def _build_sfx_track(plan: DirectorPlan, duration: float, out_wav: Path) -> bool:
    """Synthesizes subtle low-volume transition whooshes and pops aligned to scene cuts."""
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
        # Simple 2-pass moving average for soft warm air whoosh (not harsh white noise)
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
    # Attenuate gently so voice remains dominant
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
# TSX Generation + TypeScript Validation + Visual Judge
# ---------------------------------------------------------------------------
def _strip_code_fences(raw: str) -> str:
    m = re.search(r"```(?:tsx|typescript|ts|jsx)?\s*(.*?)```", raw, flags=re.S)
    return (m.group(1) if m else raw).strip()


def _check_tsc(hw: HardwareProfile) -> tuple[bool, str]:
    res = subprocess.run(
        [hw.npx_bin, "tsc", "--noEmit"],
        cwd=str(STUDIO_DIR),
        capture_output=True,
        text=True,
    )
    return res.returncode == 0, (res.stdout + "\n" + res.stderr).strip()


TEMPLATE_WRAPPER_TSX = """import React from "react";
import { StudioScene, StudioSceneProps } from "./StudioScenes";

export type GeneratedSceneProps = StudioSceneProps;

export const GeneratedScene: React.FC<GeneratedSceneProps> = (props) => {
  return <StudioScene {...props} />;
};
"""


def _generate_scenes_tsx(plan: DirectorPlan, hw: HardwareProfile, feedback: str = "") -> tuple[bool, str]:
    target = SRC_DIR / "GeneratedScenes.tsx"
    render_mode = os.environ.get("STUDIO_RENDER_MODE", "template").strip().lower()
    if render_mode != "custom":
        target.write_text(TEMPLATE_WRAPPER_TSX, encoding="utf-8")
        ok, err = _check_tsc(hw)
        if ok:
            _log("Deterministic StudioScenes template active (TSC OK).")
            return True, TEMPLATE_WRAPPER_TSX
        _log(f"StudioScenes TSC error ({err[:260]}); using fallback.")
        target.write_text(FALLBACK_GENERATED_TSX, encoding="utf-8")
        return False, FALLBACK_GENERATED_TSX

    visual_scenes = [s.model_dump(exclude={"words"}) for s in plan.scenes if s.layout != "full"]
    if not visual_scenes:
        target.write_text(FALLBACK_GENERATED_TSX, encoding="utf-8")
        return True, FALLBACK_GENERATED_TSX

    feedback_block = (
        f"\nملاحظات المراجع البصري (عالجها كلها بصرامة في النسخة الجديدة):\n{feedback}\n"
        if feedback
        else ""
    )
    plan_json = json.dumps(
        {"palette": plan.palette.model_dump(), "scenes": visual_scenes}, ensure_ascii=False, indent=2
    )
    prompt = (
        SCENE_CODER_PROMPT_TEMPLATE
        .replace("__PLAN_JSON__", plan_json)
        .replace("__FEEDBACK_BLOCK__", feedback_block)
        .replace("__STAGE_BOUNDS__", STAGE_BOUNDS_GUIDE)
    )

    _log("Generating bespoke 1080x1920 Motion Graphics TSX...")
    raw, _ = _llm_text_call(prompt, temperature=0.25)
    code = _strip_code_fences(raw)
    target.write_text(code, encoding="utf-8")

    for attempt in range(3):
        ok, err = _check_tsc(hw)
        code_no_comments = re.sub(r"//.*", "", code)
        if re.search(r"\b(?:localFrame|frame)\s*%", code_no_comments):
            ok = False
            err = (err + "\nLINT ERROR: Never use modulo (%) on localFrame/frame for bars or gauges. Use monotonic clamped anim(localFrame, start, end, 'out').").strip()
        if ok:
            _log("GeneratedScenes.tsx passed TypeScript check & animation lint.")
            return True, code
        if attempt == 2:
            break
        _log(f"Auto-fixing TSX compile error (attempt {attempt + 1}): {err[:220].replace(chr(10), ' ')}")
        fix_prompt = (
            "أصلح أخطاء TypeScript التالية في ملف `GeneratedScenes.tsx` وأعد إخراج الكود الكامل المعدّل داخل ```tsx ... ``` فقط:\n\n"
            f"الأخطاء:\n{err[:2500]}\n\nالكود الحالي:\n```tsx\n{code}\n```"
        )
        fixed_raw, _ = _llm_text_call(fix_prompt, temperature=0.1)
        code = _strip_code_fences(fixed_raw)
        target.write_text(code, encoding="utf-8")

    _log("Falling back to safe motion scene component.")
    target.write_text(FALLBACK_GENERATED_TSX, encoding="utf-8")
    return False, FALLBACK_GENERATED_TSX


def _visual_judge_and_refine(
    plan: DirectorPlan,
    props: dict[str, Any],
    props_file: Path,
    hw: HardwareProfile,
    cached_tsx: Path,
    fps: int = 30,
) -> None:
    if not _find_gemini_api_key():
        return
    visual_scenes = [s for s in plan.scenes if s.layout != "full"]
    if not visual_scenes:
        return

    # Sample entrance (+0.55s) AND late progression (up to 4 frames for 2x2 sheet)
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
        f"{s.id} ({s.layout}): " + " ".join(str(w.get("word", "")) for w in s.words)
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
                cwd=str(STUDIO_DIR),
                capture_output=True,
                text=True,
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

        judge_prompt = f"""You are a strict Motion Graphics Creative Director reviewing 4 preview frames (entrance + late frames) of a 9:16 (1080x1920) vertical video.
Spoken script reference per scene:
{transcript_ref}

Check 5 critical things (deduct >=15 points for any violation):
1. SPEAKER FACE FRAMING (in PiP circle & Split-Screen): Full head and eyes centered? Negative "face_y_shift" (-15..-22) if top of head is cut off; positive (+12) if excessive empty wall; else 0.
2. NO BLANK ENTRANCE: Main graphic card MUST already be visible in the early entrance frame (NOT an empty dark stage with just a title).
3. NO REGRESSED PROGRESS BAR: Bars/gauges must NOT jump backwards between earlier and later frames of the same scene.
4. FACTUAL & VERBATIM MATCH: Flag hallucinated numbers (GB/s, 85%), asymmetric comparison labels (e.g. FAST vs LOW Quality without HIGH Quality), or misquoted Arabic words vs the spoken script above.
5. GRAPHIC SCALE & STAGE FILL: Bold readable text (>=28px), ~75-85% visual balance, crisp RTL Arabic with clean English (no "ال" glued to English words).

Return ONLY JSON:
{{"score": <0-100>, "face_y_shift": <integer -25..25>, "issues": ["specific fix 1", "specific fix 2"]}}"""

        raw = _vision_call(judge_prompt, sheet)
        m = re.search(r"\{.*\}", raw, flags=re.S)
        if not m:
            return
        verdict = json.loads(m.group(0))
        score = int(verdict.get("score", 90))
        face_shift = int(verdict.get("face_y_shift", 0))
        issues = verdict.get("issues") or []
        if plan.scenes and plan.scenes[0].layout == "full_graphic":
            issues.append("Opening scene hides speaker behind full_graphic.")
            score = min(score, 80)
        total_dur = plan.scenes[-1].end if plan.scenes else 0.0
        if total_dur >= 10.0 and len({s.layout for s in plan.scenes if s.layout != "full"}) < 2:
            issues.append("Low visual layout diversity for clip >= 10s.")
            score = min(score, 82)
        _log(f"Visual Judge score: {score}/100 | face_y_shift: {face_shift} | issues: {issues}")

        if abs(face_shift) >= 4:
            cur_y = float(props.get("faceAnchor", {}).get("y", 42.0))
            new_y = round(max(18.0, min(60.0, cur_y + face_shift)), 1)
            props["faceAnchor"]["y"] = new_y
            props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
            _log(f"Auto-corrected faceAnchor.y: {cur_y}% -> {new_y}%")

        if score < 86 and issues and os.environ.get("STUDIO_RENDER_MODE", "template").strip().lower() == "custom":
            _log("Auto-upgrading visuals based on Judge feedback...")
            ok, tsx_code = _generate_scenes_tsx(plan, hw, feedback="\n".join(f"- {x}" for x in issues))
            if ok:
                cached_tsx.write_text(tsx_code, encoding="utf-8")
    except Exception as e:
        _log(f"Visual Judge skipped: {e}")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------
def render_reel(
    video_path: str,
    language: str = "ar",
    whisper_model: str = "auto",
    style_note: str = "",
    enhance_audio: bool = True,
    trim_silence: bool = True,
    enable_judge: bool = True,
    show_captions: bool = False,
    enable_sfx: bool = True,
    fps: int = 30,
    crf: int = 18,
    force_rebuild: bool = False,
    rerender_only: bool = False,
) -> dict[str, Any]:
    if not (STUDIO_DIR / "node_modules/remotion").exists():
        return {"status": "error", "message": f"Remotion is not installed in {STUDIO_DIR}"}

    hw = _detect_hardware()
    _log(
        f"Hardware: {hw.os_name} | CPU={hw.cpu_threads} | RAM_free={hw.ram_available_gb}GB | "
        f"GPU={hw.gpu_name} ({hw.gpu_vram_mb}MB) | Encoder={hw.video_encoder} | "
        f"Whisper={hw.whisper_device}/{hw.whisper_compute} | Concurrency={hw.remotion_concurrency}"
    )

    video = Path(video_path).expanduser().resolve()
    if not video.exists():
        return {"status": "error", "message": f"Video not found: {video}"}

    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    props_file = STUDIO_DIR / "props.json"
    out_video = _next_output_path(video, suffix="_STUDIO")
    fps = 60 if int(fps) >= 50 else 30

    # Fast path: re-render current props.json & GeneratedScenes.tsx without re-running Whisper/AI
    if rerender_only and props_file.exists() and (PUBLIC_DIR / "input.mp4").exists():
        _log(f"Re-rendering existing props.json -> {out_video.name}...")
        subprocess.run(
            [
                hw.npx_bin, "remotion", "render", "src/index.ts", "ReelVideo",
                str(out_video), f"--props={props_file}",
                f"--concurrency={hw.remotion_concurrency}",
                "--codec=h264", "--pixel-format=yuv420p", f"--crf={crf}", "--audio-codec=aac",
            ],
            cwd=str(STUDIO_DIR),
            check=True,
        )
        props = json.loads(props_file.read_text(encoding="utf-8"))
        return {
            "status": "ok",
            "mode": "rerender_only",
            "output_video": str(out_video),
            "duration_sec": round(int(props.get("durationInFrames", 300)) / max(1, int(props.get("fps", 30))), 2),
            "props_json": str(props_file),
        }

    # Build deterministic content-addressed cache folder
    vid_hash = _fast_file_hash(video)
    color_grade = os.environ.get("STUDIO_COLOR_GRADE", "studio_v2").strip().lower()
    render_mode = os.environ.get("STUDIO_RENDER_MODE", "template").strip().lower()
    proc_sig = _short_hash(f"t={trim_silence}|e={enhance_audio}|fps={fps}|cg={color_grade}")
    style_sig = _short_hash(f"v3.1|{render_mode}|{style_note.strip()}")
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
    cached_words = asr_cache_dir / f"words_proof_v31_{language}_{resolved_model}.json"
    cached_heard = asr_cache_dir / f"heard_v31_{language}_{resolved_model}.txt"
    cached_plan = cache_dir / f"plan_{language}_{resolved_model}_{style_sig}.json"
    cached_tsx = cache_dir / f"GeneratedScenes_{language}_{resolved_model}_{style_sig}.tsx"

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

    input_copy = PUBLIC_DIR / "input.mp4"
    shutil.copy2(cached_video, input_copy)
    duration = float(meta["duration"])

    # Stage 2: Face Anchor
    if not force_rebuild and cached_face.exists():
        face_anchor = json.loads(cached_face.read_text(encoding="utf-8"))
        _log(f"Cache hit: face_anchor={face_anchor}")
    else:
        face_anchor = _detect_face_anchor(cached_video, duration, hw)
        cached_face.write_text(json.dumps(face_anchor, indent=2), encoding="utf-8")

    # Stage 3: Transcription + Proofreading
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

    # Stage 4: Director Plan (Pydantic validated)
    if not force_rebuild and cached_plan.exists():
        plan = DirectorPlan.model_validate(json.loads(cached_plan.read_text(encoding="utf-8")))
        _log(f"Cache hit: director plan ({len(plan.scenes)} scenes).")
    else:
        plan = _direct_bespoke_plan(words, duration, style_note=style_note, heard_transcript=heard_transcript)
        cached_plan.write_text(json.dumps(plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")

    # Stage 5: Motion Graphics TSX
    if not force_rebuild and cached_tsx.exists():
        _log("Cache hit: GeneratedScenes.tsx.")
        (SRC_DIR / "GeneratedScenes.tsx").write_text(cached_tsx.read_text(encoding="utf-8"), encoding="utf-8")
        ok, err = _check_tsc(hw)
        if not ok:
            _log(f"Cached TSX failed tsc; regenerating ({err[:180]})...")
            ok, tsx_code = _generate_scenes_tsx(plan, hw)
            if ok:
                cached_tsx.write_text(tsx_code, encoding="utf-8")
    else:
        ok, tsx_code = _generate_scenes_tsx(plan, hw)
        if ok:
            cached_tsx.write_text(tsx_code, encoding="utf-8")

    # Stage 6: Optional Subtle SFX & BGM
    sfx_file = ""
    if enable_sfx:
        sfx_path = PUBLIC_DIR / "sfx.wav"
        if _build_sfx_track(plan, duration, sfx_path):
            sfx_file = "sfx.wav"
    bgm_file = "bgm.mp3" if (PUBLIC_DIR / "bgm.mp3").exists() else ""

    props = {
        "videoFile": "input.mp4",
        "bgmFile": bgm_file,
        "sfxFile": sfx_file,
        "fps": fps,
        "sourceWidth": int(meta["width"]),
        "sourceHeight": int(meta["height"]),
        "faceAnchor": face_anchor,
        "palette": plan.palette.model_dump(),
        "keywords": plan.keywords,
        "showCaptions": show_captions,
        "durationInFrames": max(30, int(round(duration * fps))),
        "words": words,
        "scenes": [s.model_dump() for s in plan.scenes],
    }
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")
    (cache_dir / "props.json").write_text(json.dumps(props, ensure_ascii=False, indent=2), encoding="utf-8")

    # Stage 7: Visual Judge QA
    if enable_judge:
        _visual_judge_and_refine(plan, props, props_file, hw, cached_tsx, fps=fps)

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
        cwd=str(STUDIO_DIR),
        check=True,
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
        "cache_dir": str(cache_dir),
        "props_json": str(props_file),
    }


def _build_cli() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NovaShell Video Studio Engine v2")
    p.add_argument("video_path", nargs="?", default="", help="Path to source video")
    p.add_argument("--language", default="ar")
    p.add_argument("--whisper-model", default="auto", help="auto|tiny|base|small|medium|large-v3-turbo")
    p.add_argument("--style-note", default="")
    p.add_argument("--fps", type=int, default=30, choices=[30, 60])
    p.add_argument("--crf", type=int, default=18)
    p.add_argument("--enhance-audio", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--trim-silence", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-judge", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--show-captions", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--enable-sfx", default=True, action=argparse.BooleanOptionalAction)
    p.add_argument("--force-rebuild", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--rerender-only", default=False, action=argparse.BooleanOptionalAction)
    p.add_argument("--probe-only", action="store_true", help="Print detected hardware profile and exit")
    return p


if __name__ == "__main__":
    args = _build_cli().parse_args()
    if args.probe_only:
        hw_info = asdict(_detect_hardware())
        print(json.dumps(hw_info, indent=2))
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
            enhance_audio=args.enhance_audio,
            trim_silence=args.trim_silence,
            enable_judge=args.enable_judge,
            show_captions=args.show_captions,
            enable_sfx=args.enable_sfx,
            fps=args.fps,
            crf=args.crf,
            force_rebuild=args.force_rebuild,
            rerender_only=args.rerender_only,
        )
        print(RESULT_MARKER + json.dumps(res, ensure_ascii=False), flush=True)
    except Exception as exc:
        print(RESULT_MARKER + json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), flush=True)
        sys.exit(1)
