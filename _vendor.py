from __future__ import annotations

import sys
from pathlib import Path


def ensure_vendor_path() -> None:
    vendor_root = Path(__file__).resolve().parent / "third_party" / "blivedm"
    if not (vendor_root / "blivedm").is_dir():
        return
    value = str(vendor_root)
    if value not in sys.path:
        sys.path.insert(0, value)

