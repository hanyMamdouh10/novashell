import json
import subprocess
import sys
from pathlib import Path
from novashell.plugins import nova_tool

_NOVA_HOME = Path.home() / ".novashell"
_ENGINE_PATH = _NOVA_HOME / "core" / "video_studio_engine.py"
_RESULT_MARKER = "__NOVA_RESULT__:"


def _studio_python() -> Path | None:
    for rel in ("video_studio/.venv/bin/python", "video_studio/.venv/Scripts/python.exe"):
        cand = _NOVA_HOME / rel
        if cand.exists():
            return cand
    return None


@nova_tool(read_only=False)
def video_studio_create_reel(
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
    enable_outro: bool = True,
    fps: int = 30,
    force_rebuild: bool = False,
    rerender_only: bool = False,
    plan_only: bool = False,
    auto_clip: bool = False,
    auto_clip_count: int = 1,
    assets: list[str] | None = None,
) -> dict:
    """Autonomously edits a raw video into a studio-grade 9:16 1080x1920 MP4 using hardware-aware faster-whisper, per-scene dynamic face tracking, 8 deterministic Remotion templates (compare, status_focus, steps_flow, concept_grid, code_terminal, architecture_flow, stat_hero, image_showcase), --plan-only preview, --auto-clip from long videos, brand.json identity + Outro CTA, auto-ducked BGM, and Visual Judge QA."""
    py = _studio_python()
    if py and _ENGINE_PATH.exists():
        cmd = [
            str(py), str(_ENGINE_PATH), video_path,
            "--language", language,
            "--whisper-model", whisper_model,
            "--style-note", style_note,
            "--brand-handle", brand_handle,
            "--fps", str(60 if int(fps) >= 50 else 30),
            "--enhance-audio" if enhance_audio else "--no-enhance-audio",
            "--trim-silence" if trim_silence else "--no-trim-silence",
            "--enable-judge" if enable_judge else "--no-enable-judge",
            "--show-captions" if show_captions else "--no-show-captions",
            "--enable-sfx" if enable_sfx else "--no-enable-sfx",
            "--outro" if enable_outro else "--no-outro",
            "--force-rebuild" if force_rebuild else "--no-force-rebuild",
            "--rerender-only" if rerender_only else "--no-rerender-only",
            "--plan-only" if plan_only else "--no-plan-only",
            "--auto-clip" if auto_clip else "--no-auto-clip",
            "--auto-clip-count", str(max(1, int(auto_clip_count))),
        ]
        if assets:
            cmd += ["--assets", *assets]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        for line in reversed(proc.stdout.splitlines()):
            if line.startswith(_RESULT_MARKER):
                return json.loads(line[len(_RESULT_MARKER):])
        if proc.returncode != 0:
            tail = (proc.stderr or proc.stdout)[-800:].strip()
            return {"status": "error", "message": tail or f"Engine exited with code {proc.returncode}"}
        return {"status": "ok", "output": proc.stdout[-800:].strip()}

    if str(_NOVA_HOME) not in sys.path:
        sys.path.insert(0, str(_NOVA_HOME))
    from core import video_studio_engine

    return video_studio_engine.render_reel(
        video_path=video_path,
        language=language,
        whisper_model=whisper_model,
        style_note=style_note,
        brand_handle=brand_handle,
        enhance_audio=enhance_audio,
        trim_silence=trim_silence,
        enable_judge=enable_judge,
        show_captions=show_captions,
        enable_sfx=enable_sfx,
        enable_outro=enable_outro,
        fps=fps,
        force_rebuild=force_rebuild,
        rerender_only=rerender_only,
        plan_only=plan_only,
        auto_clip=auto_clip,
        auto_clip_count=auto_clip_count,
        assets=assets,
    )
