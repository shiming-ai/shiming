#!/usr/bin/env python3
"""Build intel-briefs.json from the real public AI营 Pro daily items.

Facts stay in the source item (title / summary / source / url / pub). The four
extra fields are transparent, rule-based editorial prompts derived from the
category and keywords — never presented as facts, never invented numbers.

Usage: python3 scripts/build_intel_briefs.py [--limit 8]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
OUT = ROOT / "intel-briefs.json"

RULE = {
    "工具上新": {
        "value": "新工具或新能力出现，可能改变某类内容生产、研发或服务交付的成本结构。",
        "why": "工具变化通常最先反映在交付成本上；值得看它替代了流程里的哪一步人工。",
        "how": "挑一个自己真实的小任务，用 30–60 分钟做前后对比；只保留确实省时的环节。",
        "judge": "适合小成本验证，不建议只凭发布消息付费或囤额度；机会更可能在“会用它解决具体问题”的服务里。",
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

KEYWORD_HINTS = [
    (re.compile(r"(短剧|漫剧|视频|配音|语音|TTS|数字人)", re.I),
     "与内容生产直接相关，可先测它在选题、配音或粗剪环节是否省时。",
     "内容生产成本下降后，差异化更取决于选题、脚本与稳定交付，而不是模型本身。"),
    (re.compile(r"(开源|推理|模型|GPU|Token|算力|本地方案)", re.I),
     "先核对它是否真的降低了你当前流程的成本或使用门槛，再考虑替换。",
     "成本下降会带来更多小团队可做的场景；先算自己的账，不照搬发布数据。"),
    (re.compile(r"(融资|估值|营收|收入|定价|订阅|付费|上市|收购)", re.I),
     "把文中的金额与估值当作‘当事方口径’，不要直接当成行业基准或自己的预期。",
     "收入与融资数字只能当线索；真正可验证的是付费意愿和复购，不是新闻标题。"),
    (re.compile(r"(政策|监管|调查|报告|欧洲|合规|诉讼)", re.I),
     "判断它是否与你所在行业、客户或渠道直接相关，再决定要不要跟进。",
     "政策与舆情通常滞后传导；先看合规成本和用户信任是否受影响。"),
    (re.compile(r"(Agent|智能体|工作流|自动化)", re.I),
     "把重复步骤拆出来，做一个最小流程试点，记录省下的时间和出错率。",
     "机会在“替人完成一段具体流程”，而不是再做一个万能助手。"),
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=8)
    args = ap.parse_args()

    try:
        daily = json.loads((ROOT / "aiy-pro-daily.json").read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: cannot read aiy-pro-daily.json: {exc}", file=sys.stderr)
        return 1

    raw = daily.get("new_items") or []
    seen: set[str] = set()
    items: list[dict] = []
    skipped: list[dict] = []
    for it in raw:
        if not isinstance(it, dict):
            skipped.append({"reason": "not_object"})
            continue
        title = clean_text(it.get("title"), 140)
        url = good_url(str(it.get("url") or ""))
        if len(title) < 8 or not url:
            skipped.append({"title": title[:40], "reason": "title_or_https_url_missing"})
            continue
        key = norm_url(url).lower() + "|" + title.lower()
        if key in seen:
            skipped.append({"title": title[:40], "reason": "duplicate"})
            continue
        seen.add(key)
        cat = clean_text(it.get("cat") or "AI 动态", 20)
        rule = RULE.get(cat, DEFAULT_RULE)
        hint = next(((h[1], h[2]) for h in KEYWORD_HINTS if h[0].search(title + " " + str(it.get("summary") or ""))), None)
        how = rule["how"] + (" " + hint[0] if hint else "")
        judge = rule["judge"] + (" " + hint[1] if hint else "")
        items.append({
            "id": hashlib.sha1(key.encode("utf-8")).hexdigest()[:10],
            "title": title,
            "summary": clean_text(it.get("summary"), 190),
            "source": clean_text(it.get("source") or "公开来源", 30),
            "url": url,
            "pub": clean_text(it.get("pub") or daily.get("date") or "", 24),
            "cat": cat,
            "value": rule["value"],
            "why": rule["why"],
            "how": how,
            "judge": judge,
        })

    # sort newest-ish by pub string then keep order stable from input for ties
    items = items[: max(0, args.limit)]
    out = {
        "schema": 1,
        "generated_by": "scripts/build_intel_briefs.py",
        "generated_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "source_file": "aiy-pro-daily.json",
        "source_updated_at": daily.get("updated_at") or "",
        "date": daily.get("date") or "",
        "basis": "标题、摘要、来源、发布时间与原文链接均来自公开信息源；标记为「编辑判断」的四段内容为依据分类与关键词生成的规则化分析，不是事实断言，不构成投资建议。",
        "total": len(items),
        "skipped": skipped[:20],
        "items": items,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"intel briefs: {len(items)} items, {len(skipped)} skipped, source_updated_at={out['source_updated_at']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
