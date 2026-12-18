#!/usr/bin/env python3
"""
NovaShell Studio v8.0 — Packaging Engine
Generates ready-to-publish assets alongside every rendered video:
1. *_PUBLISH.md  -> 3 click-worthy Arabic/English titles, description, timestamps/chapters & hashtags
2. *_THUMBNAIL.png -> Picks the sharpest speaker frame via OpenCV Laplacian variance and renders
                      a clean 1280x720 YouTube thumbnail with a bold Arabic/English hook
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

_NOVA_HOME = Path.home() / ".novashell"


def _log(msg: str) -> None:
    print(f"[packaging] {msg}", flush=True)


def _find_gemini_key() -> str:
    for var in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(var, "").strip()
        if val:
            return val
    for env_file in (_NOVA_HOME / ".env", Path.home() / "novashell/.env", Path.home() / ".env"):
        if env_file.exists():
            m = re.search(
                r"(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*[\"']?([^\s\"'#]+)",
                env_file.read_text(encoding="utf-8", errors="ignore"),
            )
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


def _llm_json(prompt: str) -> dict[str, Any]:
    api_key = _find_gemini_key()
    if not api_key:
        return {}
    model = os.environ.get("GEMINI_STUDIO_MODEL", "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.35, "maxOutputTokens": 2048, "responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    for attempt in range(3):
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            if cands:
                parts = cands[0].get("content", {}).get("parts", [])
                txt = "\n".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
                parsed = _safe_json_loads(txt)
                if parsed:
                    return parsed
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            break
        except Exception:
            time.sleep(2 * (attempt + 1))
    return {}


def _fmt_ts(sec: float) -> str:
    s = max(0, int(round(sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def _extract_best_frame(video_path: Path, out_jpg: Path) -> bool:
    """Picks the sharpest, face-present frame from the raw video using OpenCV."""
    try:
        import cv2
    except Exception:
        return False
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return False
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur = total_frames / max(1.0, fps)
    xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    haar = cv2.CascadeClassifier(str(xml)) if xml.exists() else None

    best_score, best_frame = -1.0, None
    try:
        for ratio in (0.12, 0.24, 0.36, 0.48, 0.62, 0.76, 0.88):
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.2, dur * ratio) * 1000.0)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            face_bonus = 1.0
            if haar is not None:
                faces = haar.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(64, 64))
                if len(faces) > 0:
                    face_bonus = 2.0
            score = sharpness * face_bonus
            if score > best_score:
                best_score, best_frame = score, frame.copy()
        if best_frame is not None:
            resized = cv2.resize(best_frame, (1280, 720), interpolation=cv2.INTER_AREA)
            cv2.imwrite(str(out_jpg), resized, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            return True
    finally:
        cap.release()
    return False


def _render_thumbnail_png(raw_frame: Path, out_png: Path, hook_text: str, accent_hex: str = "#f59e0b") -> bool:
    """Applies a clean cinematic lower gradient + bold hook text via Pillow (with Arabic shaping if available)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return False

    img = Image.open(raw_frame).convert("RGBA")
    w, h = img.size

    # Cinematic bottom vignette gradient for crisp text contrast
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_ov = ImageDraw.Draw(overlay)
    for y in range(int(h * 0.42), h):
        t = max(0.0, (y - h * 0.42) / max(1.0, h * 0.58))
        alpha = int(min(225, (t ** 1.45) * 225))
        draw_ov.line([(0, y), (w, y)], fill=(7, 11, 20, alpha))
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    # Shape Arabic text cleanly if arabic_reshaper & python-bidi are installed
    display_text = hook_text.strip()
    if re.search(r"[\u0600-\u06FF]", display_text):
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            display_text = get_display(arabic_reshaper.reshape(display_text))
        except Exception:
            pass

    font_candidates = [
        _NOVA_HOME / "video_studio/public/fonts/NotoSansArabic-Bold.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    font_path = next((str(p) for p in font_candidates if p.exists()), None)
    font = ImageFont.truetype(font_path, 86) if font_path else ImageFont.load_default()

    bbox = draw.textbbox((0, 0), display_text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = max(48, (w - tw) // 2)
    ty = h - th - 76

    # Shadow + crisp white text + accent bar
    draw.text((tx + 4, ty + 6), display_text, font=font, fill=(0, 0, 0, 220))
    draw.text((tx, ty), display_text, font=font, fill=(255, 255, 255, 255))

    ah = accent_hex.lstrip("#")
    rgb = tuple(int(ah[i : i + 2], 16) for i in (0, 2, 4)) if len(ah) == 6 else (245, 158, 11)
    bar_w = min(340, max(120, tw // 2))
    bx = (w - bar_w) // 2
    draw.rounded_rectangle([bx, ty + th + 16, bx + bar_w, ty + th + 26], radius=5, fill=(*rgb, 255))

    img.convert("RGB").save(out_png, "PNG")
    return True


def generate_publish_package(
    source_video: Path,
    output_base: Path,
    transcript: str,
    scenes: list[dict[str, Any]],
    accent_hex: str = "#f59e0b",
) -> dict[str, str]:
    """Generates *_PUBLISH.md and *_THUMBNAIL.png next to the rendered video."""
    chapters = []
    for sc in scenes:
        title = str(sc.get("title", "")).strip()
        if title and sc.get("layout") != "full":
            chapters.append(f"{_fmt_ts(float(sc.get('start', 0)))} - {title}")
    if not chapters:
        chapters = ["00:00 - المقدمة"]
    elif not chapters[0].startswith("00:00"):
        chapters.insert(0, "00:00 - المقدمة")

    prompt = f"""أنت خبير نمو قنوات تقنية (YouTube & Reels Packaging).
بناءً على النص التالي من الفيديو:
"{transcript[:3500]}"

أخرج JSON Object واحد فقط يحتوي على:
{{
  "thumbnail_hook": "2 إلى 3 كلمات قوية جداً للـ Thumbnail (عربي أو إنجليزي قصير)",
  "titles": ["عنوان 1 جذاب وواضح", "عنوان 2 بزاوية فضول", "عنوان 3 مباشر وتقني"],
  "description": "وصف قصير من 2-3 سطور بالعربية يشرح قيمة الفيديو",
  "hashtags": ["#tag1", "#tag2", "#tag3", "#tag4", "#tag5"]
}}"""

    meta = _llm_json(prompt)
    hook = str(meta.get("thumbnail_hook") or (scenes[1].get("title") if len(scenes) > 1 else "ملخص سريع")).strip()[:36]
    titles = meta.get("titles") if isinstance(meta.get("titles"), list) and meta.get("titles") else [hook]
    desc = str(meta.get("description") or "").strip()
    tags = " ".join(str(t) for t in (meta.get("hashtags") or ["#Tech", "#Cloud", "#Programming"])[:8])

    md_path = output_base.with_name(f"{output_base.stem}_PUBLISH.md")
    md_lines = [
        f"# Publish Package — {output_base.name}",
        "",
        "## Suggested Titles",
        *[f"{i}. {t}" for i, t in enumerate(titles[:3], 1)],
        "",
        "## Thumbnail Hook",
        f"`{hook}`",
        "",
        "## Description",
        desc or "ملخص تقني عملي.",
        "",
        "## Chapters",
        *chapters,
        "",
        "## Hashtags",
        tags,
        "",
    ]
    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    _log(f"Saved publish metadata: {md_path.name}")

    thumb_path = output_base.with_name(f"{output_base.stem}_THUMBNAIL.png")
    tmp_jpg = output_base.with_name(f".{output_base.stem}_rawframe.jpg")
    thumb_ok = False
    try:
        if _extract_best_frame(source_video, tmp_jpg):
            thumb_ok = _render_thumbnail_png(tmp_jpg, thumb_path, hook, accent_hex=accent_hex)
            if thumb_ok:
                _log(f"Saved thumbnail: {thumb_path.name}")
    finally:
        tmp_jpg.unlink(missing_ok=True)

    return {
        "publish_md": str(md_path),
        "thumbnail_png": str(thumb_path) if thumb_ok else "",
        "thumbnail_hook": hook,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="NovaShell Packaging Engine (v8.0)")
    p.add_argument("video_path")
    p.add_argument("--props-json", default=str(_NOVA_HOME / "video_studio/props.json"))
    args = p.parse_args()

    vid = Path(args.video_path).expanduser().resolve()
    props_p = Path(args.props_json).expanduser().resolve()
    props = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else {}
    words = props.get("words") or []
    transcript = " ".join(str(w.get("word", "")) for w in words)
    scenes = props.get("scenes") or []
    accent = str((props.get("palette") or {}).get("accent") or "#f59e0b")

    res = generate_publish_package(vid, vid, transcript, scenes, accent_hex=accent)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
