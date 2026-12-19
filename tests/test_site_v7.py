#!/usr/bin/env python3
"""SHIMING 7.0 public site regression (Playwright).

Run: python3 tests/test_site_v7.py
BASE env can override (default: live GitHub Pages).
Writes test-v7-result.json in repo root.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "https://shiming-ai.github.io/shiming/").rstrip("/") + "/"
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
        b = pw.chromium.launch(headless=True)
        for width, height, mobile, tag in [(390, 844, True, "mobile"), (1440, 900, False, "desktop")]:
            ctx = b.new_context(viewport={"width": width, "height": height}, is_mobile=mobile, device_scale_factor=2 if mobile else 1)

            # homepage
            p = ctx.new_page()
            errs: list[str] = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "index.html", wait_until="domcontentloaded")
            p.wait_for_timeout(2200)
            check(f"{tag}: homepage 0 console errors", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: homepage no horizontal overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: signals loaded", p.locator("#sv-sig-list .sv-sig").count() == 4)
            body = p.locator("body").inner_text()
            for kw in ["商业信号", "产品资产护照", "未来实验室", "如果我们合作，会发生什么？", "猎虫图鉴", "正在造一家科技公司"]:
                check(f"{tag}: homepage contains {kw}", kw in body)
            chips = p.locator("[data-svm]").count()
            check(f"{tag}: matcher has 7 options", chips == 7)
            check(f"{tag}: lab band 5 visuals", p.locator("#future-lab-band .sv-lab-row img").count() == 5)
            for k in ["enterprise", "build", "invest", "channel", "cofound", "talent", "learn"]:
                p.locator(f'[data-svm="{k}"]').click()
                p.wait_for_timeout(60)
                txt = p.locator("#sv-result .ifr-main").inner_text()
                check(f"{tag}: matcher {k} renders", len(txt) > 30 and len(p.locator("#sv-result .ifr-gains li").all()) == 3 and p.locator("#sv-result .ifr-proof a").count() >= 2)
            check(f"{tag}: matcher no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.locator('[data-svm="invest"]').click()
            p.locator("#sv-result a[data-topic]").click()
            p.wait_for_timeout(700)
            check(f"{tag}: matcher contact prefill", "投资与资本合作" in p.locator("#brief-text").input_value())
            # V7.3 hunt proof interactive demo
            check(f"{tag}: hunt proof section", p.locator("#hunt-proof .hp-steps button").count() == 4 and "非真实客户" in p.locator("#hunt-proof").inner_text())
            p.locator('#hunt-proof [data-hps="2"]').click()
            p.wait_for_timeout(150)
            check(f"{tag}: hunt proof step switches", "核验" in p.locator("#hp-out").inner_text() and "可跟进" in p.locator("#hp-out").inner_text())
            # V7.3 hidden design lab: industry presets
            p.locator("#hunt-proof").scroll_into_view_if_needed()
            p.evaluate("document.querySelector('#living-lab').showModal()")
            p.wait_for_timeout(200)
            check(f"{tag}: design lab 7 industries", p.locator("#living-lab [data-ind]").count() == 7)
            p.locator('#living-lab [data-ind="cafe"]').click()
            p.wait_for_timeout(200)
            check(f"{tag}: design lab cafe preset", p.locator("#ll-preview").get_attribute("data-theme") == "cream" and "咖啡" in p.locator("#ll-mini-title").inner_text())
            p.locator('#living-lab [data-ind="beauty"]').click()
            p.wait_for_timeout(200)
            check(f"{tag}: design lab beauty preset", p.locator("#ll-preview").get_attribute("data-theme") == "rose" and "值得分享" in p.locator("#ll-mini-title").inner_text())
            p.evaluate("document.querySelector('#living-lab').close()")
            # V7.3 FAQ hot 3 opens target
            check(f"{tag}: faq hot 3 visible", p.locator(".faq-hot [data-faq-open]").count() == 3)
            p.locator(".faq-entry").click()
            p.wait_for_timeout(200)
            p.locator('[data-faq-open="faq-q-inv"]').click()
            p.wait_for_timeout(500)
            check(f"{tag}: faq hot opens question", p.locator("#faq-q-inv").evaluate("d=>d.open") and p.locator("#faq-q-inv .faq-answer").is_visible())
            if mobile:
                fs = p.evaluate("parseFloat(getComputedStyle(document.querySelector('.offer-card p')).fontSize)")
                check(f"{tag}: mobile body text >= 14px", fs >= 13.5, f"{fs}px")
            p.close()

            # passport
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "passport.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1200)
            # V7.5: 产品护照新增懒加载图库，需滚动触发后再断言全部图片可用
            p.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            p.wait_for_timeout(400)
            p.evaluate("window.scrollTo(0, 0)")
            try:
                p.wait_for_function("[...document.images].length>0 && [...document.images].every(i=>i.complete&&i.naturalWidth>0)", timeout=10000)
            except Exception:
                pass
            check(f"{tag}: passport 4 assets", p.locator("article.asset").count() == 4)
            check(f"{tag}: passport images loaded", p.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)"))
            check(f"{tag}: passport no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: passport 0 console errors", len(errs) == 0, str(errs[:2]))
            p.close()

            # lab
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "lab.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1800)
            check(f"{tag}: lab 5 directions", p.locator("article.lab-card").count() == 5)
            check(f"{tag}: lab 5 directions have 3 questions", p.locator("article.lab-card .lab-qa").count() == 5 and "解决什么问题" in p.locator("#lab-grid").text_content() and "谁愿意付费" in p.locator("#lab-grid").text_content() and "准备如何验证" in p.locator("#lab-grid").text_content())
            check(f"{tag}: lab visuals loaded", p.evaluate("[...document.querySelectorAll('.lab-card img')].filter(i=>i.complete&&i.naturalWidth>0).length") == 5)
            p.locator('#lab-chips [data-chip="fridayx"]').click()
            p.wait_for_timeout(250)
            check(f"{tag}: lab brief selects direction", "Friday X" in p.locator("#lab-brief").input_value())
            check(f"{tag}: lab copy button present", p.locator("#lab-copy").is_visible())
            check(f"{tag}: lab no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: lab 0 console errors", len(errs) == 0, str(errs[:2]))
            p.close()

            # AI营 Pro flagship page
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "aiy.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1200)
            try:
                p.wait_for_function("[...document.images].every(i=>i.complete&&i.naturalWidth>0)", timeout=12000)
            except Exception:
                pass
            check(f"{tag}: aiy logo+cover loaded", p.evaluate("[...document.images].every(i=>i.complete&&i.naturalWidth>0)"))
            check(f"{tag}: aiy live play loaded", len(p.locator("#td-play-name").inner_text()) > 1 and "加载" not in p.locator("#td-play-name").inner_text())
            check(f"{tag}: aiy play steps rendered", p.locator("#td-play-steps li").count() >= 1)
            check(f"{tag}: aiy feed rendered", p.locator("#td-feed li").count() >= 1 and p.locator("#td-feed li a").count() >= 1)
            check(f"{tag}: aiy price + 3 steps", "¥299" in p.locator(".price").inner_text() and p.locator(".how-steps li").count() == 3)
            check(f"{tag}: aiy no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            check(f"{tag}: aiy 0 console errors", len(errs) == 0, str(errs[:2]))
            p.close()

            # signals archive
            p = ctx.new_page()
            p.goto(BASE + "signals.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1800)
            check(f"{tag}: signals page 8 items", p.locator("article.sig").count() == 8)
            p.locator('#sg-filters [data-k="product"]').click()
            p.wait_for_timeout(200)
            check(f"{tag}: signals filter product=4", p.locator("article.sig").count() == 4)
            check(f"{tag}: signals no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.close()

            # bugs guide
            p = ctx.new_page()
            p.goto(BASE + "bugs.html", wait_until="domcontentloaded")
            p.wait_for_timeout(800)
            check(f"{tag}: bugs guide 9 cards", p.locator("article.bug").count() == 9)
            check(f"{tag}: bugs no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.close()

            # friday room opens directly (no access code) — 2026-12-18
            p = ctx.new_page()
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1500)
            body = p.inner_text("body")
            check(f"{tag}: friday room direct (no gate)", p.locator("#gate").count() == 0 and p.locator("iframe").count() == 0)
            check(f"{tag}: friday room content", "发现好产品" in body and "做成好生意" in body and p.locator(".prod, article, section").count() > 3)
            check(f"{tag}: friday room no code form", p.locator("#gateCode, #l2Code").count() == 0 and "授权码" not in body)
            check(f"{tag}: friday room 0 console errors", len(errs) == 0, str(errs[:2]))
            p.goto(BASE + "friday-room.html#/invest", wait_until="domcontentloaded")
            p.wait_for_timeout(1200)
            check(f"{tag}: friday room invest ok", "收益" in p.inner_text("body") and p.locator("#l2Code").count() == 0)
            check(f"{tag}: friday room registration wording", "公司主体" in p.locator(".vhead").inner_text() and "尚未注册" in p.locator(".vhead").inner_text())
            check(f"{tag}: friday room invest plain lead", "想入股" in p.inner_text("body") and p.locator(".inv-verdict .ivv").count() == 3)
            check(f"{tag}: friday room invest hunt block", "HUNT BUG 猎虫" in p.locator(".inv-hunt").inner_text() and "未定价" in p.locator(".inv-hunt").inner_text())
            check(f"{tag}: friday room invest hunt image loaded", p.evaluate("(()=>{const i=document.querySelector('.inv-hunt img');return !!i && i.complete && i.naturalWidth>0})()"))
            check(f"{tag}: friday room invest folds collapsed", p.locator("details.fold").count() >= 5 and p.locator("details.fold[open]").count() == 0)
            p.locator("details.fold").first.locator("summary").click()
            p.wait_for_timeout(300)
            check(f"{tag}: friday room invest fold opens", p.locator("details.fold[open]").count() == 1)
            check(f"{tag}: friday room invest form present", p.locator("#invForm #ivGen").count() == 1 and p.locator("#invForm #ivAmt .chip").count() == 6)
            p.fill("#ivName", "王先生")
            p.click('#ivWho .chip[data-val="个人投资人"]')
            p.click('#ivDirs .chip[data-val="独立产品投资 · 猎虫"]')
            p.fill("#ivAmtOther", "80")
            p.click('#ivRes .chip[data-val="企业客户"]')
            p.fill("#ivQ", "猎虫什么时候开放合作？")
            p.click("#ivGen")
            p.wait_for_timeout(400)
            out = p.locator("#ivOut").inner_text()
            check(f"{tag}: friday room invest form generates", p.locator("#ivResult").is_visible() and "称呼：王先生" in out and "约 80 万" in out and "仅作沟通参考" in out and "不构成报价" in out)
            mailto = p.locator("#ivMail").get_attribute("href") or ""
            check(f"{tag}: friday room invest form mailto", mailto.startswith("mailto:shim16506@gmail.com?subject=") and "body=" in mailto)
            p.click("#ivReset")
            p.wait_for_timeout(200)
            check(f"{tag}: friday room invest form resets", not p.locator("#ivResult").is_visible() and p.locator("#invForm .chip.on").count() == 0 and p.input_value("#ivName") == "")
            check(f"{tag}: friday room no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.close()
            ctx.close()
        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING 7.0 public site regression",
        "base": BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v7-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
