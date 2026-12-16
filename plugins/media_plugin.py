import sys
from pathlib import Path
from novashell.plugins import nova_tool

_NOVA_HOME = str(Path.home() / ".novashell")
if _NOVA_HOME not in sys.path:
    sys.path.insert(0, _NOVA_HOME)

from core import media_engine


@nova_tool(read_only=True)
def media_list_videos(directory: str = ".") -> dict:
    """Lists course video files in a directory sorted naturally by lesson number, showing whether each already has an Arabic .srt subtitle."""
    return media_engine.list_course_videos(directory)


@nova_tool(read_only=False)
def media_translate_srt(target_path: str = ".", recursive: bool = False, match_video: bool = True, force: bool = False) -> dict:
    """Translates .srt subtitle file(s) into natural Egyptian Arabic preserving technical terms in English and applying proper RTL, with automatic backup in .srt_backup."""
    return media_engine.translate_srt_target(target_path, recursive=recursive, match_video=match_video, force=force)


@nova_tool(read_only=False)
def media_translate_videos(target_path: str = ".", lesson_range: str = "", first_n: int = 0, whisper_model: str = "base.en", burn_subtitles: bool = False, force: bool = False) -> dict:
    """Extracts embedded subtitles or transcribes videos with faster-whisper (PyAV-free), translates all cues to Egyptian Arabic SRT with RTL, and optionally burns subtitles into _AR.mp4."""
    return media_engine.translate_videos(target_path, lesson_range=lesson_range, first_n=first_n, whisper_model=whisper_model, burn_subtitles=burn_subtitles, force=force)


@nova_tool(read_only=False)
def media_cleanup_duplicates(directory: str = ".", recursive: bool = False, execute: bool = False) -> dict:
    """Finds redundant '(1)' duplicates and leftover '_en_US.srt'/'_ar_EG.srt' files. Runs as dry-run preview when execute=False; set execute=True only after user confirms."""
    return media_engine.cleanup_duplicates(directory, recursive=recursive, execute=execute)
