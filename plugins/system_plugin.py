import csv
import shutil
import subprocess
import sys
from pathlib import Path
from novashell.plugins import nova_tool

_NOVA_HOME = str(Path.home() / ".novashell")
if _NOVA_HOME not in sys.path:
    sys.path.insert(0, _NOVA_HOME)

from core import config, sheets_engine, state


@nova_tool(read_only=True)
def system_doctor(check_live_sheets: bool = False) -> dict:
    """Runs a full health check on NovaShell's teaching, media, API, Git backup, and Google Sheets subsystems."""
    api_key, model = config.get_api_key_and_model()
    try:
        import faster_whisper  # noqa: F401
        has_whisper = True
    except Exception:
        has_whisper = False

    csv_rows = 0
    if config.MASTER_CSV.exists():
        with config.MASTER_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            csv_rows = max(sum(1 for _ in csv.reader(f)) - 1, 0)

    git_status = "not_initialized"
    if (config.LOGS_DIR / ".git").exists():
        rem = subprocess.run(["git", "-C", str(config.LOGS_DIR), "remote"], capture_output=True, text=True)
        git_status = "connected_to_origin" if "origin" in rem.stdout.split() else "local_only"

    report = {
        "status": "ok",
        "api_key_configured": bool(api_key),
        "default_model": model,
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "faster_whisper": has_whisper,
        "google_creds": config.CREDS_FILE.exists(),
        "registered_groups": config.load_groups(),
        "active_session_draft": state.get_status(),
        "master_csv_rows": csv_rows,
        "git_backup": git_status,
    }

    if check_live_sheets and config.CREDS_FILE.exists():
        live = {}
        for gid, name in config.load_groups().items():
            try:
                info = sheets_engine.get_group_roster(name)
                live[f"[{gid}] {name}"] = {
                    "layout": info.get("layout"),
                    "last_session": info.get("last_session"),
                    "students": len(info.get("students", [])),
                }
            except Exception as e:
                live[f"[{gid}] {name}"] = f"error: {e}"
        report["live_sheets"] = live
    return report


@nova_tool(read_only=False)
def system_clean_temp() -> dict:
    """Removes stale backup (.bak) and obsolete temporary files inside ~/.novashell safely."""
    targets = [
        config.NOVA_DIR / "session_preflight.py",
        config.NOVA_DIR / "active_session.json",
        *(config.PLUGINS_DIR.glob("*.bak")),
    ]
    removed = []
    for p in targets:
        if p.exists():
            p.unlink()
            removed.append(str(p))
    return {"status": "ok", "removed": removed}
