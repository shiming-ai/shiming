#!/usr/bin/env python3
"""SHIMING V7.7 FRIDAY ROOM (private business lounge) regression (Playwright).

Covers the V7.7 lounge upgrade on top of V7.6:
  - header (brand + single 联系时铭 button), hero reel, deck of 3 material cards
  - card swipe / snap / quick-entry sync / live region
  - cooperation detail sheet: quick entry, active card, direct hash (#/invest|#/agency|#/biz),
    scroll lock + restore, CTA prefill, browser-back close
  - 3 real product cards + real screenshot lightbox
  - HUNT BUG easter egg popover -> #/prod/hunt
  - runtime data sync (public-products.json / aiy-pro-feed.json) keeps reel + deck state
  - weak network (aborted fetch) silent, reduced-motion path, multi-viewport overflow

Run: BASE=http://127.0.0.1:8769/ python3 tests/test_site_v77.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8769/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + detail) if detail else ""))


def attach_errs(p) -> list[str]:
    errs: list[str] = []
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p.on("pageerror", lambda e: errs.append("ERR " + str(e)))
    return errs


def card_ready(p, timeout: int = 4000) -> bool:
    try:
        p.wait_for_function("""(()=>{const cs=[...document.querySelectorAll('#rmDeck .rm-card')];return cs.length===3&&cs.every(c=>parseFloat(getComputedStyle(c).opacity)>0.98)})()""", timeout=timeout)
        return True
    except Exception:
        return False


def swipe(p, dx: float, y_off: float = 0.5, steps: int = 12) -> None:
    box = p.locator("#rmDeck .rm-card.is-active").bounding_box()
    x0 = box["x"] + box["width"] * 0.5
    y0 = box["y"] + box["height"] * y_off
    p.mouse.move(x0, y0)
    p.mouse.down()
    for i in range(1, steps + 1):
        p.mouse.move(x0 + dx * i / steps, y0 + 1.5 * i)
        p.wait_for_timeout(12)
    p.mouse.up()
    p.wait_for_timeout(700)


def main() -> int:
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        for width, height, mobile, tag in [(390, 844, True, "mobile390"), (1440, 900, False, "desktop1440")]:
            ctx = b.new_context(viewport={"width": width, "height": height}, is_mobile=mobile, device_scale_factor=2 if mobile else 1,
                                has_touch=mobile)
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1300)

            # ---- header / hero / structure ----
            check(f"{tag}: 0 console errors on load", len(errs) == 0, str(errs[:2]))
            check(f"{tag}: single contact button", p.locator("#rmTop a.rm-contact").count() == 1 and "联系时铭" in p.locator("#rmTop a.rm-contact").inner_text() and p.locator("#rmTop a").count() == 2)
            check(f"{tag}: brand present", p.locator("#rmTop .rm-mark").count() == 1 and "FRIDAY ROOM" in p.locator("#rmTop").inner_text())
            check(f"{tag}: old nav removed", p.locator(".tabbar").count() == 0 and p.locator(".topnav").count() == 0 and p.locator("#topnav").count() == 0)
            body = p.inner_text("body")
            check(f"{tag}: hero copy", "发现好产品，" in body and "做成好生意。" in body and "时铭的私人会客厅" in body)
            check(f"{tag}: old blocks removed", "看三大合作入口" not in body and "这里是时铭与 Crazy Friday 的私人商业会客厅" not in body and "无需注册" not in body and "一个值得实现的想法" not in body)
            check(f"{tag}: 3 cards + 3 quick + bug", p.locator("#rmDeck .rm-card[data-coop]").count() == 3 and p.locator(".rm-quick a[data-coop-link]").count() == 3 and p.locator("#rmBug").count() == 1)
            check(f"{tag}: deck revealed", card_ready(p))
            check(f"{tag}: no overflow on load", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.locator("#rmCoop").scroll_into_view_if_needed()
            p.wait_for_timeout(350)

            # ---- swipe deck ----
            swipe(p, -170)
            check(f"{tag}: swipe -> active 1", p.locator("#rmDeck").get_attribute("data-active") == "1")
            check(f"{tag}: quick synced to agency", p.locator(".rm-quick a.on").get_attribute("data-coop-link") == "agency")
            check(f"{tag}: live region announces", "代理授权" in p.locator("#rmDeckStatus").inner_text())
            swipe(p, 34, steps=18)
            check(f"{tag}: short swipe snaps back", p.locator("#rmDeck").get_attribute("data-active") == "1")
            swipe(p, -170)
            check(f"{tag}: swipe -> active 2 (biz)", p.locator("#rmDeck").get_attribute("data-active") == "2" and p.locator(".rm-quick a.on").get_attribute("data-coop-link") == "biz")
            swipe(p, 170)
            check(f"{tag}: swipe back -> active 1", p.locator("#rmDeck").get_attribute("data-active") == "1")
            check(f"{tag}: no overflow after swipes", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))

            # ---- click active card -> sheet ----
            p.wait_for_timeout(900)
            p.locator('#rmDeck .rm-card.is-active').click()
            p.wait_for_timeout(700)
            check(f"{tag}: active card opens agency sheet", p.locator("#rmSheet").evaluate("d=>d.open") and p.locator("#rmSheetPanel").get_attribute("class").find("theme-agency") >= 0)
            check(f"{tag}: hash is #/agency", p.evaluate("location.hash") == "#/agency")
            check(f"{tag}: sheet scroll lock", p.evaluate("document.body.style.position==='fixed' && document.body.classList.contains('sheet-open')"))
            sb = p.locator("#rmSheetBody").inner_text()
            check(f"{tag}: agency sheet content", "不自动等于股权" in sb and "权益及结算说明" in sb and "想谈代理、授权或渠道" in sb and "合作支持" in sb)
            check(f"{tag}: sheet cta prefilled", "#/contact?t=" in (p.locator("#rmSheetCta").get_attribute("href") or ""))
            check(f"{tag}: sheet no overflow", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))
            p.locator(".rm-sheet-close").click()
            p.wait_for_timeout(750)
            check(f"{tag}: sheet closes -> home", p.locator("#rmSheet").evaluate("d=>!d.open") and p.evaluate("location.hash") == "#/home")
            check(f"{tag}: scroll unlock + active kept", p.evaluate("document.body.style.position===''") and p.locator("#rmDeck").get_attribute("data-active") == "1")

            # ---- quick entry -> invest sheet, Esc close ----
            p.locator('.rm-quick a[data-coop-link="invest"]').click()
            p.wait_for_timeout(700)
            ib = p.locator("#rmSheetBody").inner_text()
            check(f"{tag}: quick invest opens sheet", p.locator("#rmSheet").evaluate("d=>d.open") and p.locator("#rmSheetPanel").get_attribute("class").find("theme-invest") >= 0)
            check(f"{tag}: invest sheet content + risk band", "投资权益与风险" in ib and "01 / 我们已经做出了什么" in ib and "07 / 常见问题及直接交流" in ib and "不构成报价" in ib)
            check(f"{tag}: invest sheet no demo valuation", all(x not in ib for x in ["300 万美元", "300 万美元", "100 万美元", "估值 300"]))
            p.keyboard.press("Escape")
            p.wait_for_timeout(750)
            check(f"{tag}: Esc closes sheet", p.locator("#rmSheet").evaluate("d=>!d.open") and p.evaluate("location.hash") == "#/home")

            # ---- biz via quick ----
            p.locator('.rm-quick a[data-coop-link="biz"]').click()
            p.wait_for_timeout(650)
            bb = p.locator("#rmSheetBody").inner_text()
            check(f"{tag}: biz sheet content", p.locator("#rmSheetPanel").get_attribute("class").find("theme-biz") >= 0 and "项目共创" in bb and "提出自己的合作方案" in bb)
            p.locator(".rm-sheet-scrim").click(position={"x": 6, "y": 6})
            p.wait_for_timeout(750)
            check(f"{tag}: scrim closes sheet", p.locator("#rmSheet").evaluate("d=>!d.open") and p.evaluate("location.hash") == "#/home")

            # ---- direct #/invest deep link ----
            p.goto(BASE + "friday-room.html#/invest", wait_until="domcontentloaded")
            p.wait_for_timeout(1200)
            check(f"{tag}: direct #/invest opens over home", p.locator("#rmSheet").evaluate("d=>d.open") and p.locator("#v77Home").count() == 1 and p.locator("#rmSheetBody").inner_text().count("收益") >= 1)
            p.locator(".rm-sheet-close").click()
            p.wait_for_timeout(750)
            check(f"{tag}: direct close returns home", p.locator("#rmSheet").evaluate("d=>!d.open") and p.locator("#v77Home").count() == 1 and p.evaluate("location.hash") == "#/home")

            # ---- product cards + lightbox ----
            p.locator("#rmProducts").scroll_into_view_if_needed()
            p.wait_for_timeout(500)
            check(f"{tag}: 3 product cards", p.locator("#rmProducts .rm-prod").count() == 3 and p.locator("#rmProducts .rm-shot[data-zoom-src]").count() == 3)
            check(f"{tag}: product shots loaded", p.evaluate("(()=>{const im=[...document.querySelectorAll('#rmProducts .rm-shot img, #rmProducts .rm-prod-art img')];return im.length>=6&&im.every(i=>i.complete&&i.naturalWidth>0)})()"))
            p.locator("#rmProducts .rm-shot[data-zoom-src]").first.click()
            p.wait_for_timeout(500)
            check(f"{tag}: lightbox opens", p.locator("#rmLb").evaluate("d=>d.open") and p.evaluate("(()=>{const i=document.querySelector('#rmLbImg');return !!i&&i.complete&&i.naturalWidth>0})()"))
            check(f"{tag}: lightbox title", len(p.locator("#rmLbTitle").inner_text()) > 3)
            p.keyboard.press("Escape")
            p.wait_for_timeout(500)
            check(f"{tag}: lightbox closes", p.locator("#rmLb").evaluate("d=>!d.open") and not p.evaluate("document.body.classList.contains('lb-open')"))

            # ---- HUNT BUG easter egg ----
            p.locator("#rmCoop").scroll_into_view_if_needed()
            p.wait_for_timeout(600)
            p.locator("#rmBug").click()
            p.wait_for_timeout(400)
            check(f"{tag}: bug pop opens", p.locator("#rmBugPop").is_visible() and p.locator('#rmBugPop a[href="#/prod/hunt"]').count() == 1)
            check(f"{tag}: bug pop copy", "想找人做个小程序" in p.locator("#rmBugPop").inner_text())
            p.locator("#rmBugClose").click()
            p.wait_for_timeout(300)
            check(f"{tag}: bug pop closes", not p.locator("#rmBugPop").is_visible())
            check(f"{tag}: no overflow end", not p.evaluate("document.documentElement.scrollWidth>window.innerWidth+1"))

            if tag == "desktop1440":
                # hover tilt on active card (fine pointer)
                p.locator("#rmCoop").scroll_into_view_if_needed()
                p.wait_for_timeout(400)
                cb = p.locator("#rmDeck .rm-card.is-active").bounding_box()
                p.mouse.move(cb["x"] + cb["width"] * 0.78, cb["y"] + cb["height"] * 0.32)
                p.wait_for_timeout(350)
                tr = p.locator("#rmDeck .rm-card.is-active").evaluate("e=>e.style.transform")
                check(f"{tag}: hover tilt transform", ("rotateX(" in tr and "rotateY(" in tr and "rotateX(0.00deg)" not in tr and "rotateY(0.00deg)" not in tr), tr[:90])
                # arrow key switching
                p.locator("#rmDeck .rm-card.is-active").focus()
                before = p.locator("#rmDeck").get_attribute("data-active")
                p.keyboard.press("ArrowLeft")
                p.wait_for_timeout(500)
                after = p.locator("#rmDeck").get_attribute("data-active")
                check(f"{tag}: keyboard switches card", before != after, f"{before}->{after}")
            check(f"{tag}: end 0 console errors", len(errs) == 0, str(errs[:3]))
            p.close()

            # ---- runtime sync: delayed fetch keeps state, updates version/date ----
            p = ctx.new_page()
            errs = attach_errs(p)
            p.add_init_script("""(()=>{const of=window.fetch.bind(window);window.fetch=function(u,o){if(/public-products\\.json|aiy-pro-feed\\.json/.test(String(u))){return new Promise(r=>setTimeout(()=>r(of(u,o)),1400));}return of(u,o);};})();""")
            def handle_products(route):
                route.fulfill(status=200, content_type="application/json", body=json.dumps({"products": [
                    {"id": "hunt", "version": "V1.9.9", "status": "beta", "updated": "2026-12-18"},
                    {"id": "xhs", "version": "V9.9.9", "status": "live", "updated": "2026-12-18"},
                    {"id": "aiy", "version": "V9.0.0", "updated": "2026-12-19"}]}))
            p.route("**/public-products.json", handle_products)
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(450)
            p.locator('#rmReel .rm-dot[data-dot="2"], .rm-dot[data-dot="2"]').first.click()
            # 轮播在跑马灯切换时会重建节点，这里用 evaluate 直接滚动，不依赖元素稳定性等待
            p.evaluate("document.querySelector('#rmCoop').scrollIntoView()")
            p.wait_for_timeout(250)
            p.locator("#rmDeck .rm-card.is-active").focus()
            p.keyboard.press("ArrowRight")
            p.wait_for_timeout(250)
            pre = p.evaluate("({slide:document.querySelector('#rmCount').textContent.trim(), card:document.querySelector('#rmDeck').getAttribute('data-active')})")
            p.wait_for_timeout(3200)
            post = p.evaluate("({slide:document.querySelector('#rmCount').textContent.trim(), card:document.querySelector('#rmDeck').getAttribute('data-active'), active:document.querySelector('#rmDeck').getAttribute('data-active')})")
            check(f"{tag}: sync keeps reel + deck state", pre["slide"] == "03 / 03" and pre["card"] == "1" and post["slide"] == "03 / 03" and post["card"] == "1", f"{pre} -> {post}")
            check(f"{tag}: sync applied version/date", "V9.9.9" in p.locator("#rmProducts").inner_text() and "2026-12-18" in p.locator("#rmProducts").inner_text())
            ptxt = p.locator("#rmProducts").inner_text()
            check(f"{tag}: product card shows synced data", "V9.9.9" in ptxt and "2026-12-18" in ptxt and "V1.9.9" in ptxt)
            check(f"{tag}: sync 0 console errors", len(errs) == 0, str(errs[:3]))
            p.close()

            # ---- weak network: aborted data fetches must fail silently ----
            p = ctx.new_page()
            errs = attach_errs(p)
            p.route("**/public-products.json", lambda r: r.abort())
            p.route("**/aiy-pro-feed.json", lambda r: r.abort())
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1600)
            ptxt = p.locator("#rmProducts").inner_text()
            js_errs = [e for e in errs if "net::ERR_FAILED" not in e and "Failed to load resource" not in e]
            check(f"{tag}: weak network fallback renders", p.locator("#rmProducts .rm-prod").count() == 3 and ("v7.0" in ptxt or "V7.0" in ptxt) and len(js_errs) == 0, f"js_errs={js_errs[:3]} net={len(errs)}")
            p.close()
            ctx.close()

        # ---- reduced motion ----
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, reduced_motion="reduce")
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
        p.wait_for_timeout(900)
        check("reduced: cards visible immediately", card_ready(p, 1200) and p.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"))
        p.locator("#rmCoop").scroll_into_view_if_needed()
        p.wait_for_timeout(300)
        p.locator("#rmBug").click()
        p.wait_for_timeout(250)
        check("reduced: bug pop still works", p.locator("#rmBugPop").is_visible())
        p.locator("#rmBugClose").click()
        p.wait_for_timeout(200)
        p.locator('.rm-quick a[data-coop-link="invest"]').click()
        p.wait_for_timeout(450)
        check("reduced: sheet opens", p.locator("#rmSheet").evaluate("d=>d.open"))
        p.locator(".rm-sheet-close").click()
        p.wait_for_timeout(350)
        check("reduced: sheet closes", p.locator("#rmSheet").evaluate("d=>!d.open") and not p.evaluate("document.body.classList.contains('sheet-open')"))
        check("reduced: 0 console errors", len(errs) == 0, str(errs[:2]))
        p.close()
        ctx.close()

        # ---- extra viewports: 320, 375, 430, 768, 1024, 1920 ----
        for width, height, mobile in [(320, 700, True), (375, 812, True), (430, 932, True), (768, 1024, False), (1024, 768, False), (1920, 1080, False)]:
            ctx = b.new_context(viewport={"width": width, "height": height}, is_mobile=mobile)
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
            p.wait_for_timeout(1100)
            p.evaluate("window.scrollTo(0, document.documentElement.scrollHeight/2)"); p.wait_for_timeout(300)
            p.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)"); p.wait_for_timeout(400)
            ok = p.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1") and p.locator("#rmDeck .rm-card").count() == 3 and p.locator("#rmProducts .rm-prod").count() == 3
            clipped = p.evaluate("""(()=>{const bad=[];document.querySelectorAll('#v77Home h1,#v77Home h2,#v77Home h3,.rm-prod-title,.rmc-title,.rm-quick a,.rm-prod-meta strong').forEach(e=>{if(e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).overflow!=='visible')bad.push(e.textContent.trim().slice(0,16));});return bad})()""")
            check(f"v{width}: no overflow + sections ok", ok and len(clipped) == 0 and len(errs) == 0, f"clipped={clipped[:3]} errs={errs[:2]}")
            p.close(); ctx.close()
        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.7 FRIDAY ROOM regression",
        "base": BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v77-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
