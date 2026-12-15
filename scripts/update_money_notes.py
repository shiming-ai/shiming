#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 变现日报生成器（schema 2）

抓取中文 + 英文一手信息源（近 30 小时），交给 LLM 归纳为：
  - lead  今日主赛道一句话
  - hot   今日热点 5 条（事件 + 事实 + 「→ 机会」）
  - plays 变现玩法 4-6 条（难度 / 怎么做 / 成本账）

每天 3 次（早 / 午 / 晚）。任一来源失败不影响其它来源；LLM 失败则降级为
规则摘要（仍可发布，仅缺「机会」解读）。全部候选为空则退出非零，不覆盖旧文件。

只用标准库。LLM 走 GitHub Models（Actions 内置 GITHUB_TOKEN，permissions: models: read）。
"""
import json, os, re, sys, time, html, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone, timedelta

UA = "Mozilla/5.0 (compatible; ShimingNotesBot/1.0; +https://shiming-ai.github.io/shiming/)"
BJ = timezone(timedelta(hours=8))
WINDOW_H = 30
MAX_CAND = 30
PER_SRC = 5

AI_ZH = re.compile(r"(?i)(?<![A-Za-z])(?:AI|Agent|GPT|Claude|Gemini|DeepSeek|Kimi|Sora|Midjourney|Cursor|Copilot|OpenAI|Anthropic|NVIDIA|MiniMax)(?![A-Za-z])|人工智能|大模型|智能体|通义|豆包|文心|模型|算力|机器人|具身|多模态|生成式|可灵|即梦|智谱|月之暗面|阶跃|开源|提示词|数字人|短剧|漫剧")
AI_EN = re.compile(r"(?i)(\bai\b|llm|gpt|claude|gemini|agent|deepseek|openai|anthropic|cursor|copilot|generative|robot|model|vibe|sora|midjourney|nvidia)")
BIZ_EN = re.compile(r"(?i)(revenue|pricing|business|startup|saas|funding|raise|launch|maker|indie|side project|monetiz|profit|customer|market|growth|pricing|api|cli|sdk)")
POLICY_EN = re.compile(r"(?i)(congress|senate|bill\b|policy|lawsuit|court|regulation|act\b)")

FEEDS = [
    ("量子位", "https://www.qbitai.com/feed", lambda t: True),
    ("IT之家", "https://www.ithome.com/rss/", lambda t: bool(AI_ZH.search(t))),
    ("极客公园", "https://www.geekpark.net/rss", lambda t: bool(AI_ZH.search(t))),
    ("爱范儿", "https://www.ifanr.com/feed", lambda t: bool(AI_ZH.search(t))),
    ("少数派", "https://sspai.com/feed", lambda t: bool(AI_ZH.search(t))),
]


# ---------------------------------------------------------------- 基础工具
def get(url, timeout=20, retries=2):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1 + i)
    raise last


def clean(s, limit=None):
    s = s or ""
    s = re.sub(r"<!\[CDATA\[|\]\]>", "", s)
    s = html.unescape(s)
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        s = s[:limit].rstrip(" ,，。.") + "…"
    return s


def parse_ts(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        from email.utils import parsedate_to_datetime
        d = parsedate_to_datetime(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=BJ)
        return d.timestamp()
    except Exception:  # noqa: BLE001
        pass
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=BJ)
        return d.timestamp()
    except Exception:  # noqa: BLE001
        return None


def norm_url(u):
    u = (u or "").split("#")[0]
    u = re.sub(r"[?&](utm_[^=&]+|spm|from)=[^&]*", "", u)
    return u.rstrip("/").lower()


def parse_feed(raw):
    blocks = re.findall(r"<item[\s>].*?</item>", raw, re.S) + re.findall(r"<entry[\s>].*?</entry>", raw, re.S)
    out = []
    for b in blocks:
        mt = re.search(r"<title[^>]*>(.*?)</title>", b, re.S)
        title = clean(mt.group(1)) if mt else ""
        if not title:
            continue
        link = ""
        m = re.search(r"<link[^>]*rel=[\"']alternate[\"'][^>]*href=[\"']([^\"']+)[\"']", b)
        if not m:
            m = re.search(r"<link[^>]*href=[\"']([^\"']+)[\"']", b)
        if m:
            link = html.unescape(html.unescape(m.group(1)))
        else:
            m = re.search(r"<link[^>]*>\s*(https?://[^<\s]+)\s*</link>", b)
            if m:
                link = m.group(1)
        if not link.startswith("http"):
            continue
        parts = []
        for tag in ("description", "summary", "content", "content:encoded"):
            m2 = re.search(r"<%s[^>]*>(.*?)</%s>" % (re.escape(tag), re.escape(tag)), b, re.S)
            if m2:
                t = clean(m2.group(1))
                if t:
                    parts.append(t)
        summary = max(parts, key=len) if parts else ""
        mtm = re.search(r"<(?:pubDate|published|updated)[^>]*>([^<]+)<", b)
        ts = parse_ts(mtm.group(1)) if mtm else None
        out.append({"title": title, "url": link, "summary": summary, "ts": ts or 0})
    return out


# ---------------------------------------------------------------- 各信息源
def source_feeds(since, seen, errors):
    out = []
    for name, url, keep in FEEDS:
        try:
            items = parse_feed(get(url, timeout=25))
        except Exception as e:  # noqa: BLE001
            errors.append("%s: %s" % (name, e))
            continue
        for it in items:
            if it["ts"] < since:
                continue
            if norm_url(it["url"]) in seen:
                continue
            if not keep(it["title"] + " " + it["summary"]):
                continue
            out.append({"source": name, "title": it["title"], "summary": it["summary"][:200],
                        "url": it["url"], "ts": it["ts"], "metric": ""})
    return out


def source_hn(since, seen, errors):
    url = ("https://hn.algolia.com/api/v1/search?tags=story"
           "&numericFilters=created_at_i%%3E%d,points%%3E80&hitsPerPage=40" % since)
    out = []
    try:
        d = json.loads(get(url))
    except Exception as e:  # noqa: BLE001
        errors.append("Hacker News: %s" % e)
        return out
    for h in d.get("hits", []):
        title = h.get("title") or ""
        u = h.get("url") or ""
        if len(title.split()) < 3 or title.startswith("Ask HN") or not u.startswith("http"):
            continue
        if POLICY_EN.search(title) or norm_url(u) in seen:
            continue
        if not (AI_EN.search(title) or AI_EN.search(u)):
            continue
        if not (BIZ_EN.search(title) or AI_EN.search(title)):
            continue
        out.append({"source": "Hacker News", "title": title, "summary": "",
                    "url": u, "ts": h.get("created_at_i") or 0,
                    "metric": "▲ %d · %d 评论" % (h.get("points") or 0, h.get("num_comments") or 0)})
    return out


def source_github(since, seen, errors):
    out = []
    try:
        raw = get("https://github.com/trending?since=daily", timeout=25)
    except Exception as e:  # noqa: BLE001
        errors.append("GitHub Trending: %s" % e)
        return out
    # 趋势榜没有时间，按 4 小时前计，避免把它顶到最前面挤掉中文源
    now = time.time() - 4 * 3600
    for a in re.findall(r'<article class="Box-row">(.*?)</article>', raw, re.S):
        m = re.search(r'<h2[^>]*>.*?href="/([^"/]+/[^"/]+)"', a, re.S)
        if not m:
            continue
        repo = m.group(1)
        d = re.search(r'<p class="col-9[^"]*">(.*?)</p>', a, re.S)
        desc = clean(d.group(1)) if d else ""
        if not AI_EN.search(repo) and not AI_EN.search(desc):
            continue
        u = "https://github.com/" + repo
        if norm_url(u) in seen:
            continue
        stars = re.search(r'([\d,]+)\s*stars today', a)
        out.append({"source": "GitHub Trending", "title": repo.split("/")[1],
                    "summary": desc[:200], "url": u, "ts": now,
                    "metric": ("今日 +%s stars" % stars.group(1)) if stars else "今日趋势项目"})
    return out


def source_ph(since, seen, errors):
    out = []
    try:
        items = parse_feed(get("https://www.producthunt.com/feed", timeout=25))
    except Exception as e:  # noqa: BLE001
        errors.append("Product Hunt: %s" % e)
        return out
    for it in items:
        if it["ts"] < since or norm_url(it["url"]) in seen:
            continue
        if not AI_EN.search(it["title"] + " " + it["summary"]):
            continue
        out.append({"source": "Product Hunt", "title": it["title"], "summary": it["summary"][:200],
                    "url": it["url"], "ts": it["ts"], "metric": "今日发布"})
    return out


def pick_candidates(cands):
    cnt, out = {}, []
    for c in sorted(cands, key=lambda x: -x["ts"]):
        n = cnt.get(c["source"], 0)
        if n >= PER_SRC:
            continue
        cnt[c["source"]] = n + 1
        out.append(c)
        if len(out) >= MAX_CAND:
            break
    return out


# ---------------------------------------------------------------- LLM 归纳
SYS_PROMPT = (
    "你是「AI 变现日报」的主笔，读者是一人公司老板、独立开发者、内容创作者。"
    "你的写作要求：判断具体、动作可执行、账算得清。"
    "绝对不许编造任何事实或数字：只能使用给定素材中的信息，素材里没有出现的价格、时长、比例一律不写。"
    "你只输出一个 JSON 对象，不输出 markdown、不输出解释。"
)


def build_prompt(cands, today, slot):
    lines = []
    for i, c in enumerate(cands, 1):
        s = c["summary"][:110]
        extra = (" " + c["metric"]) if c.get("metric") else ""
        lines.append("[%d] %s｜%s%s%s" % (i, c["source"], c["title"], ("｜" + s) if s else "", extra))
    material = "\n".join(lines)
    return (
        "今天是 %s（北京时间，%s）。\n"
        "以下是过去 30 小时抓到的素材，每条带编号、来源、标题、摘要：\n\n%s\n\n"
        "请据此写一份《AI 变现日报》，只输出一个 JSON 对象，结构如下：\n"
        "{\n"
        "  \"lead\": \"今日主赛道一句话，不超过 38 字，要有判断（例：AI 视频从「生成片段」进化到「一条 prompt 成片」）\",\n"
        "  \"hot\": [\n"
        "    {\"src\": 素材编号, \"title\": \"事件标题，不超过 26 字，保留主体和关键数字\", "
        "\"detail\": \"具体事实，1-2 句，必须用上素材里的关键数字或日期，不超过 60 字\", "
        "\"chance\": \"对想用 AI 赚钱的个体意味着什么，不超过 42 字，要落到具体人群和动作，不要空话\"}\n"
        "  ],\n"
        "  \"plays\": [\n"
        "    {\"src\": 素材编号, \"level\": \"轻量 · 当天可做\" 或 \"需要一点积累\" 或 \"有门槛\", "
        "\"title\": \"玩法标题，动词开头，不超过 18 字\", "
        "\"body\": \"怎么做：2-3 步，具体到工具和动作，不超过 68 字\", "
        "\"cost\": \"成本或账怎么算，不超过 28 字；素材没有数字就写需要什么，不许编数字\"}\n"
        "  ]\n"
        "}\n\n"
        "规则：\n"
        "1. hot 恰好 5 条，来自不同素材，选与「AI 赚钱 / 内容生产 / 工具落地」最相关的。\n"
        "2. plays 4-6 条，必须基于素材里真实出现的新工具、新功能、新价格或新政策；玩法之间不许重复。\n"
        "3. 所有数字（价格、时长、分数、比例、日期）必须原样来自素材；没出现过的数字一个都不许写。\n"
        "4. 中文表述，不要出现「据悉」「值得一提」这类套话。\n"
        "5. 只输出 JSON。"
    ) % (today, slot, material)


def call_llm(cands, today, slot):
    token = os.environ.get("LLM_TOKEN") or ""
    if token:
        # 通用 OpenAI 兼容接口：默认 DeepSeek
        url = os.environ.get("LLM_URL") or "https://api.deepseek.com/chat/completions"
        model = os.environ.get("LLM_MODEL") or "deepseek-flash"
    else:
        token = os.environ.get("GITHUB_TOKEN") or ""
        if not token:
            raise RuntimeError("no LLM_TOKEN / GITHUB_TOKEN")
        url = os.environ.get("LLM_URL") or "https://models.github.ai/inference/chat/completions"
        model = os.environ.get("LLM_MODEL") or "openai/gpt-4o-mini"
    payload = {
        "model": model,
        "temperature": 0.4,
        "max_tokens": 1700,
        "messages": [
            {"role": "system", "content": SYS_PROMPT},
            {"role": "user", "content": build_prompt(cands, today, slot)},
        ],
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            ctype = r.headers.get("Content-Type", "")
            raw = r.read().decode("utf-8", "ignore")
            status = getattr(r, "status", 200)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "ignore")[:160]
        raise RuntimeError("llm http %s: %s" % (e.code, detail))
    preview = re.sub(r"\s+", " ", raw)[:120]
    if "json" not in ctype.lower():
        raise RuntimeError("llm non-JSON response: http=%s content-type=%s preview=%r" % (status, ctype, preview))
    try:
        resp = json.loads(raw)
        txt = resp["choices"][0]["message"]["content"]
    except Exception as e:  # noqa: BLE001
        raise RuntimeError("llm invalid JSON body: content-type=%s preview=%r (%s)" % (ctype, preview, e))
    return parse_json_block(txt)


def parse_json_block(txt):
    txt = (txt or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", txt, re.S)
    if m:
        txt = m.group(1).strip()
    i, j = txt.find("{"), txt.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no json in llm output")
    return json.loads(txt[i:j + 1])


def ref_idx(v, n):
    try:
        k = int(v)
        return k if 1 <= k <= n else None
    except Exception:  # noqa: BLE001
        return None


def norm_level(v):
    s = str(v or "").strip()
    if "轻" in s or "当天" in s:
        return "轻量 · 当天可做"
    if "门槛" in s and "一点" not in s:
        return "有门槛"
    if "积累" in s:
        return "需要一点积累"
    return s[:12] or "轻量 · 当天可做"


def build_from_llm(res, cands):
    hot, plays = [], []
    for h in (res.get("hot") or [])[:5]:
        if not isinstance(h, dict):
            continue
        i = ref_idx(h.get("src"), len(cands))
        if i is None:
            continue
        c = cands[i - 1]
        chance = str(h.get("chance") or "").strip()
        chance = re.sub(r"^(→\s*)?(机会|机会点)\s*[:：]\s*", "", chance)
        hot.append({
            "no": "", "title": str(h.get("title") or c["title"]).strip()[:44],
            "detail": str(h.get("detail") or "").strip()[:130],
            "chance": chance[:80],
            "source": c["source"], "url": c["url"],
        })
    for p in (res.get("plays") or [])[:6]:
        if not isinstance(p, dict):
            continue
        i = ref_idx(p.get("src"), len(cands))
        if i is None:
            continue
        c = cands[i - 1]
        plays.append({
            "no": "", "level": norm_level(p.get("level")),
            "title": str(p.get("title") or "").strip()[:24],
            "body": str(p.get("body") or "").strip()[:100],
            "cost": str(p.get("cost") or "").strip()[:50],
            "source": c["source"], "url": c["url"],
        })
    lead = str(res.get("lead") or "").strip()[:60]
    if not hot:
        raise ValueError("llm output has no valid hot items")
    return lead, hot, plays


def rules_fallback(cands, today, slot):
    """LLM 不可用时的降级：仍然输出结构化热点，但没有「机会」与玩法。"""
    seen_src, picked = set(), []
    for c in cands:
        if c["source"] in seen_src:
            continue
        seen_src.add(c["source"])
        picked.append(c)
    for c in cands:
        if len(picked) >= 5:
            break
        if c not in picked:
            picked.append(c)
    hot = [{
        "no": "", "title": c["title"][:44], "detail": c["summary"][:70],
        "chance": "", "source": c["source"], "url": c["url"],
    } for c in picked[:5]]
    return ("今日 AI 一线动态（%s，自动抓取）" % slot), hot, []


# ---------------------------------------------------------------- 主流程
def slot_of(dt):
    h = dt.hour
    if h < 11:
        return "早报"
    if h < 16:
        return "午报"
    return "晚报"


def gather_candidates(seen):
    now = datetime.now(timezone.utc)
    since = int(now.timestamp()) - WINDOW_H * 3600
    errors, cands = [], []
    for fn in (lambda: source_feeds(since, seen, errors),
               lambda: source_hn(since, seen, errors),
               lambda: source_github(since, seen, errors),
               lambda: source_ph(since, seen, errors)):
        try:
            cands.extend(fn())
        except Exception as e:  # noqa: BLE001
            errors.append("source: %s" % e)
    # 同一标题只留一条
    uniq, titles = [], set()
    for c in sorted(cands, key=lambda x: -x["ts"]):
        k = re.sub(r"\W+", "", c["title"])[:20]
        if k in titles:
            continue
        titles.add(k)
        uniq.append(c)
    return pick_candidates(uniq), errors


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f) or default
    except Exception:  # noqa: BLE001
        return default


def save_doc(out_path, old, lead, hot, plays, mode, now_bj):
    for i, h in enumerate(hot, 1):
        h["no"] = "%02d" % i
    for i, p in enumerate(plays, 1):
        p["no"] = "%02d" % i
    used_urls = [h["url"] for h in hot] + [p["url"] for p in plays]
    seen_list = list(dict.fromkeys(list(old.get("seen") or []) + used_urls))[-160:]
    sources = []
    for h in hot + plays:
        if h["source"] not in sources:
            sources.append(h["source"])
    doc = {
        "schema": 2,
        "issue": int(old.get("issue") or 0) + 1,
        "slot": slot_of(now_bj),
        "mode": mode,
        "date": now_bj.strftime("%Y-%m-%d"),
        "updated_at": now_bj.strftime("%Y-%m-%d %H:%M"),
        "lead": lead,
        "hot": hot,
        "plays": plays,
        "sources": sources,
        "seen": seen_list,
    }
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, out_path)
    print("wrote", out_path, "issue", doc["issue"], doc["slot"], "mode", mode,
          "hot", len(hot), "plays", len(plays))
    return doc


def cmd_candidates(out):
    now_bj = datetime.now(timezone.utc).astimezone(BJ)
    cands, errors = gather_candidates(set())
    if len(cands) < 3:
        print("not enough candidates", len(cands), errors, file=sys.stderr)
        sys.exit(1)
    data = {
        "date": now_bj.strftime("%Y-%m-%d"),
        "slot": slot_of(now_bj),
        "candidates": [{
            "i": i, "source": c["source"], "title": c["title"],
            "summary": c["summary"][:160], "url": c["url"], "metric": c.get("metric", ""),
        } for i, c in enumerate(cands, 1)],
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", out, "candidates", len(cands), "errors", errors)


def cmd_draft(draft_path, cands_path, out_path):
    draft = load_json(draft_path, None)
    cdata = load_json(cands_path, None)
    if not draft or not cdata:
        print("missing draft or candidates", file=sys.stderr)
        sys.exit(1)
    cands = [{"source": c.get("source", ""), "title": c.get("title", ""),
              "summary": c.get("summary", ""), "url": c.get("url", ""),
              "ts": 0, "metric": c.get("metric", "")}
             for c in cdata.get("candidates", [])]
    lead, hot, plays = build_from_llm(draft, cands)
    old = load_json(out_path, {})
    now_bj = datetime.now(timezone.utc).astimezone(BJ)
    save_doc(out_path, old, lead, hot, plays, "draft", now_bj)


def main():
    args = sys.argv[1:]
    if args and args[0] == "--candidates":
        cmd_candidates(args[1] if len(args) > 1 else "candidates.json")
        return
    if args and args[0] == "--draft":
        if len(args) < 3:
            print("usage: --draft draft.json candidates.json [ai-money-notes.json]", file=sys.stderr)
            sys.exit(2)
        cmd_draft(args[1], args[2], args[3] if len(args) > 3 else "ai-money-notes.json")
        return

    out_path = args[0] if args else "ai-money-notes.json"
    now_bj = datetime.now(timezone.utc).astimezone(BJ)
    old = load_json(out_path, {})
    seen = set(x for x in (old.get("seen") or []) if isinstance(x, str))
    cands, errors = gather_candidates(seen)
    if len(cands) < 3:
        print("not enough candidates", len(cands), errors, file=sys.stderr)
        sys.exit(1)
    today = now_bj.strftime("%Y-%m-%d")
    slot = slot_of(now_bj)
    mode = "llm"
    try:
        res = call_llm(cands, today, slot)
        lead, hot, plays = build_from_llm(res, cands)
    except Exception as e:  # noqa: BLE001
        errors.append("llm: %s" % e)
        mode = "rules"
        lead, hot, plays = rules_fallback(cands, today, slot)
    # 保护：今天已有完整版（llm / draft），LLM 又临时不可用时，不用降级版覆盖
    if mode == "rules" and old.get("mode") in ("llm", "draft") and old.get("date") == today:
        print("llm unavailable, keep earlier brief of today; mode=%s issue=%s errors=%s" % (old.get("mode"), old.get("issue"), errors))
        return
    save_doc(out_path, old, lead, hot, plays, mode, now_bj)
    print("cands", len(cands), "mode", mode, "errors", errors)


if __name__ == "__main__":
    main()
