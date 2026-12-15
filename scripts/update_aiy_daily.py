#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每天生成官网「AI营 Pro · 今日」内容快照 aiy-pro-daily.json。
只用标准库。读取 scripts/aiy_pro_pool.json（来自 AI营 Pro v7.0 内容库的紧凑摘要）
与当天的 ai-money-notes.json，按日期轮换今日玩法 / 机会 / 趋势 / 案例 / 工具 / 任务，
并同步当天 AI 变现日报的头条，让官网 AI营 展示每天都有新鲜内容可看。
"""
import json
import os
import sys
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POOL = os.path.join(ROOT, "scripts", "aiy_pro_pool.json")
NOTES = os.path.join(ROOT, "ai-money-notes.json")
OUT = os.path.join(ROOT, "aiy-pro-daily.json")
WEEK = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def main():
    out_path = sys.argv[1] if len(sys.argv) > 1 else OUT
    pool = load(POOL, {})
    if not pool or not pool.get("plays"):
        print("missing aiy_pro_pool.json", file=sys.stderr)
        return 1
    notes = load(NOTES, {}) or {}
    stats = load(os.path.join(ROOT, "aiy-pro-stats.json"), {}) or {}

    tz = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(tz)
    today = now.date()
    day = today.toordinal()

    plays = pool["plays"]
    # 若内容库自带当天推荐（日期一致），优先采用；否则按日期确定性轮换
    play = plays[day % len(plays)]
    if today.isoformat() == pool.get("updated"):
        for p in plays:
            if p.get("id") == "p11":
                play = p
                break

    radar_items = (pool.get("radar") or {}).get("items") or []
    radar = radar_items[day % len(radar_items)] if radar_items else {}
    top_items = (pool.get("topmoney") or {}).get("items") or []
    trend = top_items[day % len(top_items)] if top_items else {}
    topics = (pool.get("trending") or {}).get("topics") or []
    topic = topics[day % len(topics)] if topics else {}
    case_items = (pool.get("cases") or {}).get("items") or []
    case = case_items[day % len(case_items)] if case_items else {}
    tool_items = (pool.get("tools") or {}).get("items") or []
    tool = tool_items[(day * 7) % len(tool_items)] if tool_items else {}
    missions = pool.get("missions") or []
    mission_idx = 0 if play.get("id") == "p11" else (day % len(missions))
    mission = missions[mission_idx % len(missions)] if missions else {}

    hot = notes.get("hot") or []
    intel = {}
    if hot:
        h = hot[0]
        intel = {
            "no": h.get("no", "01"),
            "title": h.get("title", ""),
            "detail": h.get("detail", ""),
            "chance": h.get("chance", ""),
            "source": h.get("source", ""),
            "url": h.get("url", ""),
        }

    notes_date = notes.get("date")
    is_today = notes_date == today.isoformat()
    notes_issue = notes.get("issue") if is_today else None
    notes_mode = notes.get("mode") if is_today else None
    notes_slot = notes.get("slot") if is_today else None

    prev = load(out_path, {}) or {}
    history = prev.get("history") if isinstance(prev.get("history"), list) else []
    entry = {
        "date": today.isoformat(),
        "play": play.get("name", ""),
        "trend": trend.get("name", ""),
        "intel": (intel.get("title") or "")[:48],
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
    }
    history = [x for x in history if isinstance(x, dict) and x.get("date") != today.isoformat()]
    history.append(entry)
    history = history[-7:]

    doc = {
        "schema": 1,
        "date": today.isoformat(),
        "weekday": WEEK[today.weekday()],
        "label": "%d月%d日 · %s" % (today.month, today.day, WEEK[today.weekday()]),
        "updated_at": now.strftime("%Y-%m-%d %H:%M"),
        "source": pool.get("source", "AI营 Pro 内容库"),
        "version": (stats.get("version") or "v7.0"),
        "play": play,
        "mission": mission,
        "radar": radar,
        "trend": trend,
        "topic": {
            "rank": topic.get("rank"),
            "cat": topic.get("cat"),
            "title": topic.get("title"),
            "why": topic.get("why"),
            "heat": topic.get("heat"),
            "tag": topic.get("tag"),
        },
        "case": case,
        "tool": tool,
        "intel": intel,
        "intel_meta": {
            "issue": notes_issue,
            "slot": notes_slot,
            "mode": notes_mode,
            "date": notes_date,
            "hot_count": len(hot) if is_today else 0,
            "plays_count": len(notes.get("plays") or []) if is_today else 0,
        },
        "fresh": {
            "rotated": 5,
            "notes_today": bool(is_today and hot),
            "issue": notes_issue,
        },
        "totals": {
            "plays": len(plays),
            "tools": (pool.get("tools") or {}).get("total") or len(tool_items),
            "cases": (stats.get("stats") or {}).get("cases"),
            "cases_real": (stats.get("stats") or {}).get("cases_real"),
            "cases_structured": (stats.get("stats") or {}).get("cases_structured"),
            "radar": len(radar_items),
            "topmoney": len(top_items),
        },
        "history": history,
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out_path)
    print(
        "wrote %s %s play=%s intel=%s issue=%s mode=%s history=%d"
        % (out_path, doc["date"], play.get("name"), bool(intel), notes_issue, notes_mode, len(history))
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
