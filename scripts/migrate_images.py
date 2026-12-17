#!/usr/bin/env python3
"""기존 사이트(finegarden.net)의 제품 사진을 한 번만 옮겨 옵니다.

content/products/*.md 중 아래 항목이 남아 있는 제품만 처리합니다.
- `old_image:`  대표 사진 → 내려받아 `image:` 를 채우고 줄을 지웁니다.
- `old_images:` 추가 사진 목록 → 내려받아 `images:` 에 더하고 항목을 지웁니다.
옮길 것이 없으면 아무것도 하지 않으므로, 배포할 때마다 실행해도 안전합니다.
기존 사이트에 접속하지 못하면 건너뛰고 다음 배포 때 다시 시도합니다.
"""
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OLD_BASE = "http://www.finegarden.net/wp-content/uploads/"
DEST = ROOT / "uploads" / "products"


def fetch(rel):
    url = OLD_BASE + urllib.parse.quote(rel)
    req = urllib.request.Request(url, headers={"User-Agent": "finegarden-migrate"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    if len(data) < 500:
        raise ValueError("too small")
    return data


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    done = failed = 0
    for f in sorted((ROOT / "content" / "products").glob("*.md")):
        text = f.read_text(encoding="utf-8")
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.S)
        if not m:
            continue
        meta = yaml.safe_load(m.group(1)) or {}
        body = m.group(2)
        if "old_image" not in meta and "old_images" not in meta:
            continue
        changed = False
        rel = meta.get("old_image")
        if rel:
            ext = Path(rel).suffix.lower() or ".jpg"
            name = f"{f.stem}{ext}"
            try:
                (DEST / name).write_bytes(fetch(rel))
                meta["image"] = f"/uploads/products/{name}"
                del meta["old_image"]
                changed = True
                done += 1
            except Exception as e:  # 실패한 사진은 다음에 다시 시도
                print(f"skip {f.name}: {rel} ({e})")
                failed += 1
        extras = list(meta.get("old_images") or [])
        left = []
        images = list(meta.get("images") or [])
        for i, rel in enumerate(extras, start=len(images) + 2):
            ext = Path(rel).suffix.lower() or ".jpg"
            name = f"{f.stem}-{i}{ext}"
            try:
                (DEST / name).write_bytes(fetch(rel))
                images.append(f"/uploads/products/{name}")
                done += 1
            except Exception as e:
                print(f"skip {f.name}: {rel} ({e})")
                left.append(rel)
                failed += 1
            time.sleep(0.2)
        if extras:
            meta["images"] = images
            if left:
                meta["old_images"] = left
            else:
                del meta["old_images"]
            changed = True
        if changed:
            head = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=1000)
            f.write_text(f"---\n{head}---\n{body}", encoding="utf-8")
    print(f"migrated {done} image(s), {failed} failed")


if __name__ == "__main__":
    sys.exit(main())
