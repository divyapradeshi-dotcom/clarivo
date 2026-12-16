from __future__ import annotations

import sys
from pathlib import Path

EVALUATION_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = EVALUATION_DIR.parent

for path in (EVALUATION_DIR, PROJECT_ROOT / "backend"):
    text = str(path)
    if text not in sys.path:
        sys.path.insert(0, text)
