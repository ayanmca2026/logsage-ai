"""Print or re-run evaluation metrics for the trained Isolation Forest model."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> None:
    report_path = REPO_ROOT / "ml" / "models" / "evaluation_report.json"
    if not report_path.exists():
        print("No evaluation report found. Run `python ml/scripts/train.py` first.")
        sys.exit(1)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    print("=== LogSage AI Isolation Forest Evaluation Report ===")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
