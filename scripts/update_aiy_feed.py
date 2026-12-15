#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI营 Pro · 每日真实内容流（aiy-pro-feed.json）

从公开 RSS 抓取 AI / 商业 / 工具类新条目，去重后按天追加到内容库，
让官网「今日更新」每天真的多出几条可核验的内容，而不是只在固定池里轮换。

- 只用标准库（与 update_money_notes.py 共用解析工具）
- 每条内容保留真实标题、摘要、来源、原文链接、发布时间
- 只追加、不修改已收录条目；失败时保留旧库并正常退出（不阻断其他步骤）
"""
import argparse
import datetime
import hashlib
import html as html_mod
import urllib.parse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update_money_notes import (  # noqa: E402
    AI_EN,
    AI_ZH,
    clean,
    get,
    norm_url,
    parse_feed,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEED_PATH = os.path.join(ROOT, "aiy-pro-feed.json")
BJ = datetime.timezone(datetime.timedelta(hours=8))

# (名称, URL, 过滤方式, 单次最多取几条)
#   zh_all  : 中文源，全部保留
#   zh_ai   : 中文源，标题/摘要命中 AI 关键词才保留
#   en_all  : 英文源，主题本身就是 AI，全部保留
#   en_ai   : 英文源，需命中 AI 且与产品/商业相关
#   en_biz  : 英文源，需命中 AI/商业关键词
SOURCES = [
    ("量子位", "https://www.qbitai.com/feed", "zh_all", 3),
    ("IT之家", "https://www.ithome.com/rss/", "zh_ai", 3),
    ("爱范儿", "https://www.ifanr.com/feed", "zh_ai", 2),
    ("Product Hunt", "https://www.producthunt.com/feed", "en_ai", 2),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/", "en_all", 2),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml", "en_all", 1),
    ("OpenAI", "https://openai.com/news/rss.xml", "en_all", 1),
    ("MIT Tech Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed/", "en_ai", 1),
]

BIZ_EN = re.compile(
    r"(?i)(revenue|pricing|business|startup|saas|funding|raise|launch|maker|indie|side project|"
    r"monetiz|profit|customer|market|growth|api|sdk|show hn|tool|agent|app|plugin|workflow)"
)

NOISE = re.compile(
    r"(?i)(图标|壁纸|表情包|抽奖|促销|打折|优惠券|明星|绯闻|八卦|跌破|涨停|增持|减持|盲订|"
    r"icon update|wallpaper|giveaway|coupon|holiday magic|norad)"
)

# 中文源标题必须出现明确的 AI 关键词，避免泛科技新闻混入
AI_TITLE = re.compile(
    r"(?i)(?<![A-Za-z])(?:AI|Agent|GPT|Claude|Gemini|DeepSeek|Kimi|Sora|OpenAI|Anthropic|Nvidia|MiniMax|Copilot|Cursor)(?![A-Za-z])"
    r"|人工智能|大模型|智能体|通义|豆包|文心|模型|算力|机器人|具身|多模态|生成式|AIGC|可灵|即梦|智谱|月之暗面|阶跃|短剧|漫剧|提示词|数字人"
)

# 分类：顺序即优先级，先命中者生效
CATS = [
    ("商业案例", re.compile(
        r"(?i)(融资|估值|营收|收入|付费|订阅|定价|上市|收购|利润|用户破|用户超|商业化|"
        r"funding|raises\s+\$|valuation|revenue|pricing|subscri|profit|acquisition|ipo\b|1 million users|run rate)"
    )),
    ("行业信号", re.compile(
        r"(?i)(报告|数据|研究|调查|政策|监管|法院|诉讼|侵权|下架|版权|市场|趋势|预测|元年|白皮书|图谱|"
        r"survey|report|study|regulation|lawsuit|court|market|forecast|trend|enterprise ai)"
    )),
    ("实操方法", re.compile(
        r"(?i)(教程|指南|实测|测评|上手|体验|工作流|提示词|怎么|如何|避坑|"
        r"tutorial|guide|how to|workflow|prompt|review|hands-on|walkthrough)"
    )),
    ("工具上新", re.compile(
        r"(?i)(发布|上线|推出|开源|更新|新功能|插件|工具|应用|客户端|模型|"
        r"launch|release|open[- ]sourc|introduc|new feature|app\b|tool|api|agent|plugin|model)"
    )),
]


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return default


def norm_title(t):
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", (t or "").lower())


def item_id(url, title):
    return hashlib.sha1((norm_url(url) or norm_title(title)).encode("utf-8")).hexdigest()[:12]


def classify(title, summary, source=""):
    for name, rx in CATS:
        if rx.search(title or ""):
            return name
    if summary:
        for name, rx in CATS:
            if name == "工具上新":
                continue
            if rx.search(summary):
                return name
    if source in ("Product Hunt", "Hugging Face"):
        return "工具上新"
    return "AI 动态"


def tidy_summary(s, source):
    s = clean(s or "")
    s = re.sub(r"^(IT之家|量子位|爱范儿)\s*\d+\s*月\s*\d+\s*日(消息|报道)[，,：:]?\s*", "", s)
    s = re.sub(r"(Discussion|Link)\s*\|?\s*", " ", s)
    s = re.sub(r"(Article URL|Comments URL):\s*https?://\S+", " ", s)
    s = re.sub(r"(阅读原文|广告声明|相关阅读|原标题：).*$", "", s)
    s = re.sub(r"\s+", " ", s).strip(" -|")
    if len(s) > 130:
        s = s[:130].rstrip(" ,，。.;；") + "…"
    if not s and source == "Hacker News":
        s = "Hacker News 社区讨论"
    return s


def keep_item(kind, title, summary):
    t = (title or "") + " " + (summary or "")
    if kind == "zh_all":
        return True
    if kind == "zh_ai":
        return bool(AI_TITLE.search(title or ""))
    if kind == "en_all":
        return True
    if kind == "en_ai":
        return bool(AI_EN.search(title or "") or AI_ZH.search(title or ""))
    if kind == "en_biz":
        return bool(AI_EN.search(t) and BIZ_EN.search(t))
    return False


def fetch_source(args):
    name, url, kind, cap = args
    err = None
    items = []
    try:
        items = parse_feed(get(url, timeout=20, retries=1))
    except Exception as e:  # noqa: BLE001
        err = "%s: %s" % (name, e)
    return name, url, kind, cap, items, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", default=FEED_PATH)
    ap.add_argument("--window-hours", type=int, default=32)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--date", default="", help="覆盖北京日期（测试用）YYYY-MM-DD")
    ns = ap.parse_args()

    now = time.time()
    nowdt = datetime.datetime.now(BJ)
    if ns.date:
        y, m, d = [int(x) for x in ns.date.split("-")]
        today = datetime.date(y, m, d)
        nowdt = nowdt.replace(year=y, month=m, day=d)
    else:
        today = nowdt.date()
    today_iso = today.isoformat()

    feed = load(ns.feed, {})
    if not isinstance(feed, dict) or feed.get("schema") != 1:
        feed = {
            "schema": 1,
            "started": today_iso,
            "total": 0,
            "sources": {},
            "days": [],
            "items": [],
        }
    feed.setdefault("items", [])
    feed.setdefault("days", [])
    feed.setdefault("sources", {})

    known = {it.get("id") for it in feed["items"] if isinstance(it, dict)}
    known_titles = {norm_title(it.get("title")) for it in feed["items"] if isinstance(it, dict)}

    results = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for r in ex.map(fetch_source, SOURCES):
            results.append(r)

    errors = []
    pool = []
    cutoff = now - ns.window_hours * 3600
    for name, url, kind, cap, items, err in results:
        if err:
            errors.append(err)
            continue
        picked = 0
        for it in sorted(items, key=lambda x: x.get("ts") or 0, reverse=True):
            if picked >= cap:
                break
            ts = it.get("ts") or 0
            if ts and ts < cutoff:
                continue
            title = clean(it.get("title"))
            summary = tidy_summary(it.get("summary"), name)
            if not title or not keep_item(kind, title, summary):
                continue
            if NOISE.search(title):
                continue
            cat0 = classify(title, summary, name)
            if name == "IT之家" and cat0 == "AI 动态":
                continue
            url2 = it.get("url", "")
            for _ in range(3):
                u2 = html_mod.unescape(url2)
                if u2 == url2:
                    break
                url2 = u2
            _parts = urllib.parse.urlsplit(url2)
            _qs = [(k, v) for k, v in urllib.parse.parse_qsl(_parts.query, keep_blank_values=True)
                   if not k.lower().startswith("utm_") and k.lower() not in ("spm", "from", "ref")]
            url2 = urllib.parse.urlunsplit((_parts.scheme, _parts.netloc, _parts.path, urllib.parse.urlencode(_qs), ""))
            iid = item_id(url2, title)
            nt = norm_title(title)
            if iid in known or (nt and nt in known_titles):
                continue
            known.add(iid)
            if nt:
                known_titles.add(nt)
            pub = ""
            if ts:
                pub = datetime.datetime.fromtimestamp(ts, BJ).strftime("%m-%d %H:%M")
            pool.append({
                "id": iid,
                "ts": int(ts or now),
                "pub": pub,
                "title": title[:110],
                "summary": summary,
                "source": name,
                "url": url2,
                "cat": cat0,
            })
            picked += 1

    # 按分类优先级与发布时间排序，再按来源均衡挑选，避免单源刷屏
    cat_rank = {"商业案例": 0, "工具上新": 1, "实操方法": 2, "行业信号": 3, "AI 动态": 4}
    pool.sort(key=lambda x: (cat_rank.get(x["cat"], 9), -x["ts"]))
    chosen = []
    src_count = {}
    max_per_src = 3
    for it in pool:
        if len(chosen) >= ns.limit:
            break
        if src_count.get(it["source"], 0) >= max_per_src:
            continue
        src_count[it["source"]] = src_count.get(it["source"], 0) + 1
        chosen.append(it)
    # 同一来源内部按时间倒序更自然：整体再按时间倒序
    chosen.sort(key=lambda x: -x["ts"])

    added = len(chosen)
    stamp = nowdt.strftime("%Y-%m-%d %H:%M")
    for it in chosen:
        it["date"] = today_iso
        it["added_at"] = stamp
        feed["sources"][it["source"]] = int(feed["sources"].get(it["source"], 0)) + 1
    feed["items"] = chosen + feed["items"]
    feed["total"] = int(feed.get("total") or 0) + added
    feed["items"] = feed["items"][:600]

    day_entry = None
    for d in feed["days"]:
        if isinstance(d, dict) and d.get("date") == today_iso:
            day_entry = d
            break
    if day_entry is None:
        day_entry = {"date": today_iso, "added": 0}
        feed["days"].append(day_entry)
    day_entry["added"] = int(day_entry.get("added") or 0) + added
    if ns.date:
        # 测试模式只改内存中的日期，不影响真实历史顺序
        pass
    feed["days"] = sorted(feed["days"], key=lambda x: x.get("date", ""))[-90:]
    feed["started"] = feed.get("started") or today_iso
    feed["updated_at"] = stamp

    tmp = ns.feed + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, ns.feed)

    print(
        "AIY FEED: date=%s added=%d total=%d days=%d sources=%d errors=%s titles=%s"
        % (
            today_iso,
            added,
            feed["total"],
            len([d for d in feed["days"] if d.get("added")]),
            len(feed["sources"]),
            errors[:3],
            " | ".join(x["title"][:24] for x in chosen[:4]),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
