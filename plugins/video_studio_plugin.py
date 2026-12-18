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
    aspect: str = "auto",
    director_style: str = "auto",
    ambient_style: str = "auto",
    density: str = "auto",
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
    clean_takes: bool = False,
    export_both: bool = False,
    enable_package: bool = True,
) -> dict:
    """NovaShell Video Studio v7.0: Spatial Frame Analyzer (Vision safe zones), independent A-Roll camera punch-in track, box-free kinetic stamps & lower-thirds, word-locked timing, 9 structured templates, and director style presets (auto, omar_maher, ali_abdaal, fireship, minimal)."""
    py = _studio_python()
    if py and _ENGINE_PATH.exists():
        cmd = [
            str(py), str(_ENGINE_PATH), video_path,
            "--aspect", aspect,
            "--director-style", director_style,
            "--ambient", ambient_style,
            "--density", density,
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
            "--clean-takes" if clean_takes else "--no-clean-takes",
            "--export-both" if export_both else "--no-export-both",
            "--package" if enable_package else "--no-package",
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
        video_path=video_path, aspect=aspect, director_style=director_style,
        ambient_style=ambient_style, density=density, language=language,
        whisper_model=whisper_model, style_note=style_note, brand_handle=brand_handle,
        enhance_audio=enhance_audio, trim_silence=trim_silence, enable_judge=enable_judge,
        show_captions=show_captions, enable_sfx=enable_sfx, enable_outro=enable_outro,
        fps=fps, force_rebuild=force_rebuild, rerender_only=rerender_only,
        plan_only=plan_only, auto_clip=auto_clip, auto_clip_count=auto_clip_count, assets=assets,
        clean_takes=clean_takes, export_both=export_both, enable_package=enable_package,
    )
