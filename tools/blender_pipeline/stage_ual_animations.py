#!/usr/bin/env python3
"""Download and SHA-256-verify the CC0 Quaternius UAL animation packs into assets_inbox/animations/."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import urllib.request
from uuid import uuid4

PIPELINE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = PIPELINE_DIR / "ual_clip_catalog.json"
OUT_DIR = PIPELINE_DIR.parents[1] / "assets_inbox" / "animations"


def stage_ual_animations(out_dir: Path = OUT_DIR) -> list[Path]:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    staged: list[Path] = []
    for item in catalog["source_manifest"]:
        dest = out_dir / item["file"]
        expected_sha = item["sha256"]
        if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == expected_sha:
            print(f"OK (cached): {dest.name} ({dest.stat().st_size} bytes)")
            staged.append(dest)
            continue
        with urllib.request.urlopen(item["source_url"], timeout=120) as resp:
            data = resp.read()
        actual_sha = hashlib.sha256(data).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"SHA-256 mismatch for {item['file']}: expected {expected_sha}, got {actual_sha}")
        tmp = dest.with_name(f".{dest.name}.{os.getpid()}.{uuid4().hex}.part")
        try:
            tmp.write_bytes(data)
            tmp.replace(dest)
        finally:
            tmp.unlink(missing_ok=True)
        print(f"DOWNLOADED & VERIFIED: {dest.name} ({len(data)} bytes)")
        staged.append(dest)
    return staged


if __name__ == "__main__":
    stage_ual_animations()
