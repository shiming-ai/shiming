#!/usr/bin/env python3
"""SHIMING V7.6 regression (Playwright): 320 / 375 / 390 / 430 / 1440.

Homepage = restored classic design; V7.5 home modules (matcher / hunt demo /
product birth / 7x7 lab upgrades) audited at their V7.6 homes in FRIDAY ROOM
and the hidden lab.

Run: BASE=http://localhost:8769/ python3 tests/test_site_v75.py
Writes test-v75-result.json in repo root.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://localhost:8769/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + detail) if detail else ""))
    if not cond:
        raise AssertionError(name)


def jload(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def static_checks() -> None:
    # ---- data layer files exist and are consistent ----
    assets = jload("product-assets.json")
    manifest = jload("site-manifest.json")
    pub = jload("public-products.json")
    stats = jload("aiy-pro-stats.json")
    daily = jload("aiy-pro-daily.json")
    briefs = jload("intel-briefs.json")
    auto = jload("automation-status.json")
    health = jload("site-health.json")

    check("static: manifest site V7.9", manifest.get("site", {}).get("version") == "V7.9" and manifest.get("site", {}).get("release") == "FRIDAY PRIVATE 投资研究室")
    ap = {x["id"]: x for x in assets["products"]}
    mp = {x["id"]: x for x in manifest["products"]}
    check("static: manifest products match source", all(mp[k]["version"] == ap[k]["version"] and mp[k]["status"] == ap[k]["status"] and mp[k]["updated"] == ap[k]["updated"] for k in ap) and set(mp) == set(ap))
    check("static: public-products versions synced", all(x["version"] == mp[x["id"]]["version"] and x["status"] == mp[x["id"]]["status"] for x in pub["products"]))
    check("static: aiy stats version synced", stats["version"] == ap["aiy"]["version"])
    check("static: product archive fields", all(ap[k].get("difference") and ap[k].get("next_step") for k in ap) and len(ap["aiy"].get("gallery", [])) == 3)

    check("static: intel briefs shape", briefs["schema"] == 1 and len(briefs["items"]) == 8 and briefs["total"] == 8 and briefs["updated_at"] == daily["updated_at"])
    check("static: intel briefs fields + https", all(
        all(isinstance(it.get(k), str) and len(it[k]) >= 6 for k in ("title", "value", "why", "how", "judge"))
        and all(isinstance(it.get(k), str) and len(it[k]) >= 2 for k in ("source", "cat", "pub"))
        and it["url"].startswith("https://") for it in briefs["items"]))
    check("static: intel editorial unique (no shared template)", all(it.get("analysis") == "editorial" for it in briefs["items"]) and all(len({it[k] for it in briefs["items"]}) == len(briefs["items"]) for k in ("value", "why", "how", "judge")) and len({it["value"] for it in briefs["items"]}) == 8)
    check("static: intel basis + no tech fields", "编辑判断" in briefs.get("basis", "") and "不构成投资建议" in briefs.get("basis", "") and all(k not in briefs for k in ("generated_by", "generated_at", "source_file", "skipped")))
    check("static: intel english item has zh title + original", any(it.get("original_lang") == "en" and it.get("title_original") and "a16z" in it["title"] and len(it["summary"]) > 30 and it["url"].startswith("https://techcrunch.com/") for it in briefs["items"]))
    check("static: intel urls unique", len({it["url"] for it in briefs["items"]}) == len(briefs["items"]))

    check("static: automation healthy 4 steps", auto.get("overall") == "healthy" and len(auto.get("steps", [])) == 4 and all(s["ok"] for s in auto["steps"]) and auto.get("rolled_back") is False)
    log_lines = [l for l in (ROOT / "automation.log").read_text(encoding="utf-8").splitlines() if l.strip()]
    check("static: automation.log valid jsonl", len(log_lines) >= 1 and all("overall" in json.loads(l) for l in log_lines))
    check("static: health healthy + no failures", health.get("status") == "healthy" and not health.get("failures") and health["details"].get("private_files_tracked") == [])
    check("static: friday_private connected", health["details"]["services"]["friday_private"]["connected"] is True and "已上线" in health["details"]["services"]["friday_private"]["note"])

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    check("static: homepage HTML slimmed", (ROOT / "index.html").stat().st_size < 600_000 and "data:image/" not in html)
    check("static: homepage SEO/social meta", all(x in html for x in ['rel="canonical"', 'property="og:url"', 'property="og:image"', 'name="twitter:card"', 'name="twitter:title"', 'og-cover.png']))
    # privacy / public-facing hygiene
    pages = {p.name: p.read_text(encoding="utf-8") for p in ROOT.glob("*.html")}
    other_pages = {k: v for k, v in pages.items() if k != "friday-room.html"}
    check("static: no FRIDAY PRIVATE / internal paths on pages", all("FRIDAY PRIVATE" not in h and "/root/" not in h and "/tmp/" not in h for h in other_pages.values()) and "/root/" not in pages["friday-room.html"] and "/tmp/" not in pages["friday-room.html"])
    check("static: no public automation log / secret-scan panel", all("自动化与数据状态" not in h and "automation-status.json" not in h and "密钥扫描" not in h for h in pages.values()))
    check("static: no 未开放试点 / open 内测 wording", all("未开放试点" not in h and "申请内测" not in h for h in pages.values()))
    aiy_html = pages["aiy.html"]
    visible_bar = aiy_html[aiy_html.index('id="intel-briefs"'):aiy_html.index('id="ib-list"')]
    check("static: aiy bar visitor-facing only", all(x in visible_bar for x in ["更新时间", "精选", "内容来源", "公开信息源"]) and all(x not in visible_bar for x in ["json", "管线", "生成", "+08:00", "规则化"]))
    check("static: public pages no generic tech file names in visible markup", all("product-assets.json</a>" not in h and "future-lab.json</a>" not in h and "site-signals.json</a>" not in h for h in pages.values()))
    # every assets/inl-* referenced in index exists
    import re
    refs = set(re.findall(r"assets/inl-[a-z0-9]+\.[a-z]+", html))
    check("static: referenced inline assets exist", len(refs) >= 20 and all((ROOT / r).exists() for r in refs), f"refs={len(refs)}")


def main() -> int:
    static_checks()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        profiles = [
            (320, 640, True, "320"),
            (375, 667, True, "375"),
            (390, 844, True, "390"),
            (430, 932, True, "430"),
            (1440, 900, False, "desktop"),
        ]
        for width, height, mobile, tag in profiles:
            ctx = browser.new_context(
                viewport={"width": width, "height": height}, is_mobile=mobile,
                device_scale_factor=2 if mobile else 1, reduced_motion="reduce",
                permissions=["clipboard-read", "clipboard-write"],
            )

            # ================= homepage (V7.6 restored classic homepage) =================
            p = ctx.new_page()
            reqs: list[dict] = []
            errs: list[str] = []
            p.on("request", lambda r: reqs.append({"url": r.url, "method": r.method}))
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "index.html", wait_until="domcontentloaded")
            p.wait_for_timeout(2000)
            check(f"{tag}: home 0 console errors", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: home no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: home only same-origin GET", all(r["method"] == "GET" and r["url"].startswith(BASE.rstrip('/')) for r in reqs), str(reqs[:2]))
            body = p.locator("body").inner_text()
            check(f"{tag}: hero positioning kept", "互联网创业者 · AI 商业化" in body and "创造产品，验证需求，让技术转化为商业价值。" in body)
            check(f"{tag}: core slogan kept", "一个人，一群 AI" in body and "正在造一家科技公司" in body)
            # restored section order unchanged
            order = ["studio-peek", "projects", "notes", "pro", "ventures", "now", "about", "expertise", "journal", "cooperate", "faq"]
            pos = p.evaluate("ids=>ids.map(id=>{const e=document.getElementById(id);return e?Math.round(e.getBoundingClientRect().top+scrollY):-1})", order)
            check(f"{tag}: homepage section order kept", all(x >= 0 for x in pos) and all(pos[i] < pos[i + 1] for i in range(len(pos) - 1)), str(pos[:6]))
            # V7.5-only home modules must NOT come back to the homepage
            check(f"{tag}: old home-only modules absent", p.locator("#product-jobs, #hunt-proof, #product-birth, #future-lab-band, [data-svm]").count() == 0)
            check(f"{tag}: single FRIDAY footer entry", p.locator('a[href="friday-room.html"]').count() == 1 and p.locator("a.footer-room").count() == 1)
            # portrait & images: open collapsed works then step-scroll (instant) to trigger lazy loading
            p.locator("details.more-works").evaluate("d=>d.open=true")
            p.evaluate("""(()=>{const step=Math.max(260,Math.floor(innerHeight*0.7));let y=0;while(y<=document.documentElement.scrollHeight){window.scrollTo({top:y,behavior:'instant'});y+=step;}window.scrollTo({top:0,behavior:'instant'});})()""")
            p.wait_for_timeout(900)
            check(f"{tag}: portrait loaded", p.evaluate("(()=>{const i=document.querySelector('.profile img');return !!i&&i.complete&&i.naturalWidth>0})()") or p.evaluate("(()=>{const i=[...document.querySelectorAll('img')].find(x=>/inl-/.test(x.getAttribute('src')||'')&&x.getClientRects().length);return !!i&&i.complete&&i.naturalWidth>0})()"))
            broken = p.evaluate("[...document.images].filter(i=>i.getAttribute('src')&&i.closest('details:not([open])')===null&&!i.closest('dialog:not([open])')&&i.getClientRects().length&&!(i.complete&&i.naturalWidth>0)).length")
            check(f"{tag}: home all images loaded", broken == 0, f"broken={broken}")
            lazy = p.evaluate("[...document.images].filter(i=>i.loading==='lazy').length")
            check(f"{tag}: offscreen lazy loading present", lazy >= 5, f"lazy={lazy}")
            # bugs preserved: 8 hunters + toggle + secrets still open
            check(f"{tag}: 8 hunt bugs kept", p.locator(".hunt-units .hunt-unit").count() == 8 and p.locator(".hunt-units .hunt-character").count() == 8 and p.locator("#hunt-motion-toggle").count() == 1)
            check(f"{tag}: bug character images set", p.evaluate("[...document.querySelectorAll('.hunt-character')].every(e=>getComputedStyle(e).backgroundImage.indexOf('url(')>=0)"))
            # AI营 dialog + 「进入完整情报中心」 entry -> aiy.html
            p.locator("#pro-open").scroll_into_view_if_needed(); p.wait_for_timeout(150)
            p.locator("#pro-open").click(); p.wait_for_timeout(400)
            check(f"{tag}: pro dialog opens + intel center link", p.locator("#pro-dialog").evaluate("d=>d.open") and p.locator('#pro-dialog a[href="aiy.html"]').count() == 1 and "进入完整情报中心" in p.locator('#pro-dialog a[href="aiy.html"]').inner_text())
            p.locator("#pro-close").click(); p.wait_for_timeout(250)
            check(f"{tag}: pro dialog closes", p.locator("#pro-dialog").evaluate("d=>!d.open"))
            # FAQ root opens
            p.locator("#faq .faq-entry").scroll_into_view_if_needed(); p.wait_for_timeout(120)
            p.locator("#faq .faq-entry").click(); p.wait_for_timeout(200)
            check(f"{tag}: faq root opens", p.locator("#faq details.faq-root").evaluate("d=>d.open") and p.locator("#faq details.faq-question").count() >= 5)
            # design lab (existing hidden feature, V7.5 7x7 upgrade kept)
            p.locator(".lab-quiet").scroll_into_view_if_needed(); p.wait_for_timeout(150)
            p.locator(".lab-quiet").click(); p.wait_for_timeout(450)
            check(f"{tag}: lab 7x7 preset", p.locator("#living-lab").evaluate("d=>d.open") and p.locator("#living-lab [data-ind]").count() == 7 and p.locator("#living-lab button[data-theme]").count() == 7 and "预制模板" in p.locator("#living-lab").inner_text())
            if mobile:
                st = p.locator("#living-lab .ll-stage").bounding_box(); ct = p.locator("#living-lab .ll-controls").bounding_box()
                check(f"{tag}: lab preview before controls", st is not None and ct is not None and st["y"] < ct["y"])
            p.locator("#ll-close").click(); p.wait_for_timeout(120)
            check(f"{tag}: lab closes", p.locator("#living-lab").evaluate("d=>!d.open"))
            # perf: DOMContentLoaded & doc size
            perf = p.evaluate("(()=>{const n=performance.getEntriesByType('navigation')[0];return {dcl:n?Math.round(n.domContentLoadedEventEnd):0,html:document.documentElement.outerHTML.length}})()")
            check(f"{tag}: home DCL < 6000 + slim html", perf["dcl"] < 6000 and perf["html"] < 700_000, str(perf))
            p.close()

            # ================= passport =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "passport.html", wait_until="domcontentloaded"); p.wait_for_timeout(1500)
            check(f"{tag}: passport 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            p.evaluate("window.scrollTo(0,document.body.scrollHeight)"); p.wait_for_timeout(600); p.evaluate("window.scrollTo(0,0)"); p.wait_for_timeout(400)
            check(f"{tag}: passport 4 assets + diff + next", p.locator("article.asset").count() == 4 and p.locator(".asset-diff").count() == 4 and p.locator("article.asset .row small", has_text="下一步计划（公开）").count() == 4)
            check(f"{tag}: passport gallery + boundary", p.locator(".asset-gallery img").count() == 3 and p.evaluate("[...document.querySelectorAll('.asset-gallery img')].every(i=>i.complete&&i.naturalWidth>0)") and "单独沟通" in p.inner_text("body") and "FRIDAY PRIVATE" not in p.inner_text("body"))
            check(f"{tag}: passport sync line", "档案更新 2026-12-19" in p.inner_text("#p-sync") and "product-assets.json" not in p.inner_text("#p-sync"))
            p.close()

            # ================= AI营 Pro =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "aiy.html", wait_until="domcontentloaded"); p.wait_for_timeout(1800)
            check(f"{tag}: aiy 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            # existing V7.4 intel section still works
            check(f"{tag}: aiy legacy intel section", p.locator("#td-play-answers .t-ans").count() == 4 and p.locator("#td-radar-answers .t-ans").count() == 5 and p.locator("#td-intel .intel-item").count() >= 1 and p.locator("#td-intel .ii-link").count() >= 1 and "公开来源" in p.locator("#today").inner_text())
            check(f"{tag}: aiy case/tool unverified", "未核实" in p.locator("#td-case").inner_text() and p.locator("#td-tool").inner_text().strip() != "" and p.locator("#td-feed li a").count() >= 1)
            # new brief section
            check(f"{tag}: intel briefs 8 cards x 4 questions", p.locator("#ib-list .ib-card").count() >= 6 and p.locator("#ib-list .ib-card").first.locator(".ib-q").count() == 4 and p.locator("#ib-list .ib-link").count() >= 6)
            first = p.locator("#ib-list .ib-card").first.inner_text()
            check(f"{tag}: intel brief labels + source", all(x in first for x in ["核心价值", "为何关注", "可以怎么用", "机会判断", "查看原文"]) and "分析为编辑判断" in first)
            check(f"{tag}: intel bar visitor-facing", jload("intel-briefs.json")["updated_at"][:10] in p.inner_text("#ib-updated") and p.inner_text("#ib-count").strip() == "8" and p.locator("#ib-pipe").count() == 0 and all(x in p.inner_text(".ib-bar") for x in ["更新时间", "精选", "内容来源"]) and all(x not in p.inner_text("#intel-briefs") for x in ["aiy-pro-daily.json", "管线", "+08:00", "规则化"]))
            check(f"{tag}: intel brief boundary wording", "不构成投资建议" in p.inner_text("#ib-basis") and "编辑判断" in p.inner_text("#ib-basis") and "规则化" not in p.inner_text("#ib-basis"))
            en = p.locator("#ib-list .ib-card:has(.ib-orig)")
            check(f"{tag}: intel english zh title + original", en.count() == 1 and "a16z" in en.inner_text() and "中文译述" in en.inner_text() and "Martin Casado" in en.inner_text())
            # copy (permissions granted) — clipboard may still be blocked in headless; accept status text either way but must not throw
            p.locator("#ib-list .ib-card").first.scroll_into_view_if_needed(); p.wait_for_timeout(100)
            p.locator("#ib-list .ib-card").first.locator(".ib-copy").click(); p.wait_for_timeout(250)
            st = p.inner_text("#ib-copy-status")
            check(f"{tag}: intel copy gives feedback", ("已复制" in st) or ("复制失败" in st), st)
            p.close()

            # ================= lab =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "lab.html", wait_until="domcontentloaded"); p.wait_for_timeout(1700)
            try:
                p.wait_for_function("[...document.querySelectorAll('.lab-card img')].every(i=>i.complete&&i.naturalWidth>0)", timeout=8000)
            except Exception:
                pass
            body = p.inner_text("body")
            check(f"{tag}: lab 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            check(f"{tag}: lab 5 cards/images/scene labels", p.locator("article.lab-card").count() == 5 and p.evaluate("[...document.querySelectorAll('.lab-card img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 5 and p.locator("article.lab-card img[alt*='场景']").count() == 5 and "概念主视觉" not in body)
            check(f"{tag}: lab next validation", p.locator(".lab-next").count() == 5 and "下一步验证" in body and "场景示意" in body)
            p.close()

            # ================= dev =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "dev.html", wait_until="domcontentloaded"); p.wait_for_timeout(1500)
            check(f"{tag}: dev 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            dev_body = p.inner_text("body")
            check(f"{tag}: dev no public ops panel", p.locator("#auto-grid").count() == 0 and all(x not in dev_body for x in ["自动化与数据状态", "密钥扫描", "automation-status", "site-health.json"]))
            p.close()

            # ================= FRIDAY ROOM (public views) =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded"); p.wait_for_timeout(1000)
            fb = p.inner_text("body")
            check(f"{tag}: friday home 3 ways + no gate", "投资合作" in fb and "代理授权" in fb and "项目共创" in fb and p.locator("#gate").count() == 0 and p.locator("#rmDeck .rm-card").count() == 3 and p.locator(".rm-quick a[data-coop-link]").count() == 3)
            check(f"{tag}: friday hero title + subtitle", "发现好产品，" in fb and "做成好生意。" in fb and "时铭的私人会客厅" in fb and "FRIDAY ROOM" in fb and "发现好产品，做成好生意" in p.title())
            check(f"{tag}: friday footer boundary", "FRIDAY PRIVATE" not in fb and "当前待部署接入" not in fb and "公开页不包含内部经营" in fb and "单独沟通" in fb)
            p.close()

            if tag not in ("390", "desktop"):
                ctx.close()
                continue

            # ================= FRIDAY coop brief =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html#/coop", wait_until="domcontentloaded"); p.wait_for_timeout(800)
            check(f"{tag}: coop 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            check(f"{tag}: coop brief slim default + direct contact", p.locator("#coopBrief").count() == 1 and p.locator("#cbDirs .chip").count() == 4 and p.locator("#cbDirs .chip:visible").count() == 4 and p.locator("#cbProds .chip").count() == 5 and p.locator("#cbProds .chip:visible").count() == 0 and p.locator("#cbRes .chip:visible").count() == 0 and p.locator('#coopBrief [data-copy="R26184352Y"]').count() == 1 and p.locator("#cbReset").count() == 1)
            p.locator("#coopBrief details.cbmore summary").click(); p.wait_for_timeout(120)
            p.fill("#cbName", "王女士")
            p.click('#cbDirs .chip[data-cbd="渠道 / 代理销售"]')
            p.click('#cbProds .chip[data-cbp="小红书 AI 运营工作台"]')
            p.click('#cbRes .chip[data-cbr="企业客户"]')
            p.fill("#cbMsg", "我有本地商家客户，想了解渠道合作 <b>x</b>")
            p.click("#cbGen"); p.wait_for_timeout(150)
            out = p.input_value("#cbOut")
            check(f"{tag}: coop brief generates", all(x in out for x in ["称呼：王女士", "合作方向：渠道 / 代理销售", "感兴趣的产品：小红书 AI 运营工作台", "我可以带来：企业客户", "想法：我有本地商家客户", "不构成报价、承诺或股权安排"]))
            check(f"{tag}: coop brief no html injection", p.locator("#cbOut").evaluate("e=>e.tagName") == "TEXTAREA" and p.locator("#coopBrief b:has-text('x')").count() == 0)
            p.click("#cbCopy"); p.wait_for_timeout(250)
            st = p.inner_text("#cbStatus")
            check(f"{tag}: coop brief copy feedback", "已复制" in st or "复制失败" in st, st)
            p.click("#cbReset"); p.wait_for_timeout(120)
            check(f"{tag}: coop brief reset", p.input_value("#cbOut") == "" and p.input_value("#cbMsg") == "" and p.locator("#coopBrief .chip.on").count() == 0 and "已清空" in p.inner_text("#cbStatus"))
            # identity matcher (migrated from homepage in V7.6)
            check(f"{tag}: coop matcher 7 options", p.locator("#view [data-svm]").count() == 7)
            titles, probs = set(), set()
            for k in ["enterprise", "build", "invest", "channel", "cofound", "talent", "learn"]:
                p.locator(f'#view [data-svm="{k}"]').click(); p.wait_for_timeout(80)
                titles.add(p.locator("#sv-result h4").inner_text())
                probs.add(p.locator("#sv-result .ifr-prob li").first.inner_text())
                check(f"{tag}: coop matcher {k} 4-part", p.locator("#sv-result .ifr-main").inner_text().strip() != "" and p.locator("#sv-result .ifr-prob li").count() == 4 and p.locator("#sv-result .ifr-gains li").count() == 3 and p.locator("#sv-result .ifr-proof a").count() >= 2 and p.locator("#sv-result .ifr-acts a.primary").count() == 1)
            check(f"{tag}: coop matcher 7 distinct", len(titles) == 7 and len(probs) == 7)
            p.locator('#view [data-svm="learn"]').click(); p.wait_for_timeout(80)
            check(f"{tag}: coop matcher learn specific", "速成课" in p.locator("#sv-result").inner_text() and "陪跑" in p.locator("#sv-result").inner_text())
            p.locator("#sv-result .ifr-acts a.primary").click(); p.wait_for_timeout(500)
            check(f"{tag}: coop matcher contact prefill", "AI 实战咨询与陪跑" in p.locator("#cTopic").input_value())
            # empty state (fresh page: browsers may restore form values on reload of the same URL)
            p2 = ctx.new_page()
            p2.goto(BASE + "friday-room.html#/coop", wait_until="domcontentloaded"); p2.wait_for_timeout(650)
            p2.click("#cbGen"); p2.wait_for_timeout(100)
            check(f"{tag}: coop brief empty guarded", p2.input_value("#cbOut") == "" and "选 1 个方向或写一句想法" in p2.inner_text("#cbStatus"))
            p2.close(); p.close()

            # ================= FRIDAY hunt demo + product birth (migrated from homepage) =================
            p = ctx.new_page(); errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html#/prod/hunt", wait_until="domcontentloaded"); p.wait_for_timeout(800)
            check(f"{tag}: hunt demo on product page", p.locator("#hunt-proof [data-hps]").count() == 4 and "非真实客户" in p.locator("#hunt-proof").inner_text() and "模拟" in p.locator("#hunt-proof").inner_text())
            p.locator('#hunt-proof [data-hps="2"]').click(); p.wait_for_timeout(180)
            check(f"{tag}: hunt step 3", "核验" in p.locator("#hp-out").inner_text() and "可跟进" in p.locator("#hp-out").inner_text() and p.locator("#hp-result").is_hidden())
            p.locator('#hunt-proof [data-hps="3"]').click(); p.wait_for_timeout(260)
            card = p.locator("#hp-result").inner_text()
            check(f"{tag}: hunt opp card", p.locator("#hp-result .hp-card").is_visible() and all(x in card for x in ["需求内容", "需求来源", "判断依据", "潜在客户需求", "下一步行动", "模拟商机卡"]))
            p.locator('#hunt-proof [data-hps="0"]').click(); p.wait_for_timeout(120)
            check(f"{tag}: hunt back hides card", p.locator("#hp-result").is_hidden())
            p.locator("#hp-play").click(); p.wait_for_timeout(1300)
            playing = p.locator("#hunt-proof [data-hps][aria-pressed='true']").get_attribute("data-hps")
            check(f"{tag}: hunt play auto advances", playing in ("1", "2", "3"))
            p.wait_for_timeout(3100)
            check(f"{tag}: hunt play ends with card", p.locator("#hp-result .hp-card").is_visible() and not p.locator("#hp-play").is_disabled())
            check(f"{tag}: hunt demo no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.goto(BASE + "friday-room.html#/roadmap", wait_until="domcontentloaded"); p.wait_for_timeout(700)
            check(f"{tag}: product birth 8 steps (roadmap)", p.locator("#view .pb-step").count() == 8 and "发现问题" in p.locator("#view").inner_text() and "下一步计划" in p.locator("#view").inner_text())
            p.locator("#view details.pb-more summary").click(); p.wait_for_timeout(150)
            check(f"{tag}: product birth fold opens", p.locator("#view details.pb-more").evaluate("d=>d.open"))
            check(f"{tag}: migrated demos 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            p.close()

            # ================= FRIDAY invest full =================
            p = ctx.new_page(); reqs = []; errs = []
            p.on("request", lambda r: reqs.append({"url": r.url, "method": r.method}))
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html#/invest", wait_until="domcontentloaded"); p.wait_for_timeout(1600)
            body = p.inner_text("body"); vh = p.locator(".vhead").inner_text()
            check(f"{tag}: invest 0 errors/no overflow", len(errs) == 0 and not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"), str(errs[:2]))
            check(f"{tag}: invest same-origin GET only", all(r["method"] == "GET" and r["url"].startswith(BASE.rstrip('/')) for r in reqs))
            check(f"{tag}: invest title/status", "投资与资本合作" in vh and "一起参与下一款有商业价值的产品" in vh and "公司主体尚未注册" in vh and "个人创业项目形式运营" in vh and "设立中" not in body)
            check(f"{tag}: invest public/private boundary visible", p.locator("#invBoundary").is_visible() and "公开页 / 受邀资料分离" in p.inner_text("#invBoundary") and "单独沟通" in p.inner_text("#invBoundary") and "FRIDAY PRIVATE" not in p.inner_text("#invBoundary"))
            check(f"{tag}: invest no equity numbers", all(x not in body for x in ["5%–10%", "5–10%", "目标估值", "¥216", "¥108 万"]))
            check(f"{tag}: invest 01-07", all(x in body for x in ["01 / 我们已经做出了什么", "02 / 为什么值得进一步了解", "03 / 我们如何创造收入", "04 / 未来 12 个月准备做什么", "05 / 可以通过什么方式参与", "06 / 资金去向与权益范围", "07 / 常见问题及直接交流"]))
            qs = ["为什么值得投资时铭", "为什么这些产品具有商业潜力", "资金准备如何使用", "投资人能够获得什么权益", "如何了解后续经营情况", "如果失败怎么办", "如果希望退出怎么办", "为什么未来部分产品不属于整体事业投资范围"]
            check(f"{tag}: invest 8 questions", all(q in body for q in qs))
            check(f"{tag}: invest folds 10 collapsed + hunt image", p.locator("details.fold").count() == 10 and p.locator("details.fold[open]").count() == 0 and p.evaluate("(()=>{const i=document.querySelector('.inv-hunt img');return !!i&&i.complete&&i.naturalWidth>0})()"))
            check(f"{tag}: invest zero calcboxes", p.locator(".calcbox").count() == 0)
            # FAQ interaction
            p.locator("details.fold").nth(0).locator("summary").click(); p.wait_for_timeout(150)
            check(f"{tag}: invest fold opens", p.locator("details.fold[open]").count() == 1 and "不要求你现在下结论" in p.locator("details.fold").nth(0).inner_text())
            if tag == "desktop":
                p.fill("#ivName", "王先生"); p.click('#ivWho .chip[data-val="个人投资人"]'); p.click('#ivDirs .chip[data-val="独立产品投资 · 猎虫"]'); p.fill("#ivAmtOther", "80"); p.click('#ivRes .chip[data-val="企业客户"]'); p.fill("#ivQ", "猎虫什么时候开放合作？"); p.click("#ivGen"); p.wait_for_timeout(300)
                out = p.locator("#ivOut").inner_text(); mailto = p.locator("#ivMail").get_attribute("href") or ""
                check(f"{tag}: invest form still generates", p.locator("#ivResult").is_visible() and "称呼：王先生" in out and "约 80 万" in out and "不构成报价" in out and mailto.startswith("mailto:shim16506@gmail.com?subject="))
                p.click("#ivReset"); p.wait_for_timeout(120)
                check(f"{tag}: invest form resets", not p.locator("#ivResult").is_visible() and p.locator("#invForm .chip.on").count() == 0)
            p.close()

            if tag == "desktop":
                # route-wide: public pages render no calcbox, no simulation numbers, no errors
                ctx2 = ctx
                p = ctx2.new_page(); errs = []
                p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
                routes = ["home", "coop", "invest", "agency", "biz", "contact", "why", "founder", "rights", "roadmap", "faq", "system", "match", "prod/hunt", "prod/xhs", "prod/aiy", "space", "p/agent", "p/license", "p/channel", "p/advisory", "p/industry"]
                bad_calc, bad_overflow, bad_err = 0, 0, []
                for r in routes:
                    p.goto(BASE + "friday-room.html#/" + r, wait_until="domcontentloaded"); p.wait_for_timeout(350)
                    c = p.evaluate("({calc:document.querySelectorAll('.calcbox').length, sw:document.documentElement.scrollWidth, iw:window.innerWidth, txt:document.body.innerText})")
                    bad_calc += c["calc"]
                    if c["sw"] > c["iw"] + 1:
                        bad_overflow += 1
                    if any(x in c["txt"] for x in ["¥216", "¥108 万", "¥60 万", "¥7,176"]):
                        bad_err.append("demo-number:" + r)
                check("desktop: friday 22 routes no calculators", bad_calc == 0)
                check("desktop: friday 22 routes no overflow/errors", bad_overflow == 0 and len(errs) == 0 and not bad_err, str(errs[:2] + bad_err[:2]))
                p.goto(BASE + "friday-room.html#/space", wait_until="domcontentloaded"); p.wait_for_timeout(500)
                stxt = p.inner_text("#app")
                check("desktop: space gate + no demo money", p.locator("#spaceGate").is_visible() and "受邀访问已开启" in stxt and "定向邀请链接" in stxt and "暂未开放" not in stxt and "¥" not in stxt and "示例" in stxt and "FRIDAY PRIVATE" not in stxt)
                p.goto(BASE + "friday-room.html#/rights", wait_until="domcontentloaded"); p.wait_for_timeout(500)
                check("desktop: rights shows boundary block", "不在公开页" in p.inner_text("#app") and p.locator(".calcbox").count() == 0 and "多重身份权益与边界" in p.inner_text("#app"))
                p.close()

                # ================= AI营 fallback (abort intel-briefs.json) =================
                p = ctx.new_page(); errs = []
                p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
                p.route("**/intel-briefs.json", lambda route: route.abort())
                p.goto(BASE + "aiy.html", wait_until="domcontentloaded"); p.wait_for_timeout(1800)
                check("desktop: intel fallback shows raw items + note", p.locator("#ib-list .ib-card").count() >= 6 and "暂时读取失败" in p.inner_text("#ib-basis") and p.locator("#ib-mode").count() == 0 and "—" in p.locator("#ib-list .ib-card").first.inner_text() and "aiy-pro-daily.json" not in p.inner_text("#intel-briefs"))
                real_errs = [e for e in errs if "Failed to load resource" not in e and "ERR_FAILED" not in e]
                check("desktop: intel fallback no crash", len(real_errs) == 0, str(real_errs[:2]))
                p.close()
            ctx.close()

        # keep a desktop context for one last check? nothing
        browser.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.6 regression (320/375/390/430/1440)",
        "base": BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v75-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
