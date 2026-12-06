"""File-based kill switch."""

from pathlib import Path

from ..config import get_settings


def _path(settings=None) -> Path:
    settings = settings or get_settings()
    return Path(settings.db_path).parent / "KILL_SWITCH"


def activate(settings=None, reason: str = "stopped") -> None:
    path = _path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(reason or "stopped", encoding="utf-8")


def clear(settings=None) -> None:
    _path(settings).unlink(missing_ok=True)


def is_active(settings=None) -> bool:
    return _path(settings).exists()