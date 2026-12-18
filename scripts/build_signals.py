#!/usr/bin/env python3
"""Build site-signals.json from verified, public site data only.

No fabricated events. Every item carries its source file and date.
Run: python3 scripts/build_signals.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site-signals.json"
CST = timezone(timedelta(hours=8))


def load(name: str):
    p = ROOT / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: cannot parse {name}: {exc}", file=sys.stderr)
        return None


def valid_date(v: str | None) -> bool:
    if not isinstance(v, str):
        return False
    try:
        datetime.strptime(v[:10], "%Y-%m-%d")
        return True
    except ValueError:
        return False


def main() -> int:
    warnings: list[str] = []
    items: list[dict] = []
    sources: dict[str, str] = {}

    assets = load("product-assets.json")
    if assets and isinstance(assets.get("products"), list):
        sources["product-assets.json"] = assets.get("updated", "")
        for p in assets["products"]:
            if not p.get("updated") or not valid_date(p["updated"]):
                warnings.append(f"product {p.get('id')} missing valid updated date")
                continue
            status = p.get("status_label") or p.get("status") or ""
            ver = f" · {p['version']}" if p.get("version") else ""
            items.append({
                "date": p["updated"],
                "kind": "product",
                "kicker": "产品动态",
                "title": f"{p['name']}{ver} · {status}",
                "summary": p.get("tagline", ""),
                "href": f"passport.html#{p['id']}",
                "source": "product-assets.json",
            })
    else:
        warnings.append("product-assets.json missing or invalid")

    notes = load("ai-money-notes.json")
    if notes and isinstance(notes.get("hot"), list) and notes.get("date"):
        sources["ai-money-notes.json"] = notes.get("updated_at") or notes.get("date", "")
        issue = f" · 第 {notes['issue']} 期" if notes.get("issue") else ""
        lead = notes.get("lead") or (notes["hot"][0].get("title") if notes["hot"] else "")
        items.append({
            "date": notes["date"],
            "kind": "brief",
            "kicker": "商业情报",
            "title": f"AI 变现日报{issue}",
            "summary": lead,
            "href": "index.html#notes",
            "source": "ai-money-notes.json",
        })
    else:
        warnings.append("ai-money-notes.json has no valid hot items")

    daily = load("aiy-pro-daily.json")
    if daily and daily.get("date") and isinstance(daily.get("play"), dict):
        sources["aiy-pro-daily.json"] = daily.get("updated_at") or daily.get("date", "")
        play = daily["play"].get("name") or ""
        items.append({
            "date": daily["date"],
            "kind": "daily",
            "kicker": "AI营 每日更新",
            "title": f"今日推荐玩法：{play}" if play else "AI营 Pro 今日内容已更新",
            "summary": (daily["play"].get("desc") or "")[:110],
            "href": "index.html#pro",
            "source": "aiy-pro-daily.json",
        })
    else:
        warnings.append("aiy-pro-daily.json missing play/date")

    lab = load("future-lab.json")
    if lab and isinstance(lab.get("items"), list) and lab["items"]:
        sources["future-lab.json"] = lab.get("updated", "")
        names = " / ".join(x["name"] for x in lab["items"][:3])
        wants: list[str] = []
        for x in lab["items"]:
            for w in x.get("looking_for") or []:
                if w not in wants:
                    wants.append(w)
        d = lab.get("updated") if valid_date(lab.get("updated")) else datetime.now(CST).strftime("%Y-%m-%d")
        items.append({
            "date": d,
            "kind": "lab",
            "kicker": "未来实验室",
            "title": f"{len(lab['items'])} 个探索方向开放共创",
            "summary": names + (" 等" if len(lab["items"]) > 3 else ""),
            "href": "lab.html",
            "source": "future-lab.json",
        })
        items.append({
            "date": d,
            "kind": "cooperation",
            "kicker": "正在寻找",
            "title": "共创资源与首批内测伙伴",
            "summary": " / ".join(wants[:4]),
            "href": "lab.html#interest",
            "source": "future-lab.json",
        })
    else:
        warnings.append("future-lab.json missing items")

    # Deduplicate by (title, date), sort by date desc then order
    seen = set()
    clean = []
    for it in sorted(items, key=lambda x: x["date"], reverse=True):
        key = (it["title"], it["date"])
        if key in seen:
            continue
        seen.add(key)
        clean.append(it)

    payload = {
        "schema": 1,
        "generated_by": "scripts/build_signals.py",
        "generated_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "note": "由站内已核实公开数据生成；不包含访客数据、未公开经营数据或预测。",
        "sources": sources,
        "warnings": warnings,
        "items": clean[:8],
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK site-signals.json items={len(payload['items'])} warnings={len(warnings)}")
    for w in warnings:
        print("WARN:", w)
    if not clean:
        print("FAIL: no signals generated", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
