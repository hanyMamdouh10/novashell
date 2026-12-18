#!/usr/bin/env python3
"""
NovaShell Studio v8.0 — Layer 0: Smart Take Cleaner
Detects false starts, repeated takes, and heavy filler stutters from word-level
timestamps, keeps only the cleanest final delivery, and cuts cleanly via FFmpeg.
"""
from __future__ import annotations

import argparse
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
import wave
from pathlib import Path
from typing import Any

import numpy as np

_NOVA_HOME = Path.home() / ".novashell"
VALID_REASONS = {"false_start", "repeated_take", "filler_stutter", "off_mic_noise"}


def _log(msg: str) -> None:
    print(f"[take_cleaner] {msg}", flush=True)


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


def _llm_json_call(prompt: str) -> dict[str, Any]:
    api_key = _find_gemini_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not found.")
    model = os.environ.get("GEMINI_STUDIO_MODEL", "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 4096,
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
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            if cands:
                parts = cands[0].get("content", {}).get("parts", [])
                txt = "\n".join(p["text"] for p in parts if p.get("text") and not p.get("thought")).strip()
                parsed = _safe_json_loads(txt)
                if parsed:
                    return parsed
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            if e.code in (429, 500, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            break
        except Exception as e:
            last_err = str(e)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Gemini take analysis failed: {last_err}")


def _probe_duration(video_path: Path) -> float:
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(video_path)],
        text=True,
    ).strip()
    return round(float(out), 3)


def _quick_transcribe(video_path: Path, language: str = "ar", model_name: str = "small") -> list[dict[str, Any]]:
    from faster_whisper import WhisperModel

    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    device, compute = "cpu", "int8"
    try:
        import ctranslate2
        if int(ctranslate2.get_cuda_device_count()) > 0:
            device, compute = "cuda", "float16"
            if model_name == "small":
                model_name = "large-v3-turbo"
    except Exception:
        pass

    _log(f"Transcribing raw footage ({model_name} on {device})...")
    model = WhisperModel(model_name, device=device, compute_type=compute)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = Path(tf.name)
    try:
        subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-i", str(video_path), "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", "-f", "wav", str(wav_path)],
            check=True,
        )
        with wave.open(str(wav_path), "rb") as wf:
            audio_np = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        segs, _ = model.transcribe(audio_np, language=language or None, word_timestamps=True, vad_filter=True, beam_size=5)
        return [
            {"word": w.word.strip(), "start": round(float(w.start), 2), "end": round(float(w.end), 2)}
            for seg in segs
            for w in (seg.words or [])
            if w.word.strip()
        ]
    finally:
        wav_path.unlink(missing_ok=True)


