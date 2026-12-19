#!/usr/bin/env python3
"""SHIMING V7.4 regression (Playwright): 320 / 375 / 390 / 430 / 1440.

Run: BASE=http://localhost:8766/ python3 tests/test_site_v74.py
Writes test-v74-result.json in repo root.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://localhost:8766/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + detail) if detail else ""))
    if not cond:
        raise AssertionError(name)


def main() -> int:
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
            ctx = browser.new_context(viewport={"width": width, "height": height}, is_mobile=mobile,
                                      device_scale_factor=2 if mobile else 1)

            # ---------------- homepage ----------------
            p = ctx.new_page()
            errs: list[str] = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "index.html", wait_until="domcontentloaded")
            p.wait_for_timeout(2200)
            check(f"{tag}: home 0 console errors", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: home no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            body = p.locator("body").inner_text()
            check(f"{tag}: hero positioning", "AI 产品创造者 · 连续创业者" in body and "从发现真实需求，到开发产品、验证市场，再到商业化" in body)
            check(f"{tag}: portrait loaded", p.evaluate("(()=>{const i=document.querySelector('.profile img');return !!i&&i.complete&&i.naturalWidth>0})()"))
            # scroll to bottom to trigger lazy images, then check all
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            p.wait_for_timeout(900)
            p.evaluate("window.scrollTo(0, 0)")
            p.wait_for_timeout(300)
            broken = p.evaluate("[...document.images].filter(i=>i.getAttribute('src')&&i.getClientRects().length&&!(i.complete&&i.naturalWidth>0)).length")
            check(f"{tag}: home all images loaded", broken == 0, f"broken={broken}")
            # meta
            check(f"{tag}: share title/meta", "AI 产品创造者" in p.title() and "真实做出的产品" in (p.locator('meta[name="description"]').get_attribute("content") or ""))
            # product jobs
            check(f"{tag}: 3 product jobs", p.locator("#product-jobs .pj-card").count() == 3 and p.locator("#product-jobs dt:has-text('为何不用通用 AI')").count() == 3)
            # product birth
            check(f"{tag}: product birth 8 steps", p.locator("#product-birth .pb-step").count() == 8 and "发现问题" in p.locator("#product-birth").inner_text() and "下一步计划" in p.locator("#product-birth").inner_text())
            p.locator("#product-birth .pb-more summary").click()
            p.wait_for_timeout(150)
            check(f"{tag}: product birth fold opens", p.locator("#product-birth .pb-more").evaluate("d=>d.open"))
            p.locator("#product-birth .pb-more summary").click()

            # matcher
            check(f"{tag}: matcher 7 options", p.locator("[data-svm]").count() == 7)
            titles, probs, key = set(), set(), ["enterprise", "build", "invest", "channel", "cofound", "talent", "learn"]
            for k in key:
                p.locator(f'[data-svm="{k}"]').click()
                p.wait_for_timeout(50)
                t = p.locator("#sv-result h4").inner_text()
                pr = p.locator("#sv-result .ifr-prob li").first.inner_text()
                titles.add(t); probs.add(pr)
                ok = (p.locator("#sv-result .ifr-prob li").count() == 4 and p.locator("#sv-result .ifr-gains li").count() == 3
                      and p.locator("#sv-result .ifr-proof a").count() >= 2 and p.locator("#sv-result .ifr-acts a.primary").count() == 1)
                check(f"{tag}: matcher {k} 4-part", ok)
            check(f"{tag}: matcher 7 distinct", len(titles) == 7 and len(probs) == 7)
            p.locator('[data-svm="learn"]').click(); p.wait_for_timeout(60)
            lt = p.locator("#sv-result").inner_text()
            check(f"{tag}: matcher learn specific", "速成课" in lt and "陪跑" in lt)
            check(f"{tag}: matcher no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))

            # hunt demo
            check(f"{tag}: hunt demo marked simulated", p.locator("#hunt-proof [data-hps]").count() == 4 and "非真实客户" in p.locator("#hunt-proof").inner_text() and "模拟" in p.locator("#hunt-proof").inner_text())
            p.locator('#hunt-proof [data-hps="2"]').click(); p.wait_for_timeout(150)
            check(f"{tag}: hunt step 3", "核验" in p.locator("#hp-out").inner_text() and "可跟进" in p.locator("#hp-out").inner_text() and p.locator("#hp-result").is_hidden())
            p.locator('#hunt-proof [data-hps="3"]').click(); p.wait_for_timeout(250)
            card = p.locator("#hp-result").inner_text()
            check(f"{tag}: hunt opp card", p.locator("#hp-result .hp-card").is_visible() and all(x in card for x in ["需求内容", "需求来源", "判断依据", "潜在客户需求", "下一步行动", "模拟商机卡"]))
            p.locator('#hunt-proof [data-hps="0"]').click(); p.wait_for_timeout(100)
            check(f"{tag}: hunt back hides card", p.locator("#hp-result").is_hidden())
            p.locator("#hp-play").click(); p.wait_for_timeout(1300)
            playing = p.locator("#hunt-proof [data-hps][aria-pressed='true']").get_attribute("data-hps")
            check(f"{tag}: hunt play auto advances", playing in ("1", "2"))
            p.wait_for_timeout(3000)
            check(f"{tag}: hunt play ends with card", p.locator("#hp-result .hp-card").is_visible() and not p.locator("#hp-play").is_disabled())
            check(f"{tag}: hunt no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))

            # design lab
            p.locator("#hunt-proof").scroll_into_view_if_needed()
            p.evaluate("document.querySelector('#living-lab').showModal()")
            p.wait_for_timeout(350)
            check(f"{tag}: lab 7 industries + 7 themes", p.locator("#living-lab [data-ind]").count() == 7 and p.locator("#living-lab button[data-theme]").count() == 7)
            check(f"{tag}: lab marked preset", "预制模板" in p.locator("#living-lab").inner_text() and "非实时 AI 生成" in p.locator("#living-lab").inner_text())
            if mobile:
                stage = p.locator("#living-lab .ll-stage").bounding_box()
                ctl = p.locator("#living-lab .ll-controls").bounding_box()
                check(f"{tag}: lab preview before controls", stage is not None and ctl is not None and stage["y"] < ctl["y"], f"stage={stage and stage['y']} ctl={ctl and ctl['y']}")
            tpls, ttl = set(), set()
            exp = {"cafe": "cream", "beauty": "rose", "food": "warm", "tech": "blue", "person": "dark", "service": "blue", "store": "forest"}
            for ind, theme in exp.items():
                p.locator(f'#living-lab [data-ind="{ind}"]').click(); p.wait_for_timeout(90)
                cls = p.locator("#ll-site .tpl").get_attribute("class")
                tpls.add(cls); ttl.add(p.locator("#ll-mini-title").inner_text())
                check(f"{tag}: lab {ind} template", p.locator("#ll-preview").get_attribute("data-theme") == theme and p.locator("#ll-brand").count() == 1, cls)
            check(f"{tag}: lab 7 distinct templates", len(tpls) == 7 and len(ttl) == 7)
            p.fill("#ll-name", "测试小馆"); p.wait_for_timeout(120)
            check(f"{tag}: lab brand input", "测试小馆" in p.locator("#ll-brand").inner_text())
            p.locator('#living-lab button[data-theme="dark"]').click(); p.wait_for_timeout(100)
            check(f"{tag}: lab theme switch", p.locator("#ll-preview").get_attribute("data-theme") == "dark")
            check(f"{tag}: lab overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.locator("#ll-close").click(); p.wait_for_timeout(150)
            check(f"{tag}: lab closes", p.locator("#living-lab").evaluate("d=>!d.open"))
            # share/perf
            perf = p.evaluate("(()=>{const n=performance.getEntriesByType('navigation')[0];const r=performance.getEntriesByType('resource');return {dcl:n?Math.round(n.domContentLoadedEventEnd):0, res:r.length, bytes:r.reduce((a,x)=>a+(x.transferSize||0),0)}})()")
            check(f"{tag}: home load reasonable", perf["dcl"] < 6000, str(perf))
            p.close()

            # ---------------- AI营 Pro ----------------
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "aiy.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1600)
            check(f"{tag}: aiy 0 errors", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: aiy no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: aiy desk answers", p.locator("#td-play-answers .t-ans").count() == 4 and p.locator("#td-radar-answers .t-ans").count() == 5)
            check(f"{tag}: aiy intel + source link", p.locator("#td-intel .intel-item").count() >= 1 and p.locator("#td-intel .ii-link").count() >= 1 and "公开来源" in p.locator("#today").inner_text())
            check(f"{tag}: aiy case/tool marked unverified", "未核实" in p.locator("#td-case").inner_text() and p.locator("#td-tool").inner_text().strip() != "")
            check(f"{tag}: aiy feed links", p.locator("#td-feed li a").count() >= 1)
            check(f"{tag}: aiy frame text", all(x in p.locator("#today").inner_text() for x in ["发生了什么", "谁在赚钱", "收入能否核实", "成本", "风险"]))
            p.close()

            # ---------------- lab page ----------------
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "lab.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1800)
            try:
                p.wait_for_function("[...document.querySelectorAll('.lab-card img')].every(i=>i.complete&&i.naturalWidth>0)", timeout=9000)
            except Exception:
                pass
            h1 = p.locator("h1").inner_text()
            check(f"{tag}: lab page hero", "下一款产品" in h1 and "诞生" in h1 and "有些想法正在变成原型" in p.inner_text("body"))
            check(f"{tag}: lab page cards+scene visuals", p.locator("article.lab-card").count() == 5 and p.evaluate("[...document.querySelectorAll('.lab-card img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 5 and p.locator("article.lab-card img[alt*='场景']").count() == 5)
            check(f"{tag}: lab page no overflow/errors", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1") and len(errs) == 0, str(errs[:2]))
            p.close()

            # ---------------- FRIDAY ROOM invest ----------------
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html#/invest", wait_until="domcontentloaded")
            p.wait_for_timeout(1600)
            body = p.inner_text("body")
            check(f"{tag}: invest 0 errors", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: invest no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            vh = p.locator(".vhead").inner_text()
            check(f"{tag}: invest title", "投资与资本合作" in vh and "一起参与下一款有商业价值的产品" in vh)
            check(f"{tag}: invest status wording", "公司主体尚未注册" in vh and "个人创业项目形式运营" in vh and "设立中" not in body)
            check(f"{tag}: invest no equity numbers", all(x not in body for x in ["5%–10%", "5–10%", "目标估值"]))
            check(f"{tag}: invest 01-07", all(x in body for x in ["01 / 我们已经做出了什么", "02 / 为什么值得进一步了解", "03 / 我们如何创造收入", "04 / 未来 12 个月准备做什么", "05 / 可以通过什么方式参与", "06 / 资金去向与权益范围", "07 / 常见问题及直接交流"]))
            qs = ["为什么值得投资时铭", "为什么这些产品具有商业潜力", "资金准备如何使用", "投资人能够获得什么权益", "如何了解后续经营情况", "如果失败怎么办", "如果希望退出怎么办", "为什么未来部分产品不属于整体事业投资范围"]
            check(f"{tag}: invest 8 questions", all(q in body for q in qs))
            check(f"{tag}: invest three verdicts", p.locator(".inv-verdict .ivv").count() == 3 and "想入股" in body)
            check(f"{tag}: invest folds collapsed", p.locator("details.fold").count() == 10 and p.locator("details.fold[open]").count() == 0)
            check(f"{tag}: invest hunt image", p.evaluate("(()=>{const i=document.querySelector('.inv-hunt img');return !!i&&i.complete&&i.naturalWidth>0})()"))
            # FAQ fold
            p.locator("details.fold").nth(0).locator("summary").click(); p.wait_for_timeout(200)
            check(f"{tag}: invest fold opens", p.locator("details.fold[open]").count() == 1 and "不要求你现在下结论" in p.locator("details.fold").nth(0).inner_text())
            # intent form
            p.fill("#ivName", "王先生")
            p.click('#ivWho .chip[data-val="个人投资人"]')
            p.click('#ivDirs .chip[data-val="独立产品投资 · 猎虫"]')
            p.fill("#ivAmtOther", "80")
            p.click('#ivRes .chip[data-val="企业客户"]')
            p.fill("#ivQ", "猎虫什么时候开放合作？")
            p.click("#ivGen"); p.wait_for_timeout(350)
            out = p.locator("#ivOut").inner_text()
            mailto = p.locator("#ivMail").get_attribute("href") or ""
            check(f"{tag}: invest form generates", p.locator("#ivResult").is_visible() and "称呼：王先生" in out and "约 80 万" in out and "不构成报价" in out and mailto.startswith("mailto:shim16506@gmail.com?subject="))
            p.click("#ivReset"); p.wait_for_timeout(150)
            check(f"{tag}: invest form resets", not p.locator("#ivResult").is_visible() and p.locator("#invForm .chip.on").count() == 0)
            p.close()

            # FRIDAY ROOM home direct + 3 cooperation directions
            p = ctx.new_page()
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1000)
            fb = p.inner_text("body")
            check(f"{tag}: friday home three ways", "投资与资本合作" in fb and "代理与商业授权" in fb and "商业合作与共创" in fb and p.locator("#gate").count() == 0)
            check(f"{tag}: friday home no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.close()

            ctx.close()
        browser.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.4 preview regression (320/375/390/430/1440)",
        "base": BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v74-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
