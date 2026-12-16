import shutil
import subprocess
from novashell.guard import redact_secrets
from novashell.plugins import nova_tool


@nova_tool(read_only=True)
def inspect_ops_health(path: str = "/", max_dirs: int = 10) -> dict:
    """Inspects disk usage (df + top space consumers) and Docker container health (running/exited/failed)."""
    df_proc = subprocess.run(
        ["df", "-hT", "--exclude-type=tmpfs", "--exclude-type=devtmpfs", "--exclude-type=squashfs"],
        capture_output=True,
        text=True,
        timeout=15,
    )

    du_cmd = f"du -xh --max-depth=1 {path} 2>/dev/null | sort -hr | head -n {min(max(max_dirs, 5), 25)}"
    du_proc = subprocess.run(
        du_cmd,
        shell=True,
        executable="/bin/bash",
        capture_output=True,
        text=True,
        timeout=20,
    )

    docker_info = {"installed": False, "status": "not_installed"}
    if shutil.which("docker"):
        ps_proc = subprocess.run(
            ["docker", "ps", "-a", "--format", "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if ps_proc.returncode == 0:
            exited = subprocess.run(
                ["docker", "ps", "-a", "--filter", "status=exited", "--format", "{{.Names}} ({{.Status}})"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            docker_info = {
                "installed": True,
                "status": "ok",
                "containers": redact_secrets(ps_proc.stdout.strip()[-2500:])[0],
                "exited_containers": exited.stdout.strip() or "(None)",
            }
        else:
            docker_info = {
                "installed": True,
                "status": "permission_or_daemon_error",
                "message": ps_proc.stderr.strip()[:500],
            }

    return {
        "status": "ok",
        "disk_filesystems": df_proc.stdout.strip(),
        "top_space_consumers": du_proc.stdout.strip(),
        "docker": docker_info,
    }
