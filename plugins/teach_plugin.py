import sys
from pathlib import Path
from novashell.plugins import nova_tool

_NOVA_HOME = str(Path.home() / ".novashell")
if _NOVA_HOME not in sys.path:
    sys.path.insert(0, _NOVA_HOME)

from core import analytics_engine, config, sheets_engine, state


@nova_tool(read_only=True)
def teach_list_groups(sync_drive: bool = False) -> dict:
    """Lists all registered student groups with their permanent IDs. Set sync_drive=True to discover newly shared Google Sheets."""
    if sync_drive:
        return sheets_engine.sync_groups()
    return {"status": "ok", "groups": config.load_groups()}


@nova_tool(read_only=True)
def teach_prep_group(group: str) -> dict:
    """Pre-session briefing for a student group (accepts ID like '4', Arabic day like 'السبت', or sheet name): roster, last topic/session, absents, missed tasks, early warnings, and last review point."""
    sheet_name, cands = config.resolve_group_name(group)
    if not sheet_name:
        return {"status": "error", "message": f"تعذر تحديد جروب واحد لـ '{group}'.", "candidates": cands}
    return sheets_engine.get_group_roster(sheet_name)


@nova_tool(read_only=False)
def teach_start_session(group: str, topic: str, session_number: str = "", session_date: str = "", next_task: str = "", add_permanent: str = "", remove_names: str = "") -> dict:
    """Starts a state-locked evaluation session for a group, persists an auto-save draft, and returns the locked roster + first student to evaluate."""
    return state.start_session(group, topic, session_number, session_date, next_task, add_permanent, remove_names)


@nova_tool(read_only=False)
def teach_add_makeup_student(source_group: str, student: str) -> dict:
    """Pulls a temporary makeup student from another group (by number or name) into the active session. They will be recorded as temporary makeup and will NOT stick to this group's roster."""
    return state.add_makeup_student(source_group, student)


@nova_tool(read_only=False)
def teach_update_session(topic: str = "", session_number: str = "", session_date: str = "", next_task: str = "") -> dict:
    """Updates the topic, session number, date, or next task of the currently active session draft."""
    return state.update_session_meta(topic, session_number, session_date, next_task)


@nova_tool(read_only=False)
def teach_remove_student(student_name: str) -> dict:
    """Removes a mistakenly added student from the active session draft."""
    return state.remove_student(student_name)


@nova_tool(read_only=False)
def teach_submit_student(student_name: str, attendance: str = "حاضر", task_done: str = "ايو", score: float = 8.0, focus: float = -1, commitment: float = -1, interaction: float = -1, creativity: float = -1, logic: float = -1, hands_on: float = -1, independence: str = "بمساعدة", qa_notes: str = "", comment: str = "لا", follow_up: str = "") -> dict:
    """Saves one student's evaluation into the auto-save draft. Any omitted sub-score (-1) automatically inherits from score so the user never has to enter all 12 fields manually."""
    f = score if focus < 0 else focus
    c = score if commitment < 0 else commitment
    i = score if interaction < 0 else interaction
    cr = score if creativity < 0 else creativity
    lg = score if logic < 0 else logic
    ho = score if hands_on < 0 else hands_on
    return state.submit_student_eval(student_name, attendance, task_done, score, f, c, i, cr, lg, ho, independence, qa_notes, comment, follow_up)


@nova_tool(read_only=True)
def teach_session_status() -> dict:
    """Checks whether there is an active in-progress session draft, showing completed students and the next pending student."""
    return state.get_status()


@nova_tool(read_only=False)
def teach_commit_session(confusion_point: str = "لا توجد نقاط صعبة مسجلة", group_message: str = "", followup_messages: str = "") -> dict:
    """Atomically commits the completed active session draft to Google Sheets, TXT report, master_log.csv, Messages/clipboard, Master_Dashboard, and Git backup. Call ONLY after user approves the summary."""
    return state.commit_active(confusion_point, group_message, followup_messages)


@nova_tool(read_only=False)
def teach_cancel_session() -> dict:
    """Cancels and deletes the current unsaved session draft without writing to Google Sheets."""
    return {"status": "cancelled" if state.clear_draft() else "idle"}


@nova_tool(read_only=True)
def teach_generate_report(group: str = "", student_name: str = "", last_n: int = 0, export_pdf: bool = False) -> dict:
    """Generates performance analytics report for a group or individual student from master_log.csv, with optional RTL PDF export."""
    return analytics_engine.generate_report(group, student_name, last_n, export_pdf)


@nova_tool(read_only=True)
def teach_weekly_summary(days: int = 7) -> dict:
    """Summarizes all sessions across all groups for the last N days (averages, absents, missed tasks)."""
    return analytics_engine.weekly_summary(days)


@nova_tool(read_only=False)
def teach_backfill_group(group: str) -> dict:
    """Imports all historical sessions from a group's Google Sheet into local master_log.csv."""
    sheet_name, cands = config.resolve_group_name(group)
    if not sheet_name:
        return {"status": "error", "message": f"تعذر تحديد الجروب '{group}'.", "candidates": cands}
    return sheets_engine.backfill_group(sheet_name)


@nova_tool(read_only=False)
def teach_push_session(group: str, session_number: str = "") -> dict:
    """Re-uploads (pushes) a saved session from local master_log.csv UP to Google Sheets (leave session_number empty for the latest local session). Use this when the user asks to re-upload/push data to Google Sheets — do NOT use teach_backfill_group for uploading."""
    sheet_name, cands = config.resolve_group_name(group)
    if not sheet_name:
        return {"status": "error", "message": f"تعذر تحديد الجروب '{group}'.", "candidates": cands}
    return sheets_engine.push_session_from_csv(sheet_name, session_number)
