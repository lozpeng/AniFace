import sys
import tempfile
from pathlib import Path

THUMB_SIZE = 128
IS_WINDOWS = sys.platform.startswith("win")

if not IS_WINDOWS and Path("/dev/shm").exists():
    TMP_DIR = Path("/dev/shm/speciesnet_upload")
else:
    TMP_DIR = Path(tempfile.gettempdir()) / "speciesnet_upload"
TMP_DIR.mkdir(parents=True, exist_ok=True)