"""Download the LogHub BGL_2k dataset (or generate a clearly labeled synthetic fallback if offline)."""

from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BGL_2K_URL = "https://raw.githubusercontent.com/logpai/loghub/master/BGL/BGL_2k.log"
REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "ml" / "data" / "raw"
DATASET_INFO_PATH = RAW_DIR / "dataset_info.json"


def _create_synthetic_fallback(target_path: Path) -> None:
    """Create a clearly labeled synthetic fallback BGL-formatted file when offline."""
    base_ts = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
    lines = []
    for i in range(600):
        ts = base_ts + timedelta(seconds=i * 3)
        epoch = int(ts.timestamp())
        date_str = ts.strftime("%Y.%m.%d")
        precise = ts.strftime("%Y-%m-%d-%H.%M.%S.000000")
        is_burst = (120 <= i < 150) or (340 <= i < 370) or (500 <= i < 525)
        if is_burst:
            tag = "KERNSTOR" if i % 2 == 0 else "APPREAD"
            level = "FATAL" if i % 3 == 0 else "ERROR"
            msg = "ciod: failed to read message prefix on control stream (Connection reset by peer)"
        else:
            tag = "-"
            level = "INFO"
            msg = "instruction cache parity error corrected"
        lines.append(
            f"{tag} {epoch} {date_str} R02-M1-N0-C:J12-U11 {precise} "
            f"R02-M1-N0-C:J12-U11 RAS KERNEL {level} {msg}"
        )
    target_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def download_bgl_dataset(force: bool = False) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target_path = RAW_DIR / "BGL_2k.log"

    if target_path.exists() and not force and DATASET_INFO_PATH.exists():
        return target_path

    try:
        req = urllib.request.Request(BGL_2K_URL, headers={"User-Agent": "LogSage-AI/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            content = resp.read().decode("utf-8", errors="replace")
        if len(content.splitlines()) < 100:
            raise ValueError("Downloaded BGL_2k.log appears incomplete.")
        target_path.write_text(content, encoding="utf-8")
        info = {
            "dataset_name": "LogHub BGL_2k",
            "source_url": BGL_2K_URL,
            "file_path": str(target_path),
            "line_count": len(content.splitlines()),
            "is_synthetic": False,
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        DATASET_INFO_PATH.write_text(json.dumps(info, indent=2), encoding="utf-8")
        print(f"Downloaded LogHub BGL_2k ({info['line_count']} lines) to {target_path}")
        return target_path
    except Exception as exc:
        fallback_path = RAW_DIR / "synthetic_bgl_fallback.log"
        _create_synthetic_fallback(fallback_path)
        info = {
            "dataset_name": "Synthetic BGL Fallback (LogHub unreachable)",
            "source_url": None,
            "file_path": str(fallback_path),
            "line_count": len(fallback_path.read_text(encoding="utf-8").splitlines()),
            "is_synthetic": True,
            "fallback_reason": str(exc),
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        DATASET_INFO_PATH.write_text(json.dumps(info, indent=2), encoding="utf-8")
        print(f"LogHub download failed ({exc}); created clearly labeled synthetic fallback at {fallback_path}")
        return fallback_path


if __name__ == "__main__":
    download_bgl_dataset()
