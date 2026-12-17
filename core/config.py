import json
import os
import re
from pathlib import Path

NOVA_DIR = Path.home() / ".novashell"
STATE_DIR = NOVA_DIR / "state"
CORE_DIR = NOVA_DIR / "core"
PLUGINS_DIR = NOVA_DIR / "plugins"
LOGS_DIR = Path.home() / "Session_Logs"
MSGS_DIR = LOGS_DIR / "Messages"
REPORTS_DIR = LOGS_DIR / "Reports"

STATE_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

CREDS_FILE = NOVA_DIR / "service_account.json"
GROUPS_FILE = STATE_DIR / "groups.json"
LEGACY_GROUPS_FILE = NOVA_DIR / "groups.json"
IGNORED_FILE = STATE_DIR / "ignored_groups.json"
DRAFT_FILE = STATE_DIR / "session_draft.json"
MASTER_CSV = LOGS_DIR / "master_log.csv"
MASTER_SHEET_NAME = "Master_Dashboard"

DAY_ALIASES = {
    "السبت": "sat", "سبت": "sat",
    "الاحد": "sun", "الأحد": "sun", "احد": "sun", "حد": "sun",
    "الاثنين": "mon", "الاتنين": "mon", "اتنين": "mon",
    "الثلاثاء": "tue", "التلات": "tue", "تلات": "tue",
    "الاربعاء": "wed", "الأربعاء": "wed", "الاربع": "wed", "اربع": "wed",
    "الخميس": "thu", "خميس": "thu",
    "الجمعة": "fri", "الجمعه": "fri", "جمعة": "fri", "جمعه": "fri",
}


def load_groups() -> dict:
    for path in (GROUPS_FILE, LEGACY_GROUPS_FILE):
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if data:
                    return data
            except Exception:
                pass
    return {}


def save_groups(groups: dict) -> None:
    ordered = {str(k): groups[str(k)] for k in sorted((int(x) for x in groups if str(x).isdigit()))}
    payload = json.dumps(ordered, ensure_ascii=False, indent=2) + "\n"
    GROUPS_FILE.write_text(payload, encoding="utf-8")
    LEGACY_GROUPS_FILE.write_text(payload, encoding="utf-8")


def load_ignored_groups() -> set:
    if IGNORED_FILE.exists():
        try:
            return set(json.loads(IGNORED_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    return set()


def resolve_group_name(query: str) -> tuple[str | None, list[str]]:
    """Resolves group by ID ('4'), Arabic day ('السبت'), or partial sheet name."""
    groups = load_groups()
    q = str(query or "").strip()
    if not q:
        return None, list(groups.values())

    # Exact ID or number embedded like "جروب 4"
    if q.isdigit() and q in groups:
        return groups[q], [groups[q]]
    num_m = re.search(r"(?:جروب|رقم|group|#)\s*(\d+)", q, re.IGNORECASE)
    if num_m and num_m.group(1) in groups:
        return groups[num_m.group(1)], [groups[num_m.group(1)]]

    # Exact sheet name
    for name in groups.values():
        if name.lower() == q.lower():
            return name, [name]

    # Arabic day alias or substring match
    q_low = q.lower()
    mapped_tokens = []
    for ar, en in DAY_ALIASES.items():
        if ar in q_low:
            mapped_tokens.append(en)

    matches = []
    for name in groups.values():
        n_low = name.lower()
        if q_low in n_low or any(tok in n_low for tok in mapped_tokens):
            matches.append(name)

    if len(matches) == 1:
        return matches[0], matches
    if len(matches) > 1:
        # Narrow down with extra tokens (e.g. "بايثون الجمعة" vs "تانيه ثانوي الجمعة")
        extra = [t for t in re.split(r"\s+", q_low) if t not in DAY_ALIASES and t not in ("جروب", "مجموعة")]
        narrowed = [m for m in matches if all(e in m.lower() for e in extra)] if extra else matches
        if len(narrowed) == 1:
            return narrowed[0], narrowed
        return None, narrowed or matches
    return None, []


def get_api_key_and_model() -> tuple[str, str]:
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""
    model = os.environ.get("NOVA_MODEL") or os.environ.get("GEMINI_MODEL") or ""

    search_files = [
        NOVA_DIR / ".env",
        NOVA_DIR / "config.json",
        NOVA_DIR / "settings.json",
        Path.home() / ".config/novashell/.env",
        Path.home() / ".config/novashell/config.json",
        Path("/opt/novashell/.env"),
        Path.home() / ".bashrc",
        Path.home() / ".profile",
    ]
    for fp in search_files:
        if not fp.exists() or not fp.is_file():
            continue
        try:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if not api_key:
            for pat in (
                r'(?:GEMINI_API_KEY|GOOGLE_API_KEY)\s*=\s*["\']?([A-Za-z0-9_\-]{20,})["\']?',
                r'"(?:api_key|gemini_api_key|google_api_key)"\s*:\s*"([A-Za-z0-9_\-]{20,})"',
                r"(AIza[0-9A-Za-z\-_]{35})",
            ):
                m = re.search(pat, txt)
                if m:
                    api_key = m.group(1).strip()
                    break
        if not model:
            for pat in (
                r'(?:NOVA_MODEL|GEMINI_MODEL|MODEL)\s*=\s*["\']?(gemini-[A-Za-z0-9.\-]+)["\']?',
                r'"model"\s*:\s*"(gemini-[A-Za-z0-9.\-]+)"',
            ):
                m = re.search(pat, txt)
                if m:
                    model = m.group(1).strip()
                    break
    return api_key, (model or "gemini-3.5-flash-lite")
