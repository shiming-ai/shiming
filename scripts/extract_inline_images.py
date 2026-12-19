#!/usr/bin/env python3
"""Extract inline base64 images in index.html to cacheable files under assets/.

Only extracts data URIs used by CSS url(...) or HTML src="..." — metadata
such as og:image is left for a separate SEO update. Idempotent: files are
content-addressed (sha1 of the decoded bytes), so re-running changes nothing.
"""
from __future__ import annotations

import base64
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "index.html"
EXT = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp", "svg+xml": "svg", "gif": "gif"}

PAT = re.compile(r"data:image/([a-zA-Z0-9+.-]+);base64,([A-Za-z0-9+/=]+)")


def main() -> int:
    s = HTML.read_text(encoding="utf-8")
    out = []
    last = 0
    count = 0
    saved = 0
    for m in PAT.finditer(s):
        start, end = m.span()
        before = s[max(0, start - 60):start]
        # keep metadata data URIs (og:image etc.) untouched
        if "<meta" in before or "og:image" in before:
            continue
        typ = m.group(1).lower()
        if typ not in EXT:
            continue
        try:
            raw = base64.b64decode(m.group(2), validate=True)
        except Exception:  # noqa: BLE001
            continue
        h = hashlib.sha1(raw).hexdigest()[:12]
        fname = f"assets/inl-{h}.{EXT[typ]}"
        fpath = ROOT / fname
        if not fpath.exists():
            fpath.write_bytes(raw)
        out.append(s[last:start])
        out.append(fname)
        last = end
        count += 1
        saved += len(m.group(0)) - len(fname)
    out.append(s[last:])
    if count:
        HTML.write_text("".join(out), encoding="utf-8")
    print(f"extracted {count} inline images, html {len(s)} -> {HTML.stat().st_size} bytes, saved {saved} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
