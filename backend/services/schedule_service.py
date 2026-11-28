import json
from pathlib import Path

_schedule_file = Path(__file__).resolve().parent.parent / "schedule.json"

DEFAULT_SCHEDULE = {
    "regular_open": "08:30 AM",
    "regular_close": "06:30 PM",
    "weekly_off_days": ["Sunday"],
    "saturday_hours": "09:00 AM – 05:00 PM",
    "exceptions": [],
}


def get_schedule() -> dict:
    """Return the persisted library schedule, or the default schedule if none exists."""
    if _schedule_file.exists():
        try:
            with open(_schedule_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_SCHEDULE


def update_schedule(schedule: dict) -> dict:
    """Persist and return the updated library schedule."""
    with open(_schedule_file, "w", encoding="utf-8") as f:
        json.dump(schedule, f, indent=2)
    return schedule
