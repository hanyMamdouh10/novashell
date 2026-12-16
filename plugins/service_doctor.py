import subprocess
from novashell.guard import redact_secrets
from novashell.plugins import nova_tool


@nova_tool(read_only=True)
def inspect_service_health(service_name: str = "", lines: int = 40) -> dict:
    """Inspects failed systemd units and recent error-level journalctl logs for fast root-cause analysis."""
    failed = subprocess.run(
        ["systemctl", "--failed", "--no-pager"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    jcmd = ["journalctl", "-p", "err", "-n", str(min(max(lines, 10), 100)), "--no-pager"]
    if service_name.strip():
        jcmd.extend(["-u", service_name.strip()])
    logs = subprocess.run(jcmd, capture_output=True, text=True, timeout=15)

    clean_logs, redacted_count = redact_secrets(logs.stdout.strip()[-3000:])
    return {
        "status": "ok",
        "failed_units": failed.stdout.strip(),
        "recent_errors": clean_logs or "(No error-level journal entries found)",
        "secrets_redacted": redacted_count,
    }
