#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每天抓取公开来源，生成 ai-money-notes.json（AI 商业化纪要）。
只用标准库；任一来源失败不影响其它来源；全部失败则退出非零、不覆盖旧文件。
"""
import json, re, sys, time, html, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

UA = "Mozilla/5.0 (compatible; ShimingNotesBot/1.0; +https://shiming-ai.github.io/shiming/)"
BJ = timezone(timedelta(hours=8))
AI_KW = re.compile(r"(?i)(\bai\b|llm|gpt|claude|gemini|agent|deepseek|openai|anthropic|model|inference|vibe|copilot|cursor|generative|robot)")
AI_KW_ZH = re.compile(r"(AI|人工智能|智能|大模型|智能体|Agent|GPT|Claude|Gemini|DeepSeek|通义|豆包|Kimi|文心|模型|算力)")
BIZ_KW = re.compile(r"(?i)(revenue|pricing|business|startup|saas|funding|raise|launch|maker|indie|side project|monetiz|profit|customer|market|growth)")
CODE_KW = re.compile(r"(?i)(code|coding|develop|cli|sdk|api|framework|library|compiler|terminal|ide\b)")
CREATE_KW = re.compile(r"(?i)(video|image|photo|design|art|music|voice|audio|film|animation|3d)")
MODEL_KW = re.compile(r"(?i)(deepseek|openai|anthropic|gpt|claude|gemini|llama|qwen|mistral|weights|llm|model)")
POLICY_KW = re.compile(r"(?i)(congress|senate|bill\b|policy|lawsuit|court|regulation|act\b|vietnam)")

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def clean(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    s = html.unescape(s)
    s = re.sub(r"\s*查看全文\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip()

def translate(text):
    """免费翻译接口；失败重试一次，仍失败原样返回。"""
    if not text or not re.search(r"[A-Za-z]", text):
        return text
    for attempt in range(2):
        try:
            q = urllib.parse.quote(text[:380])
            raw = get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q=" + q, timeout=15)
            data = json.loads(raw)
            out = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
            if out and re.search(r"[\u4e00-\u9fff]", out):
                return out.replace("您", "你")
        except Exception:
            time.sleep(0.8)
    return text

def classify(*texts):
    t = " ".join(x or "" for x in texts)
    if re.search(r"(?i)agent", t): return "AI Agent"
    if CREATE_KW.search(t): return "内容生成"
    if CODE_KW.search(t): return "开发工具"
    if BIZ_KW.search(t): return "商业化"
    if re.search(r"(?i)(model|llm|gpt|claude|gemini|deepseek|openai|benchmark)", t): return "模型"
    return "AI 产品"

def source_hn(since):
    url = ("https://hn.algolia.com/api/v1/search?tags=story"
           "&numericFilters=created_at_i%%3E%d,points%%3E60&hitsPerPage=60" % since)
    d = json.loads(get(url))
    out = []
    for h in d.get("hits", []):
        title = h.get("title") or ""
        if len(title.split()) < 3:
            continue
        if title.startswith("Ask HN"):
            continue
        if POLICY_KW.search(title):
            continue
        if not AI_KW.search(title) and not AI_KW.search(h.get("url") or ""):
            continue
        if not (BIZ_KW.search(title) or CREATE_KW.search(title) or CODE_KW.search(title)
                or MODEL_KW.search(title) or re.search(r"(?i)^(show|launch) hn", title)):
            continue
        if not h.get("url"):
            continue
        out.append({
            "title_orig": title,
            "url": h["url"],
            "source": "Hacker News",
            "metric": "▲ %d · %d 评论" % (h.get("points") or 0, h.get("num_comments") or 0),
            "note_orig": "",
            "score": (h.get("points") or 0),
        })
    return out

def source_github():
    raw = get("https://github.com/trending?since=daily")
    arts = re.findall(r'<article class="Box-row">(.*?)</article>', raw, re.S)
    out = []
    for a in arts:
        m = re.search(r'<h2[^>]*>.*?href="/([^"/]+/[^"/]+)"', a, re.S)
        if not m: continue
        repo = m.group(1)
        d = re.search(r'<p class="col-9[^"]*">(.*?)</p>', a, re.S)
        desc = clean(d.group(1)) if d else ""
        if not AI_KW.search(repo) and not AI_KW.search(desc):
            continue
        stars = re.search(r'([\d,]+)\s*stars today', a)
        out.append({
            "title_orig": repo.split("/")[1],
            "repo": repo,
            "url": "https://github.com/" + repo,
            "source": "GitHub Trending",
            "metric": ("今日 +%s stars" % stars.group(1)) if stars else "今日趋势项目",
            "note_orig": desc,
            "score": 300,
        })
    return out

def source_sspai(since):
    raw = get("https://sspai.com/feed")
    root = ET.fromstring(raw)
    out = []
    for it in root.findall("./channel/item")[:25]:
        title = clean(it.findtext("title"))
        desc = clean(it.findtext("description"))
        pub = it.findtext("pubDate") or ""
        try:
            ts = datetime.strptime(pub[:25].strip(), "%a, %d %b %Y %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=8))).timestamp()
        except Exception:
            ts = since
        if ts < since: continue
        if not AI_KW_ZH.search(title + " " + desc): continue
        out.append({
            "title_orig": title,
            "url": it.findtext("link") or "",
            "source": "少数派",
            "metric": "今日更新",
            "note_orig": desc[:120],
            "zh": True,
            "score": 200,
        })
    return out

def main():
    now = datetime.now(timezone.utc)
    since = int(now.timestamp()) - 86400
    cands, errors = [], []
    for fn in (lambda: source_hn(since), source_github, lambda: source_sspai(since)):
        try:
            cands.extend(fn())
        except Exception as e:
            errors.append("%s: %s" % (getattr(fn, "__name__", "src"), e))
    # 去重
    seen, uniq = set(), []
    for c in sorted(cands, key=lambda x: -x["score"]):
        k = (c["url"].split("?")[0].rstrip("/")).lower()
        if k in seen or not c["url"].startswith("http"):
            continue
        seen.add(k); uniq.append(c)

    # 配额：HN 2 · GitHub 2 · 少数派 1；不足按序补齐
    picks = []
    for src, n in (("Hacker News", 2), ("GitHub Trending", 2), ("少数派", 1)):
        got = 0
        for c in uniq:
            if c["source"] == src and c not in picks and got < n:
                picks.append(c); got += 1
    for c in uniq:
        if len(picks) >= 5: break
        if c not in picks: picks.append(c)
    picks = picks[:5]
    if not picks:
        print("no items", errors, file=sys.stderr)
        sys.exit(1)

    items = []
    for i, c in enumerate(picks, 1):
        if c.get("zh"):
            title = c["title_orig"]; note = c["note_orig"]
        elif c.get("repo"):
            title = c["repo"].split("/")[-1]; note = translate(c["note_orig"]) if c.get("note_orig") else ""
        else:
            title = translate(c["title_orig"])
            note = translate(c["note_orig"]) if c.get("note_orig") else ""
        if len(note) > 72:
            note = note[:70].rstrip(" ,，。.") + "…"
        items.append({
            "no": "%02d" % i,
            "tag": classify(c["title_orig"], c.get("note_orig", "")),
            "title": title,
            "title_orig": c["title_orig"],
            "note": note,
            "source": c["source"],
            "metric": c["metric"],
            "url": c["url"],
        })

    data = {
        "schema": 1,
        "date": now.astimezone(BJ).strftime("%Y-%m-%d"),
        "updated_at": now.astimezone(BJ).strftime("%Y-%m-%d %H:%M"),
        "items": items,
    }
    out = sys.argv[1] if len(sys.argv) > 1 else "ai-money-notes.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", out, "items", len(items), "errors", errors)

if __name__ == "__main__":
    main()
