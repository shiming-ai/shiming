#!/usr/bin/env python3
"""Build intel-briefs.json from the real public AI营 Pro daily items.

Facts stay in the source item (title / summary / source / url / pub). Each item
gets a tailored editorial analysis from intel-editorial.json when available;
otherwise a category-based fallback is used and marked as rules-based. The
output keeps only visitor-facing fields (no internal paths, logs or timestamps).

Usage: python3 scripts/build_intel_briefs.py [--limit 8]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "intel-briefs.json"
EDITORIAL = ROOT / "intel-editorial.json"

RULE = {
    "工具上新": {
        "value": "新工具或新能力出现，可能改变某类内容生产、研发或服务交付的成本结构。",
        "why": "工具变化通常最先反映在交付成本上；值得看它替代了流程里的哪一步人工。",
        "how": "挑一个自己真实的小任务，用 30–60 分钟做前后对比；只保留确实省时的环节。",
        "judge": "适合小成本验证，不建议只凭发布消息付费或囤额度；机会更可能在「会用它解决具体问题」的服务里。",
    },
    "AI 动态": {
        "value": "头部产品或平台的更新，往往会影响用户入口、内容分发或工作流习惯。",
        "why": "平台能力边界变化时，依附其上的工具、内容和服务的做法也可能跟着调整。",
        "how": "关注官方说明和真实上手体验，判断它是否触及你正在做的内容、服务或产品流程。",
        "judge": "先观察、再小范围试；不要只根据一条更新就投入重资源。",
    },
    "行业信号": {
        "value": "行业报告或政策/舆情信号，反映需求、成本或合规环境正在发生的变化。",
        "why": "环境变化会影响获客、定价和产品边界；早一点看到，能少做无效投入。",
        "how": "把信号转成一句可验证的问题，去问 2–3 个目标用户，或查一份原始报告。",
        "judge": "先当决策背景，不作短期机会结论；若与你的行业直接相关，值得持续跟踪。",
    },
    "商业案例": {
        "value": "真实产品或商业事件提供了一份可拆解的定价、交付或成本参照。",
        "why": "看别人怎么收钱、成本花在哪，比只看热闹更能帮自己判断是否值得进入。",
        "how": "拆成三栏：客户是谁、为什么付钱、钱花在哪；再看哪一栏你能做得更轻或更专。",
        "judge": "更适合借鉴商业结构，而不是复制品牌或产品表面；先找细分需求验证。",
    },
    "实操方法": {
        "value": "可执行的方法或经验，能直接用来改进内容、运营、交付或学习流程。",
        "why": "方法的价值在于今天就能试；低成本试一次，比收藏十个教程更有用。",
        "how": "只选其中一个最小步骤，今天做一遍并记录结果；无效就停，有效再固化。",
        "judge": "适合把方法变成自己的模板或服务流程，先验证效果，再考虑对外收费。",
    },
}
DEFAULT_RULE = RULE["AI 动态"]

# Avoid repeating the exact same fallback sentence across items: append a short
# keyword-specific angle so every analysis has its own entry point.
KEYWORD_HINTS = [
    (re.compile(r"(短剧|漫剧|视频|配音|语音|TTS|数字人)", re.I),
     "先用自己的一条内容或一次客户沟通做对照，看它在配音、字幕或粗剪上省下多少时间。",
     "内容生产成本下降后，差异化更取决于选题、脚本与稳定交付，而不是模型本身。"),
    (re.compile(r"(开源|推理|模型|GPU|Token|算力|本地方案)", re.I),
     "先核对它是否真的降低了你当前流程的成本或使用门槛，再考虑替换。",
     "成本下降会带来更多小团队可做的场景；先算自己的账，不照搬发布数据。"),
    (re.compile(r"(融资|估值|营收|收入|定价|订阅|付费|上市|收购)", re.I),
     "把文中的金额与估值当作当事方口径，不要直接当成行业基准或自己的预期。",
     "收入与融资数字只能当线索；真正可验证的是付费意愿和复购，不是新闻标题。"),
    (re.compile(r"(政策|监管|调查|报告|欧洲|合规|诉讼)", re.I),
     "判断它是否与你所在行业、客户或渠道直接相关，再决定要不要跟进。",
     "政策与舆情通常滞后传导；先看合规成本和用户信任是否受影响。"),
    (re.compile(r"(Agent|智能体|工作流|自动化)", re.I),
     "把重复步骤拆出来，做一个最小流程试点，记录省下的时间和出错率。",
     "机会在「替人完成一段具体流程」，而不是再做一个万能助手。"),
    (re.compile(r"(安全|攻击|漏洞|黑客|风险)", re.I),
     "同时看「风险被放大了多少」和「防守方能用的工具是什么」，再决定要不要调整预算。",
     "安全类话题容易情绪化；可验证的需求是合规、备份、权限和审计，而不是恐惧本身。"),
    (re.compile(r"(硬件|手机|汽车|芯片|终端)", re.I),
     "先看它改变了谁的购买理由和使用场景，不要只看参数或演示效果。",
     "硬件周期长、渠道重；中小团队更适合先做配套软件、内容或服务。"),
]


def clean_text(s: str, limit: int = 170) -> str:
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) > limit:
        s = s[:limit].rstrip() + "…"
    return s


def good_url(u: str) -> str:
    try:
        p = urlparse(u)
    except Exception:  # noqa: BLE001
        return ""
    if p.scheme == "https" and p.netloc:
        return u
    return ""


def norm_url(u: str) -> str:
    try:
        p = urlparse(u)
        q = [kv for kv in p.query.split("&") if kv and not kv.lower().startswith(("utm_", "spm", "from"))]
        return f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/')}?{'&'.join(q)}" if q else f"{p.scheme}://{p.netloc.lower()}{p.path.rstrip('/')}"
    except Exception:  # noqa: BLE001
        return u


def load_editorial() -> dict:
    if not EDITORIAL.exists():
        return {}
    try:
        data = json.loads(EDITORIAL.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: ignore intel-editorial.json: {exc}", file=sys.stderr)
        return {}
    return data.get("items") if isinstance(data.get("items"), dict) else {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=8)
    args = ap.parse_args()

    try:
        daily = json.loads((ROOT / "aiy-pro-daily.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot read aiy-pro-daily.json: {exc}", file=sys.stderr)
        return 1
    editorial = load_editorial()

    # Curated briefs first: items with an editorial entry from the real public
    # feed (newest first), then today's new items to fill any remaining slots.
    # If the editor has not covered an item yet, the rule-based fallback applies.
    try:
        feed = json.loads((ROOT / "aiy-pro-feed.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        feed = {}
    feed_items = [x for x in (feed.get("items") or []) if isinstance(x, dict)]
    curated: list[dict] = []
    if isinstance(editorial, dict) and editorial:
        curated = sorted(
            [x for x in feed_items if str(x.get("url") or "") in editorial],
            key=lambda x: (x.get("ts") or 0),
            reverse=True,
        )
    raw = curated + list(daily.get("new_items") or [])
    seen: set[str] = set()
    items: list[dict] = []
    skipped = 0
    for it in raw:
        if not isinstance(it, dict):
            skipped += 1
            continue
        title = clean_text(it.get("title"), 140)
        url = good_url(str(it.get("url") or ""))
        if len(title) < 8 or not url:
            skipped += 1
            continue
        key = norm_url(url).lower() + "|" + title.lower()
        if key in seen:
            skipped += 1
            continue
        seen.add(key)
        cat = clean_text(it.get("cat") or "AI 动态", 20)
        summary = clean_text(it.get("summary"), 190)
        ed = editorial.get(url) or {}
        item = {
            "id": hashlib.sha1(key.encode("utf-8")).hexdigest()[:10],
            "cat": cat,
            "pub": clean_text(it.get("pub") or daily.get("date") or "", 24),
            "source": clean_text(it.get("source") or "公开来源", 30),
            "url": url,
            "title": title,
            "summary": summary,
        }
        if ed.get("title_zh"):
            item["title"] = clean_text(ed["title_zh"], 140)
            item["title_original"] = title
        if ed.get("summary_zh"):
            item["summary"] = clean_text(ed["summary_zh"], 220)
            if summary:
                item["summary_original"] = summary
            item["original_lang"] = "en"
        if all(ed.get(k) for k in ("value", "why", "how", "judge")):
            item["value"] = clean_text(ed["value"], 240)
            item["why"] = clean_text(ed["why"], 240)
            item["how"] = clean_text(ed["how"], 240)
            item["judge"] = clean_text(ed["judge"], 260)
            item["analysis"] = "editorial"
        else:
            rule = RULE.get(cat, DEFAULT_RULE)
            hint = next(((h[1], h[2]) for h in KEYWORD_HINTS if h[0].search(title + " " + str(it.get("summary") or ""))), None)
            item["value"] = rule["value"]
            item["why"] = rule["why"]
            item["how"] = rule["how"] + (" " + hint[0] if hint else "")
            item["judge"] = rule["judge"] + (" " + hint[1] if hint else "")
            item["analysis"] = "rules"
        items.append(item)

    items = items[: max(0, args.limit)]
    out = {
        "schema": 1,
        "updated_at": daily.get("updated_at") or "",
        "date": daily.get("date") or "",
        "total": len(items),
        "source": "公开信息源",
        "basis": "标题、摘要、来源、发布时间与原文链接来自公开信息源；四问中的分析为编辑判断，不是事实断言，不构成投资建议。",
        "items": items,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"intel briefs: {len(items)} items, {skipped} skipped, updated_at={out['updated_at']}, editorial={sum(1 for x in items if x['analysis'] == 'editorial')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