def detect_bad_takes(
    words: list[dict[str, Any]],
    duration: float,
    aggressive: bool = False,
) -> dict[str, Any]:
    """
    Analyzes word-level timestamps and returns validated cut segments and keep intervals.
    Very conservative by default: only removes clear mistakes, false starts, or duplicate takes.
    """
    if not words or duration < 3.0:
        return {"cuts": [], "keep": [(0.0, duration)], "saved_sec": 0.0, "summary": "No speech words to analyze."}

    indexed_lines = [
        f"{i}|[{w['start']:.2f}-{w['end']:.2f}] {w['word']}"
        for i, w in enumerate(words)
    ]
    strictness = (
        "كن نشطاً في تنظيف الحشو اللفظي الزائد والتكرارات غير الضرورية."
        if aggressive
        else "كن محافظاً جداً: لا تقص أبداً جملة صحيحة أو تأكيداً بلاغياً مقصوداً! قص فقط الغلطات الواضحة والإعادات (Retakes) والتلعثم الصريح."
    )

    prompt = f"""أنت مونتير A-Roll محترف تنظف فيديو خام (Raw Footage) من غلطات التسجيل قبل المونتاج.
مدة الفيديو: {duration:.2f} ثانية.
{strictness}

الكلمات المرقمة بتوقيتاتها (index|[start-end] word):
{chr(10).join(indexed_lines[:1200])}

المطلوب تحديد المقاطع التي يجب **حذفها** فقط في الحالات التالية:
1. `false_start`: بدأ المتحدث جملة ثم توقف أو أخطأ فيها وأعاد بدايتها مرة أخرى (احذف المحاولة الأولى الفاشلة فقط).
2. `repeated_take`: أعاد المتحدث نفس الجملة بالكامل لتحسين الإلقاء (احذف الـ Take الأولى واحتفظ بالأخيرة الأنضف).
3. `filler_stutter`: تلعثم صريح أو كلمات حشو متكررة بلا معنى (مثل "آآه.. يعني.. ثواني.. استنى") استمرت أكثر من 0.4 ثانية.

ممنوع منعاً باتاً:
- حذف التكرار البلاغي المقصود للشرح (مثل "مهمة، طبعاً مهمة" أو "يفكر، يعني يفكر كويس").
- حذف كلمة واحدة وسط جملة متصلة بسلاسة مما يفسد الصوت.
- إذا كان الفيديو نظيفاً أصلاً ولا توجد غلطات تسجيل حقيقية، أرجع `"cuts": []` بكل صراحة!

أخرج JSON Object واحد فقط:
{{
  "cuts": [
    {{
      "start_idx": 12,
      "end_idx": 17,
      "reason": "false_start|repeated_take|filler_stutter",
      "explanation": "سبب قصير بالعربية",
      "text": "الكلمات المحذوفة"
    }}
  ],
  "summary": "ملخص من جملة واحدة لحالة الفيديو الخام"
}}"""

    raw = _llm_json_call(prompt)
    raw_cuts = raw.get("cuts") if isinstance(raw.get("cuts"), list) else []

    # Resolve word indices -> exact timestamps with safe margins
    intervals: list[dict[str, Any]] = []
    n_words = len(words)
    for c in raw_cuts:
        if not isinstance(c, dict):
            continue
        try:
            si = max(0, min(n_words - 1, int(c["start_idx"])))
            ei = max(si, min(n_words - 1, int(c["end_idx"])))
        except Exception:
            continue

        # Trim safely inside the pause gap around [si..ei] so adjacent valid words never clip
        w_start = float(words[si]["start"])
        w_end = float(words[ei]["end"])
        prev_end = float(words[si - 1]["end"]) if si > 0 else 0.0
        next_start = float(words[ei + 1]["start"]) if ei + 1 < n_words else duration

        cut_s = max(prev_end + 0.04, w_start - 0.04) if si > 0 else max(0.0, w_start - 0.02)
        cut_e = min(next_start - 0.04, w_end + 0.04) if ei + 1 < n_words else min(duration, w_end + 0.02)
        if cut_e - cut_s < 0.28:
            continue

        reason = str(c.get("reason", "false_start")).strip().lower()
        if reason not in VALID_REASONS:
            reason = "false_start"
        excerpt = " ".join(str(words[k]["word"]) for k in range(si, ei + 1))
        intervals.append(
            {
                "start": round(cut_s, 2),
                "end": round(cut_e, 2),
                "start_idx": si,
                "end_idx": ei,
                "reason": reason,
                "explanation": str(c.get("explanation", "")).strip()[:120],
                "text": excerpt[:120],
            }
        )

    # Sort & merge overlapping cuts
    intervals.sort(key=lambda x: x["start"])
    merged_cuts: list[dict[str, Any]] = []
    for item in intervals:
        if merged_cuts and item["start"] <= merged_cuts[-1]["end"] + 0.15:
            merged_cuts[-1]["end"] = max(merged_cuts[-1]["end"], item["end"])
            merged_cuts[-1]["end_idx"] = max(merged_cuts[-1]["end_idx"], item["end_idx"])
            merged_cuts[-1]["text"] = (merged_cuts[-1]["text"] + " " + item["text"]).strip()[:140]
        else:
            merged_cuts.append(item)

    # Safety guardrail: never auto-delete > 45% of video unless --aggressive
    max_cut_ratio = 0.65 if aggressive else 0.45
    total_cut = sum(c["end"] - c["start"] for c in merged_cuts)
    if total_cut > duration * max_cut_ratio:
        _log(f"Safety guard triggered ({total_cut:.1f}s > {int(max_cut_ratio*100)}% of video) — keeping original intact.")
        return {
            "cuts": [],
            "keep": [(0.0, round(duration, 3))],
            "saved_sec": 0.0,
            "summary": "Safety guardrail skipped overly aggressive cuts.",
        }

    # Build complementary keep intervals
    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for c in merged_cuts:
        if c["start"] > cursor + 0.12:
            keep.append((round(cursor, 3), round(c["start"], 3)))
        cursor = max(cursor, c["end"])
    if duration > cursor + 0.12:
        keep.append((round(cursor, 3), round(duration, 3)))

    if not keep:
        keep = [(0.0, round(duration, 3))]
        merged_cuts = []

    return {
        "cuts": merged_cuts,
        "keep": keep,
        "saved_sec": round(sum(c["end"] - c["start"] for c in merged_cuts), 2),
        "summary": str(raw.get("summary", "")).strip()[:200],
    }


