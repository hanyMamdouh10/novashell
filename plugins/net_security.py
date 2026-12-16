import subprocess
from novashell.plugins import nova_tool


@nova_tool(read_only=True)
def inspect_listening_ports() -> dict:
    """Inspects all open TCP/UDP listening sockets and bound processes on this Ubuntu host."""
    proc = subprocess.run(
        ["ss", "-tulnp"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    return {
        "status": "ok" if proc.returncode == 0 else "error",
        "output": proc.stdout.strip()[-3500:],
        "stderr": proc.stderr.strip(),
    }
