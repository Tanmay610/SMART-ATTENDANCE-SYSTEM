import os
import shutil
import sys
from pathlib import Path

APP_NAME = "SmartAttendanceSystem"


def get_bundle_dir() -> Path:
    """Return the read-only bundle directory (sys._MEIPASS when frozen, repo root in dev)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def resource_path(relative_path: str) -> str:
    """Resolve a read-only bundled asset path safely for dev and PyInstaller builds."""
    return str(get_bundle_dir() / relative_path)


def get_data_dir() -> Path:
    """Return the persistent writable directory for models, datasets, and attendance CSVs."""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Application Support" / APP_NAME
        if sys.platform == "win32":
            base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
            return Path(base) / APP_NAME
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        return Path(base) / APP_NAME
    return Path(__file__).resolve().parent


def data_path(relative_path: str) -> str:
    """Resolve a writable user/app data path safely for dev and PyInstaller builds."""
    return str(get_data_dir() / relative_path)


def _copy_if_missing(src: Path, dst: Path) -> None:
    if src.exists() and not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def _seed_directory(src_dir: Path, dst_dir: Path) -> None:
    if not src_dir.is_dir():
        return
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in src_dir.iterdir():
        if item.name.startswith("."):
            continue
        target = dst_dir / item.name
        if item.is_dir():
            if not target.exists():
                shutil.copytree(item, target, ignore=shutil.ignore_patterns(".*"))
        elif not target.exists():
            shutil.copy2(item, target)


def ensure_writable_data() -> Path:
    """Ensure writable directories exist and seed initial bundled data on first frozen launch."""
    bundle_dir = get_bundle_dir()
    writable_dir = get_data_dir()
    writable_dir.mkdir(parents=True, exist_ok=True)

    for folder in ("Model", "people", "English_attendance", "Hindi_attendance"):
        (writable_dir / folder).mkdir(parents=True, exist_ok=True)

    if bundle_dir != writable_dir:
        _copy_if_missing(
            bundle_dir / "Students_Enrollment.csv",
            writable_dir / "Students_Enrollment.csv",
        )
        _copy_if_missing(
            bundle_dir / "English_attendance" / "English_Attendance.csv",
            writable_dir / "English_attendance" / "English_Attendance.csv",
        )
        _copy_if_missing(
            bundle_dir / "Hindi_attendance" / "Hindi_Attendance.csv",
            writable_dir / "Hindi_attendance" / "Hindi_Attendance.csv",
        )
        _seed_directory(bundle_dir / "Model", writable_dir / "Model")
        _seed_directory(bundle_dir / "people", writable_dir / "people")

    enrollment_csv = writable_dir / "Students_Enrollment.csv"
    if not enrollment_csv.exists():
        enrollment_csv.write_text("Name,Roll Number\n", encoding="utf-8")

    return writable_dir
