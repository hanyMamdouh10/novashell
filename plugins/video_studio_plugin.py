import sys
from pathlib import Path
from novashell.plugins import nova_tool

_NOVA_HOME = str(Path.home() / ".novashell")
if _NOVA_HOME not in sys.path:
    sys.path.insert(0, _NOVA_HOME)

from core import video_studio_engine


@nova_tool(read_only=False)
def video_studio_create_reel(
    video_path: str,
    language: str = "ar",
    whisper_model: str = "medium",
    style_note: str = "",
    enhance_audio: bool = True,
    trim_silence: bool = False,
    enable_judge: bool = True,
    show_captions: bool = False,
) -> dict:
    """Autonomously edits a raw video into a studio-grade 9:16 1080x1920 30fps MP4 with custom AI-generated animated SVG motion graphics per video, auto face-centered framing across full/pip/split/full_graphic layouts, audio enhancement, optional captions (off by default), and a pre-render Visual Judge QA loop."""
    return video_studio_engine.render_reel(
        video_path=video_path,
        language=language,
        whisper_model=whisper_model,
        style_note=style_note,
        enhance_audio=enhance_audio,
        trim_silence=trim_silence,
        enable_judge=enable_judge,
        show_captions=show_captions,
    )