def apply_take_cuts(
    src_video: Path,
    dst_video: Path,
    keep_intervals: list[tuple[float, float]],
    ffmpeg_bin: str = "ffmpeg",
    use_nvenc: bool = False,
) -> bool:
    """Renders seamless cut video from keep_intervals using frame-accurate segment cuts."""
    if not keep_intervals:
        return False
    if len(keep_intervals) == 1 and keep_intervals[0][0] <= 0.05:
        shutil.copy2(src_video, dst_video)
        return True

    v_args = (
        ["-c:v", "h264_nvenc", "-preset", "p5", "-cq", "18", "-b:v", "0"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "fast", "-crf", "18"]
    )
    seg_dir = Path(tempfile.mkdtemp(prefix="nova_takes_"))
    try:
        seg_files: list[Path] = []
        for idx, (s, e) in enumerate(keep_intervals):
            dur = max(0.12, e - s)
            seg_out = seg_dir / f"keep_{idx:04d}.mp4"
            pre = max(0.0, s - 1.5)
            post = s - pre
            # 20ms micro audio fade at edges prevents any click/pop between joined takes
            fade_out_st = max(0.0, dur - 0.025)
            af = f"aresample=async=1:first_pts=0,afade=t=in:st=0:d=0.02,afade=t=out:st={fade_out_st:.3f}:d=0.025"

            cmd = [
                ffmpeg_bin, "-y", "-v", "error",
                "-ss", f"{pre:.3f}", "-i", str(src_video),
                "-ss", f"{post:.3f}", "-t", f"{dur:.3f}",
                "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p",
                "-af", af, *v_args,
                "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
                str(seg_out),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0 and use_nvenc:
                cmd_cpu = [x for x in cmd if x not in ("h264_nvenc", "p5", "-cq", "18", "-b:v", "0")]
                idx_cv = cmd_cpu.index("-c:v")
                cmd_cpu[idx_cv : idx_cv + 1] = ["-c:v", "libx264", "-preset", "fast", "-crf", "18"]
                r = subprocess.run(cmd_cpu, capture_output=True, text=True)
            if r.returncode != 0 or not seg_out.exists():
                raise RuntimeError(f"Segment {idx} failed: {r.stderr[-250:]}")
            seg_files.append(seg_out)

        list_file = seg_dir / "concat.txt"
        list_file.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files), encoding="utf-8")
        res = subprocess.run(
            [
                ffmpeg_bin, "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-c", "copy", "-movflags", "+faststart", str(dst_video),
            ],
            capture_output=True,
            text=True,
        )
        return res.returncode == 0 and dst_video.exists()
    finally:
        shutil.rmtree(seg_dir, ignore_errors=True)


def _print_report(video_path: Path, duration: float, plan: dict[str, Any]) -> None:
    cuts = plan["cuts"]
    print("\n" + "=" * 74)
    print(f"  SMART TAKE CLEANER REPORT — {video_path.name} ({duration:.2f}s)")
    print("=" * 74)
    if plan.get("summary"):
        print(f"  Summary : {plan['summary']}")
    if not cuts:
        print("  Result  : Clean delivery! Zero false starts or bad takes detected.")
    else:
        print(f"  Cuts    : {len(cuts)} bad take(s) -> saves {plan['saved_sec']:.2f}s ({duration - plan['saved_sec']:.2f}s final)\n")
        for i, c in enumerate(cuts, 1):
            print(f"  [{i}] CUT {c['start']:5.2f}s -> {c['end']:5.2f}s ({c['end']-c['start']:.2f}s) | {c['reason']}")
            print(f"      Text  : \"{c['text']}\"")
            if c.get("explanation"):
                print(f"      Reason: {c['explanation']}")
    print("=" * 74 + "\n", flush=True)


def main() -> None:
    p = argparse.ArgumentParser(description="NovaShell Smart Take Cleaner (v8.0)")
    p.add_argument("video_path")
    p.add_argument("--words-json", default="", help="Optional cached words JSON path to skip Whisper")
    p.add_argument("--language", default="ar")
    p.add_argument("--whisper-model", default="small")
    p.add_argument("--aggressive", action="store_true")
    p.add_argument("--apply", action="store_true", help="Actually export *_CLEAN.mp4 (default is safe dry-run)")
    args = p.parse_args()

    vid = Path(args.video_path).expanduser().resolve()
    if not vid.exists():
        print(f"Video not found: {vid}", file=sys.stderr)
        sys.exit(2)

    dur = _probe_duration(vid)
    if args.words_json and Path(args.words_json).exists():
        words = json.loads(Path(args.words_json).read_text(encoding="utf-8"))
        _log(f"Loaded {len(words)} cached words from {args.words_json}")
    else:
        words = _quick_transcribe(vid, language=args.language, model_name=args.whisper_model)

    plan = detect_bad_takes(words, dur, aggressive=args.aggressive)
    _print_report(vid, dur, plan)

    if args.apply and plan["cuts"]:
        out_vid = vid.with_name(f"{vid.stem}_CLEAN.mp4")
        _log(f"Applying {len(plan['cuts'])} cut(s) -> {out_vid.name}...")
        ok = apply_take_cuts(vid, out_vid, plan["keep"])
        if ok:
            _log(f"Done! Clean video saved to: {out_vid}")
        else:
            _log("Failed to apply cuts.")
            sys.exit(1)


if __name__ == "__main__":
    main()
