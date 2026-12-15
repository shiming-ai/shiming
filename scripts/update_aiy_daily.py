#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每天生成官网「AI营 Pro · 今日」内容快照 aiy-pro-daily.json。
只用标准库。读取 scripts/aiy_pro_pool.json（来自 AI营 Pro v7.0 内容库的紧凑摘要）
与当天的 ai-money-notes.json，按日期轮换今日玩法 / 机会 / 趋势 / 案例 / 工具 / 任务，
并同步当天 AI 变现日报的头条，让官网 AI营 展示每天都有新鲜内容可看。
"""
import json
import os
import subprocess
import sys
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POOL = os.path.join(ROOT, "scripts", "aiy_pro_pool.json")
NOTES = os.path.join(ROOT, "ai-money-notes.json")
FEED = os.path.join(ROOT, "aiy-pro-feed.json")
OUT = os.path.join(ROOT, "aiy-pro-daily.json")
WEEK = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def main():
    args = [a for a in sys.argv[1:]]
    date_override = None
    if "--date" in args:
        i = args.index("--date")
        date_override = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    out_path = args[0] if args else OUT
    pool = load(POOL, {})
    if not pool or not pool.get("plays"):
        print("missing aiy_pro_pool.json", file=sys.stderr)
        return 1
    notes = load(NOTES, {}) or {}
    stats = load(os.path.join(ROOT, "aiy-pro-stats.json"), {}) or {}
    # 每次生成快照前先真实追加新内容（可被 AIY_SKIP_FEED=1 跳过，用于外部已单独抓取的场景）
    if not os.environ.get("AIY_SKIP_FEED"):
        cmd = [sys.executable, os.path.join(ROOT, "scripts", "update_aiy_feed.py")]
        if date_override:
            cmd += ["--date", date_override]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=150)
            out_line = [ln for ln in (r.stdout or "").splitlines() if "AIY FEED:" in ln]
            if out_line:
                print(out_line[-1][:300])
            if r.returncode != 0:
                print("feed refresh failed, keep existing feed:", (r.stderr or "")[:200], file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("feed refresh error, keep existing feed:", e, file=sys.stderr)
    feed = load(FEED, {}) or {}

    tz = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(tz)
    if date_override:
        y, m, d = [int(x) for x in date_override.split("-")]
        today = datetime.date(y, m, d)
    else:
        today = now.date()
    day = today.toordinal()
    today_iso = today.isoformat()

    # 今日真实新增内容（来自 update_aiy_feed.py 抓取的公开来源）
    feed_items = feed.get("items") if isinstance(feed.get("items"), list) else []
    today_items = [it for it in feed_items if isinstance(it, dict) and it.get("date") == today_iso]
    today_items.sort(key=lambda x: -(x.get("ts") or 0))
    new_items = [{
        "title": it.get("title", ""),
        "summary": it.get("summary", ""),
        "source": it.get("source", ""),
        "url": it.get("url", ""),
        "cat": it.get("cat", "AI 动态"),
        "pub": it.get("pub", ""),
    } for it in today_items[:8]]
    day_added = {}
    for d in feed.get("days") or []:
        if isinstance(d, dict) and d.get("date"):
            day_added[d["date"]] = int(d.get("added") or 0)
    today_added = day_added.get(today_iso, 0)
    streak = 0
    cur = today if today_added > 0 else today - datetime.timedelta(days=1)
    while day_added.get(cur.isoformat(), 0) > 0:
        streak += 1
        cur -= datetime.timedelta(days=1)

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
        "new": today_added,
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
            "new_today": today_added,
        },
        "new_items": new_items,
        "live": {
            "today_added": today_added,
            "total": int(feed.get("total") or 0),
            "days": len([d for d in day_added.values() if d > 0]),
            "continuous_days": streak,
            "sources_count": len(feed.get("sources") or {}),
            "sources": feed.get("sources") or {},
            "started": feed.get("started") or today_iso,
            "updated_at": feed.get("updated_at") or "",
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
    # 让既有定时任务的 git commit 自动带上内容库文件（只暂存，不提交）
    if not os.environ.get("AIY_NO_STAGE") and os.path.isdir(os.path.join(ROOT, ".git")):
        try:
            subprocess.run(["git", "-C", ROOT, "add", "aiy-pro-feed.json", "aiy-pro-daily.json"],
                           capture_output=True, text=True, timeout=20)
        except Exception:  # noqa: BLE001
            pass
    print(
        "wrote %s %s play=%s intel=%s issue=%s mode=%s history=%d new=%d total=%d"
        % (out_path, doc["date"], play.get("name"), bool(intel), notes_issue, notes_mode, len(history), today_added, doc["live"]["total"])
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
