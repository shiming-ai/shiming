#!/usr/bin/env python3
"""Pixel-compare baseline vs current screenshots and write visual-diff.json."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--diffdir", default="")
    args = ap.parse_args()
    base, cur = Path(args.baseline), Path(args.current)
    out = Path(args.out)
    diffdir = Path(args.diffdir) if args.diffdir else None
    if diffdir:
        diffdir.mkdir(parents=True, exist_ok=True)
    rows = []
    names = sorted(p.name for p in base.glob("*.png"))
    for name in names:
        b = Image.open(base / name).convert("RGB")
        if not (cur / name).exists():
            rows.append({"name": name, "missing": True})
            continue
        c = Image.open(cur / name).convert("RGB")
        if b.size != c.size:
            rows.append({"name": name, "size_baseline": list(b.size), "size_current": list(c.size), "size_match": False})
            continue
        ba = np.asarray(b).astype(np.int16)
        ca = np.asarray(c).astype(np.int16)
        d = np.abs(ba - ca).max(axis=2)
        pct_any = float((d > 0).mean() * 100)
        pct_8 = float((d > 8).mean() * 100)
        mean_abs = float(np.abs(ba - ca).mean())
        row = {
            "name": name, "size": list(b.size), "size_match": True,
            "pct_diff_any": round(pct_any, 4), "pct_diff_over8": round(pct_8, 4),
            "mean_abs": round(mean_abs, 4),
        }
        rows.append(row)
        if diffdir and pct_any > 0:
            # highlight diffs in red on a dimmed copy of baseline
            vis = (ba * 0.35).astype(np.uint8)
            mask = d > 8
            vis[mask] = [255, 40, 40]
            Image.fromarray(vis).save(diffdir / name)
    summary = {
        "baseline": str(base), "current": str(cur),
        "total": len(rows),
        "identical": sum(1 for r in rows if r.get("size_match") and r.get("pct_diff_any", 1) == 0),
        "changed": [r for r in rows if not r.get("size_match") or r.get("pct_diff_any", 0) > 0],
        "rows": rows,
    }
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"compared {len(rows)} shots: identical={summary['identical']} changed={len(summary['changed'])}")
    for r in summary["changed"]:
        print(" ", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
