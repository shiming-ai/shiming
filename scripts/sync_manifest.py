#!/usr/bin/env python3
"""Sync public product data into one manifest (single source: product-assets.json).

What it does (real, deterministic, no network):
1. Reads product-assets.json as the product/version single source.
2. Reconciles duplicated public data files (public-products.json, aiy-pro-stats.json)
   so the same product never shows two different versions.
3. Writes site-manifest.json consumed by pages / SEO / automation status.

Usage:
  python3 scripts/sync_manifest.py          # sync + write
  python3 scripts/sync_manifest.py --check  # report only, exit 1 on drift
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
MANIFEST = ROOT / "site-manifest.json"


def load(name: str):
    p = ROOT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: cannot parse {name}: {exc}", file=sys.stderr)
        return None


def write_json(rel: str, data: dict) -> None:
    (ROOT / rel).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def now_cst() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    assets = load("product-assets.json") or {}
    products = assets.get("products") or []
    by_id = {p.get("id"): p for p in products if isinstance(p, dict) and p.get("id")}
    changes: list[str] = []
    conflicts: list[str] = []
    page_sync: list[str] = []

    # ---- auto-sync version strings in static pages when a product version changes ----
    prev = load("site-manifest.json") or {}
    prev_ver = {x.get("id"): x.get("version") for x in prev.get("products", []) if isinstance(x, dict)}
    for pid, p in by_id.items():
        old, new = prev_ver.get(pid), p.get("version")
        if not old or not new or old == new:
            continue
        # only replace the exact old version token; record each page change
        for page in ("index.html", "passport.html", "aiy.html"):
            fp = ROOT / page
            if not fp.exists():
                continue
            txt = fp.read_text(encoding="utf-8")
            n = txt.count(old)
            if n:
                if not args.check:
                    fp.write_text(txt.replace(old, new), encoding="utf-8")
                page_sync.append(f"{page}: [{pid}] {old} -> {new} ({n} 处)")
                changes.append(f"{page}: [{pid}] version token {old!r} -> {new!r} ({n}x)")

    # ---- reconcile public-products.json (home page live status/versions) ----
    pub = load("public-products.json")
    if isinstance(pub, dict) and isinstance(pub.get("products"), list):
        dirty = False
        for item in pub["products"]:
            src = by_id.get(item.get("id"))
            if not src:
                conflicts.append(f"public-products.json 存在未在 product-assets.json 登记的产品：{item.get('id')}")
                continue
            for key in ("title", "version", "status", "updated"):
                sv = src.get(key)
                if key == "title":
                    sv = src.get("name")
                if sv is not None and item.get(key) != sv:
                    changes.append(f"public-products.json [{item.get('id')}] {key}: {item.get(key)!r} -> {sv!r}")
                    item[key] = sv
                    dirty = True
            if src.get("summary") and item.get("summary") != src.get("summary"):
                changes.append(f"public-products.json [{item.get('id')}] summary synced")
                item["summary"] = src["summary"]
                dirty = True
        if dirty and not args.check:
            write_json("public-products.json", pub)

    # ---- reconcile aiy-pro-stats.json version ----
    aiy = by_id.get("aiy")
    stats = load("aiy-pro-stats.json")
    if isinstance(stats, dict) and aiy and aiy.get("version"):
        if stats.get("version") != aiy["version"]:
            changes.append(f"aiy-pro-stats.json version: {stats.get('version')!r} -> {aiy['version']!r}")
            stats["version"] = aiy["version"]
            if not args.check:
                write_json("aiy-pro-stats.json", stats)

    # ---- reconcile AI营 daily version (only version field, content untouched) ----
    daily = load("aiy-pro-daily.json")
    if isinstance(daily, dict) and aiy and aiy.get("version"):
        if daily.get("version") != aiy["version"]:
            changes.append(f"aiy-pro-daily.json version: {daily.get('version')!r} -> {aiy['version']!r}")
            daily["version"] = aiy["version"]
            if not args.check:
                write_json("aiy-pro-daily.json", daily)

    # ---- check dev-status version (informational; site release date not product version) ----
    dev = load("dev-status.json") or {}
    if not dev.get("updated"):
        conflicts.append("dev-status.json 缺少 updated")

    manifest = {
        "schema": 1,
        "generated_by": "scripts/sync_manifest.py",
        "generated_at": now_cst(),
        "site": {
            "name": "SHIMING",
            "owner": "时铭",
            "version": "V7.10",
            "release": "AI 漫剧专题与商业接单入口",
            "stage": "preview",
            "public_site": "https://shiming-ai.github.io/shiming/",
        },
        "single_source": "product-assets.json",
        "sync_rules": [
            "产品名称、版本、状态、日期以 product-assets.json 为唯一主源",
            "public-products.json、aiy-pro-stats.json、aiy-pro-daily.json 的版本字段由本脚本同步",
            "研发中/探索中条目不宣称已上线、已定价或已产生收入",
            "任何页面不展示未核实的客户、收入、订单、融资或估值数字",
        ],
        "sources": {
            "product-assets.json": assets.get("updated", ""),
            "dev-status.json": dev.get("updated", ""),
            "aiy-pro-daily.json": (daily or {}).get("updated_at", ""),
            "future-lab.json": (load("future-lab.json") or {}).get("updated", ""),
            "aiy-pro-feed.json": (load("aiy-pro-feed.json") or {}).get("updated_at", ""),
        },
        "products": [
            {
                "id": p.get("id"),
                "name": p.get("name"),
                "brand": p.get("brand"),
                "version": p.get("version"),
                "status": p.get("status"),
                "status_label": p.get("status_label"),
                "updated": p.get("updated"),
                "archive": f"passport.html#{p.get('id')}",
            }
            for p in products
        ],
        "pages": {
            "home": "index.html",
            "products": "passport.html",
            "aiy": "aiy.html",
            "lab": "lab.html",
            "bugs": "bugs.html",
            "signals": "signals.html",
            "dev": "dev.html",
            "friday_room": "friday-room.html",
            "manju": "manju.html",
        },
        "friday_private": {
            "server_side_auth": True,
            "connected": True,
            "status": "已上线（受邀访问）",
            "note": "涉及内部经营、财务、估值与股权的资料不放在公开静态页面；受邀空间由 FRIDAY PRIVATE 服务端校验邀请等级、模块与有效期（WorkBuddy 常驻 Node.js 服务 + 本地 SQLite），公开页不含敏感数据，普通访客零请求。",
        },
        "reconciled": changes,
        "page_version_sync": page_sync,
        "conflicts": conflicts,
    }

    if args.check:
        print("MANIFEST CHECK", "drift" if (changes or conflicts) else "clean",
              f"changes={len(changes)} conflicts={len(conflicts)}")
        for c in changes + conflicts:
            print(" -", c)
        return 1 if (changes or conflicts) else 0

    write_json("site-manifest.json", manifest)
    print(f"manifest updated: {len(products)} products, {len(changes)} reconciled, {len(conflicts)} conflicts")
    for c in changes + conflicts:
        print(" -", c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
