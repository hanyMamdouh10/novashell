#!/usr/bin/env python3
"""
NovaShell Studio v7.0 — Layer 1: Spatial Frame Analyzer ("Eye of the Editor")
Inspects a real frame from the video via Gemini Vision to detect:
- Speaker position & busy visual obstacles (microphones, monitors, logos, clutter)
- Ranked clean negative-space zones for callouts / kinetic stamps / lower-thirds
- Best side for floating side_card without colliding with speaker or gear
- Harmonious accent colors derived from the real lighting & wardrobe
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

_NOVA_HOME = Path.home() / ".novashell"
VALID_ZONES = ("top_left", "top_right", "bottom_left", "bottom_right", "left_mid", "right_mid")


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


def _default_spatial_map(aspect: str = "16:9") -> dict[str, Any]:
    return {
        "speaker_position": "center",
        "obstacles": [],
        "safe_callout_zones": ["top_right", "top_left", "bottom_left"],
        "best_side_card": "left",
        "dominant_colors": ["#0f172a", "#1e293b"],
        "suggested_accents": ["#38bdf8", "#34d399"],
        "lighting_mood": "neutral studio",
        "framing_notes": f"Default spatial fallback ({aspect}).",
    }


def _extract_reference_frame(video_path: Path, out_jpg: Path, ffmpeg_bin: str = "ffmpeg") -> None:
    ffprobe_bin = shutil.which("ffprobe") or "ffprobe"
    dur = 10.0
    try:
        raw = subprocess.check_output(
            [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video_path)],
            text=True,
            timeout=10,
        ).strip()
        dur = max(1.0, float(raw))
    except Exception:
        pass
    seek_t = min(max(0.8, dur * 0.28), max(0.8, dur - 0.5))
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-v", "error",
            "-ss", f"{seek_t:.2f}", "-i", str(video_path),
            "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", "-q:v", "3",
            str(out_jpg),
        ],
        check=True,
    )


def _vision_json_rest(prompt: str, image_path: Path, api_key: str) -> dict[str, Any]:
    model = os.environ.get("GEMINI_VISION_MODEL", "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = json.dumps(
        {
            "contents": [
                {
                    "parts": [
                        {"inlineData": {"mimeType": "image/jpeg", "data": b64}},
                        {"text": prompt},
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")

    last_err = ""
    for attempt in range(3):
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            if cands:
                parts = cands[0].get("content", {}).get("parts", [])
                txt = "\n".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
                if txt:
                    try:
                        return json.loads(txt)
                    except Exception:
                        m = re.search(r"\{.*\}", txt, flags=re.S)
                        if m:
                            return json.loads(m.group(0))
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code in (429, 500, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            break
        except Exception as e:
            last_err = str(e)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Spatial Vision call failed: {last_err}")


def _sanitize_hex_list(items: Any, fallback: list[str]) -> list[str]:
    valid = [str(x).strip() for x in (items or []) if re.match(r"^#[0-9a-fA-F]{6}$", str(x).strip())]
    return valid[:2] if len(valid) >= 2 else fallback


def analyze_frame_space(
    video_path: Path,
    cache_path: Path | None = None,
    ffmpeg_bin: str = "ffmpeg",
    force: bool = False,
) -> dict[str, Any]:
    """Analyzes a video's visual composition and returns a sanitized spatial map."""
    if not force and cache_path and cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    api_key = _find_gemini_key()
    if not api_key or not video_path.exists():
        return _default_spatial_map()

    prompt = """You are a senior video editor inspecting a talking-head frame BEFORE placing any motion graphics.
Analyze the frame's visual space carefully:
1. Where is the speaker's head/body located? (`left`, `center`, or `right`)
2. List EVERY prominent foreground/background obstacle that graphics MUST NOT cover (e.g., studio microphone arm, boom mic, bright lamp, monitor, existing on-screen text/logo, trophy/plaque). Specify its zone from: `top_left`, `top_right`, `bottom_left`, `bottom_right`, `left_mid`, `right_mid`.
3. Rank the cleanest, least cluttered negative-space zones (`safe_callout_zones`, 2 to 4 zones from the list above) where a sleek floating text stamp or lower-third looks super clean and NEVER overlaps the speaker's face or microphone.
4. Choose `best_side_card`: `"left"` or `"right"` — the better half to place a floating side card (remembering we gently shift the speaker to the opposite side when the side card opens).
5. Extract 2 `dominant_colors` (hex) from the room/wardrobe and propose 2 `suggested_accents` (bright, high-contrast hex colors that look cinematic on dark translucent glass and harmonize with the speaker's clothes/room).
6. Write a 1-sentence `framing_notes` explaining what you saw (e.g., "Boom mic sits on bottom-left; top-right wall is clean negative space").

Return ONLY JSON:
{
  "speaker_position": "center|left|right",
  "obstacles": [{"label": "microphone", "zone": "bottom_left", "severity": "high|medium"}],
  "safe_callout_zones": ["top_right", "top_left", "bottom_right"],
  "best_side_card": "left|right",
  "dominant_colors": ["#1e293b", "#b91c1c"],
  "suggested_accents": ["#f59e0b", "#38bdf8"],
  "lighting_mood": "warm studio|cool tech|neutral daylight",
  "framing_notes": "..."
}"""

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
        jpg = Path(tf.name)
    try:
        _extract_reference_frame(video_path, jpg, ffmpeg_bin=ffmpeg_bin)
        raw = _vision_json_rest(prompt, jpg, api_key)
    except Exception as e:
        print(f"[spatial_analyzer] Fallback used: {e}", file=sys.stderr)
        return _default_spatial_map()
    finally:
        jpg.unlink(missing_ok=True)

    sp_pos = str(raw.get("speaker_position", "center")).strip().lower()
    if sp_pos not in ("left", "center", "right"):
        sp_pos = "center"

    obstacles = []
    blocked_high = set()
    for ob in (raw.get("obstacles") or [])[:6]:
        if not isinstance(ob, dict):
            continue
        z = str(ob.get("zone", "")).strip().lower()
        sev = str(ob.get("severity", "medium")).strip().lower()
        lbl = str(ob.get("label", "")).strip()[:40]
        if z in VALID_ZONES and lbl:
            obstacles.append({"label": lbl, "zone": z, "severity": "high" if sev == "high" else "medium"})
            if sev == "high":
                blocked_high.add(z)

    safe_zones = [
        str(z).strip().lower()
        for z in (raw.get("safe_callout_zones") or [])
        if str(z).strip().lower() in VALID_ZONES and str(z).strip().lower() not in blocked_high
    ]
    if not safe_zones:
        safe_zones = [z for z in ("top_right", "top_left", "bottom_right", "bottom_left") if z not in blocked_high] or ["top_right"]

    best_side = str(raw.get("best_side_card", "left")).strip().lower()
    if best_side not in ("left", "right"):
        best_side = "right" if sp_pos == "left" else "left"

    result = {
        "speaker_position": sp_pos,
        "obstacles": obstacles,
        "safe_callout_zones": safe_zones[:4],
        "best_side_card": best_side,
        "dominant_colors": _sanitize_hex_list(raw.get("dominant_colors"), ["#0f172a", "#1e293b"]),
        "suggested_accents": _sanitize_hex_list(raw.get("suggested_accents"), ["#38bdf8", "#34d399"]),
        "lighting_mood": str(raw.get("lighting_mood", "neutral studio")).strip()[:40],
        "framing_notes": str(raw.get("framing_notes", "")).strip()[:200],
    }

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: spatial_analyzer.py <video_path>")
        sys.exit(2)
    res = analyze_frame_space(Path(sys.argv[1]).expanduser().resolve(), force=True)
    print(json.dumps(res, ensure_ascii=False, indent=2))
