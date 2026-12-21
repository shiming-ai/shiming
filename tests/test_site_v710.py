#!/usr/bin/env python3
"""SHIMING V7.10 · AI 漫剧独立专题与商业接单入口 回归。

覆盖：
  - 静态：manju.html 结构（548.2 万口径 / 6 类可接商业单 / 5 步流程 / 6 问 FAQ / 边界 / 接单入口）
  - 静态：无外链资源、无密钥、首页与 FRIDAY ROOM 均存在直达入口
  - 桌面 1440：零报错、零外部请求、548.2 万首屏可见、锚点跳转、简报器生成/复制/清空、微信复制、FAQ
  - 入口：首页「AI 内容商业」弹层 → 专题页；FRIDAY ROOM 页脚 → 专题页；首页布局未改
  - 手机 320 / 360 / 375 / 390 / 430：无横向溢出、单列布局、触控可用
  - 平板 768 / 1024 与减少动态偏好：可用、无报错
  - 性能：首次请求数、传输体积、DOMContentLoaded 时间

运行：BASE=http://127.0.0.1:8781/ python3 tests/test_site_v710.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8781/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": str(detail)[:300]})
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f" :: {detail}"), flush=True)


def attach_errs(page):
    errs: list[str] = []

    def on_console(m):
        if m.type == "error":
            errs.append("console: " + m.text[:160])

    def on_page(e):
        errs.append("pageerror: " + str(e)[:180])

    page.on("console", on_console)
    page.on("pageerror", on_page)
    return errs


CONTACT_LINK = "friday-room.html#/contact?t=" + "AI%E6%BC%AB%E5%89%A7%E5%95%86%E4%B8%9A%E5%90%88%E4%BD%9C"


def main() -> int:
    html = (ROOT / "manju.html").read_text(encoding="utf-8")
    idx = (ROOT / "index.html").read_text(encoding="utf-8")
    room = (ROOT / "friday-room.html").read_text(encoding="utf-8")

    # ---------------- static ----------------
    check("static: page exists + head meta", "<!DOCTYPE html>" in html and 'lang="zh-CN"' in html and 'name="viewport"' in html and "<title>" in html)
    check("static: canonical + description + og", 'rel="canonical" href="https://shiming-ai.github.io/shiming/manju.html"' in html and 'name="description"' in html and 'property="og:title"' in html)
    check("static: 548.2 万 headline stat", "548.2" in html and "单条作品累计播放" in html and "548.2" in html.split('class="mj-num"', 1)[1][:120])
    check("static: statistic scope + date disclosed", "2026-12-21" in html and "累计播放" in html and "不构成对其他作品" in html)
    check("static: 6 service directions", html.count('class="mj-card"') == 6 and "品牌定制漫剧" in html and "商业接单" in html)
    check("static: 5-step process", html.count('class="mj-step"') == 5)
    check("static: 6 FAQ entries", html.count("<details>") == 6)
    check("static: boundaries (do / don't)", 'class="mj-bound"' in html and 'class="mj-bound warn"' in html and "不承诺播放量" in html and "不承接违法违规" in html)
    check("static: intake form controls", all(x in html for x in ['id="mjType"', 'id="mjTopic"', 'id="mjForm"', 'id="mjPlatform"', 'id="mjWhen"', 'id="mjContact"', 'id="mjExtra"', 'id="mjBuild"', 'id="mjReset"', 'id="mjBrief"', 'id="mjStatus"']))
    check("static: 6 intake type chips", html.count('class="mj-chip"') == 6)
    check("static: contact WeChat + FRIDAY ROOM link", 'data-copy="R26184352Y"' in html and 'data-copy="Yshim16506"' in html and CONTACT_LINK in html)
    check("static: local-only brief (no submit/upload)", "<form" not in html and "fetch(" not in html and "XMLHttpRequest" not in html and "不上传" in html)
    check("static: only shared stylesheet, no external resources", 'src="http' not in html and "src='http" not in html and 'href="http' not in html.replace('href="https://shiming-ai.github.io/shiming/manju.html"', "") and '<link rel="stylesheet" href="assets/seven.css">' in html)
    check("static: reduced motion + responsive rules", "@media (prefers-reduced-motion:reduce)" in html and "@media (max-width:640px)" in html and "@media (max-width:360px)" in html)
    check("static: homepage kept intact", 'class="footer-room"' in idx and 'class="hero"' in idx and '<h1>时铭' in idx and 'data-id="cap-content"' in idx)
    check("static: homepage cap-content mentions 548.2 万 + link", "548.2 万" in idx and "查看 AI 漫剧专题与商业接单" in idx and "a.href='manju.html'" in idx)
    check("static: FRIDAY ROOM footer links to manju", '<a href="manju.html">AI 漫剧专题</a>' in room)

    # static link audit for manju.html
    hrefs = re.findall(r'href="([^"]+)"', html)
    local_hrefs = [h for h in hrefs if not h.startswith(("#", "http", "mailto:", "tel:"))]
    missing = []
    for h in local_hrefs:
        path = h.split("#")[0].split("?")[0]
        if path and not (ROOT / path).exists():
            missing.append(h)
    anchors = [h[1:] for h in hrefs if h.startswith("#") and len(h) > 1]
    ids = set(re.findall(r'id="([^"]+)"', html))
    missing_anchors = [a for a in anchors if a not in ids]
    check("static: all local links resolve", len(local_hrefs) >= 8 and not missing, f"{local_hrefs} missing={missing}")
    check("static: all in-page anchors exist", not missing_anchors and "#intake" in hrefs and "#proof" in hrefs, str(missing_anchors))

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        # ---------------- desktop 1440 ----------------
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
        p = ctx.new_page()
        errs = attach_errs(p)
        reqs: list[str] = []
        p.on("request", lambda r: reqs.append(r.url))
        p.goto(BASE + "manju.html", wait_until="load")
        p.wait_for_timeout(400)
        check("desktop: no console/page errors on load", len(errs) == 0, errs[:3])
        check("desktop: only 2 requests (html + css), no external", len(reqs) == 2 and all(BASE.rstrip("/") in r for r in reqs), str(reqs[:4]))
        perf = p.evaluate("(()=>{var n=performance.getEntriesByType('navigation')[0];var rs=performance.getEntriesByType('resource');return {dcl:Math.round(n.domContentLoadedEventEnd),load:Math.round(n.loadEventEnd),res:rs.map(function(r){return [r.name.split('/').pop(),Math.round(r.transferSize||r.decodedBodySize||0)]})}})()")
        res_total = sum(x[1] for x in perf["res"])
        check("desktop: fast first paint (DCL < 800ms) and light transfer", perf["dcl"] < 800 and res_total < 80_000, f"{perf} res_total={res_total}")
        check("desktop: no horizontal overflow", p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        tick = p.evaluate("(()=>{var t=document.querySelector('.mj-ticket').getBoundingClientRect();var h=document.querySelector('.mj-hero h1');return {l:t.left,r:t.right,t:t.top,b:t.bottom,vw:innerWidth,vh:innerHeight,h1:h.innerText}})()")
        check("desktop: 548.2 万 ticket visible in hero", tick["r"] <= tick["vw"] and tick["l"] >= 0 and tick["t"] < tick["vh"] and "漫剧" in tick["h1"], str(tick)[:220])
        num = p.evaluate("(()=>{var e=document.querySelector('.mj-num');var r=e.getBoundingClientRect();var s=getComputedStyle(e);return {fs:parseFloat(s.fontSize),w:Math.round(r.width),h:Math.round(r.height),txt:e.innerText.replace(/\\s+/g,'')}})()")
        check("desktop: big number renders large + text 548.2万", num["fs"] >= 100 and num["txt"].startswith("548.2万"), str(num))

        # anchor jump to proof
        p.click('a[href="#proof"]')
        p.wait_for_timeout(700)
        in_view = p.evaluate("(()=>{var r=document.querySelector('#proof').getBoundingClientRect();return r.top>=-5 && r.top<innerHeight*0.6})()")
        check("desktop: proof anchor scrolls from hero", bool(in_view))

        # chips single-select semantics
        chips = p.locator("#mjType .mj-chip")
        chips.nth(0).click()
        s1 = p.evaluate("Array.from(document.querySelectorAll('#mjType .mj-chip')).map(function(x){return x.getAttribute('aria-pressed')})")
        chips.nth(2).click()
        s2 = p.evaluate("Array.from(document.querySelectorAll('#mjType .mj-chip')).map(function(x){return x.getAttribute('aria-pressed')})")
        chips.nth(2).click()
        s3 = p.evaluate("Array.from(document.querySelectorAll('#mjType .mj-chip')).map(function(x){return x.getAttribute('aria-pressed')})")
        check("chips: single select, click again to clear", s1 == ["true", "false", "false", "false", "false", "false"] and s2.count("true") == 1 and s2[2] == "true" and set(s3) == {"false"}, f"{s1} / {s2} / {s3}")

        # build brief
        p.evaluate("document.querySelector('#intake').scrollIntoView()")
        chips.nth(1).click()
        p.fill("#mjTopic", "都市逆袭 × 本地餐饮品牌")
        p.select_option("#mjForm", "单集（1 集）")
        p.select_option("#mjPlatform", "抖音")
        p.fill("#mjWhen", "1 月中旬")
        p.fill("#mjContact", "wx-demo-001")
        p.fill("#mjExtra", "有原创剧本，想做 60 秒竖屏样片，预算待沟通")
        p.click("#mjBuild")
        p.wait_for_timeout(350)
        brief = p.inner_text("#mjBrief")
        status = p.inner_text("#mjStatus")
        check("brief: builds structured text with all fields", all(x in brief for x in ["合作类型：小说 / IP 改编样片", "题材 / 行业：都市逆袭 × 本地餐饮品牌", "期望形式：单集（1 集）", "目标平台：抖音", "期望上线：1 月中旬", "联系方式：wx-demo-001", "预算待沟通", "本机生成"]), brief[:260])
        check("brief: copied to clipboard + status ok", "已复制" in status and p.evaluate("navigator.clipboard.readText()").strip() == brief.strip(), status)
        check("brief: height bounded (pre scrollable, no overflow)", p.evaluate("document.querySelector('#mjBrief').scrollWidth <= document.querySelector('#mjBrief').clientWidth + 2"))

        # reset
        p.click("#mjReset")
        p.wait_for_timeout(150)
        after = p.evaluate("({t:document.querySelector('#mjTopic').value,c:document.querySelector('#mjContact').value,b:document.querySelector('#mjBrief').textContent,s:document.querySelector('#mjStatus').textContent,any:Array.from(document.querySelectorAll('#mjType .mj-chip')).some(function(x){return x.getAttribute('aria-pressed')==='true'})})")
        check("reset: clears inputs, chips, output", after["t"] == "" and after["c"] == "" and after["any"] is False and "点「生成并复制简报」" in after["b"] and after["s"] == "", str(after)[:200])

        # copy wechat
        p.click('.mj-mini[data-copy="R26184352Y"]')
        p.wait_for_timeout(200)
        tshow = p.evaluate("document.querySelector('#mjToast').classList.contains('show')")
        ttxt = p.inner_text("#mjToast")
        clip = p.evaluate("navigator.clipboard.readText()")
        check("wechat: copy button copies ID + toast", tshow and "R26184352Y" in ttxt and clip.strip() == "R26184352Y", f"{ttxt} / {clip}")

        # FAQ accordion
        d0 = p.locator(".mj-faq details").nth(0)
        d0.locator("summary").click()
        p.wait_for_timeout(150)
        open1 = d0.get_attribute("open") is not None and d0.locator(".a").is_visible()
        d0.locator("summary").click()
        p.wait_for_timeout(120)
        open2 = d0.get_attribute("open") is None
        check("faq: opens and closes", open1 and open2)
        check("desktop: no errors after interactions", len(errs) == 0, errs[:3])
        ctx.close()

        # ---------------- entry from homepage ----------------
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "index.html", wait_until="domcontentloaded")
        p.wait_for_timeout(900)
        hero_txt = p.inner_text("h1") + " " + p.inner_text(".hero h2")
        fr_count = p.locator(".footer-room").count()
        p.evaluate("document.querySelector('[data-id=\"cap-content\"]').scrollIntoView({block:'center'})")
        p.wait_for_timeout(300)
        p.click('[data-id="cap-content"]')
        p.wait_for_timeout(300)
        dlg = p.evaluate("(()=>{var d=document.querySelector('#detail');var l=document.querySelector('#public-detail-links a[href=\"manju.html\"]');return {open:d.open,txt:document.querySelector('#detail-text').textContent,link:!!l,linkTxt:l?l.textContent:'',vis:l?!!(l.offsetWidth||l.offsetHeight):false}})()")
        check("home: AI 内容商业 modal shows 548.2 万 + 专题 link", dlg["open"] and "548.2 万" in dlg["txt"] and dlg["link"] and dlg["vis"] and "AI 漫剧专题" in dlg["linkTxt"], str(dlg)[:260])
        p.click('#public-detail-links a[href="manju.html"]')
        p.wait_for_load_state("domcontentloaded")
        p.wait_for_timeout(300)
        check("home → manju: navigates to topic page", p.url.endswith("/manju.html") and "548.2" in p.inner_text(".mj-num"), p.url)
        check("home: still classic hero + footer-room entry", "时铭" in hero_txt and "一个人，一群 AI" in hero_txt and fr_count == 1, hero_txt[:80])
        check("home → manju: no errors", len(errs) == 0, errs[:3])
        ctx.close()

        # ---------------- entry from FRIDAY ROOM ----------------
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "friday-room.html#/home", wait_until="domcontentloaded")
        p.wait_for_timeout(1400)
        link = p.locator('a[href="manju.html"]')
        cnt = link.count()
        vis = False
        if cnt:
            link.first.scroll_into_view_if_needed()
            p.wait_for_timeout(300)
            vis = link.first.is_visible()
        check("friday-room: footer 公开空间 has manju link (visible)", cnt >= 1 and vis, f"count={cnt} vis={vis}")
        if cnt:
            link.first.click()
            p.wait_for_load_state("domcontentloaded")
            p.wait_for_timeout(300)
            check("friday-room → manju: navigates", p.url.endswith("/manju.html") and p.locator(".mj-num").inner_text().replace(" ", "").startswith("548.2"))
        check("friday-room → manju: no errors", len(errs) == 0, errs[:3])
        ctx.close()

        # ---------------- mobile widths ----------------
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932)]:
            ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=2)
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "manju.html", wait_until="load")
            p.wait_for_timeout(300)
            m = p.evaluate("""(()=>{
              var vw=innerWidth, de=document.documentElement;
              var t=document.querySelector('.mj-ticket').getBoundingClientRect();
              var n=document.querySelector('.mj-num').getBoundingClientRect();
              var over=[];
              document.querySelectorAll('body *').forEach(function(el){var r=el.getBoundingClientRect(); if(r.width>0 && (r.right>vw+1.5 || r.left<-1.5) && getComputedStyle(el).position!=='fixed'){ over.push(el.tagName+'.'+(el.className||'').toString().slice(0,24)+':'+Math.round(r.left)+'-'+Math.round(r.right)); }});
              var gs=getComputedStyle(document.querySelector('.mj-grid')).gridTemplateColumns.split(' ').length;
              var ss=getComputedStyle(document.querySelector('.mj-steps')).gridTemplateColumns.split(' ').length;
              return {sw:de.scrollWidth,vw:vw,over:over.slice(0,5),tL:Math.round(t.left),tR:Math.round(t.right),nR:Math.round(n.right),gs:gs,ss:ss,ctaH:Math.round(document.querySelector('.mj-hero .mj-btn.primary').getBoundingClientRect().height)}
            })()""")
            ok = m["sw"] <= m["vw"] + 1 and m["tR"] <= m["vw"] + 1 and m["tL"] >= -1 and m["nR"] <= m["vw"] + 1 and not m["over"] and m["gs"] == 1 and m["ss"] == 1 and m["ctaH"] >= 40
            check(f"mobile {w}: no overflow, single-column grids, usable CTA", ok, str(m))
            check(f"mobile {w}: no errors", len(errs) == 0, errs[:2])
            if w == 390:
                p.evaluate("document.querySelector('#intake').scrollIntoView()")
                p.locator("#mjType .mj-chip").nth(0).tap()
                p.fill("#mjTopic", "宠物品牌节日短剧")
                p.locator("#mjBuild").tap()
                p.wait_for_timeout(350)
                check("mobile 390: tap chip + build brief works", "品牌定制漫剧" in p.inner_text("#mjBrief") and "宠物品牌节日短剧" in p.inner_text("#mjBrief") and "已复制" in p.inner_text("#mjStatus"), p.inner_text("#mjStatus"))
                check("mobile 390: no errors after intake", len(errs) == 0, errs[:2])
            ctx.close()

        # ---------------- tablet / desktop widths ----------------
        for w, h, cols, steps in [(768, 1024, 2, 3), (1024, 768, 3, 5)]:
            ctx = b.new_context(viewport={"width": w, "height": h})
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "manju.html", wait_until="load")
            p.wait_for_timeout(250)
            t = p.evaluate("""()=>{
              var g=getComputedStyle(document.querySelector('.mj-grid')).gridTemplateColumns.split(' ').length;
              var s=getComputedStyle(document.querySelector('.mj-steps')).gridTemplateColumns.split(' ').length;
              return {sw:document.documentElement.scrollWidth,vw:innerWidth,g:g,s:s}
            }""")
            check(f"viewport {w}: no overflow + expected grid ({cols} cols / {steps} steps)", t["sw"] <= t["vw"] + 1 and t["g"] == cols and t["s"] == steps, str(t))
            check(f"viewport {w}: no errors", len(errs) == 0, errs[:2])
            ctx.close()

        # ---------------- reduced motion ----------------
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "manju.html", wait_until="load")
        p.wait_for_timeout(300)
        rm = p.evaluate("(()=>{var c=document.querySelectorAll('.mj-card')[0];var b=getComputedStyle(c).transitionDuration;return {sw:document.documentElement.scrollWidth<=innerWidth+1,hover:getComputedStyle(c).transform,td:b}})()")
        check("reduced-motion: loads clean, no overflow", rm["sw"] and len(errs) == 0, f"{rm} {errs[:2]}")
        ctx.close()

        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.10 AI 漫剧专题与商业接单入口",
        "generated_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S %z"),
        "base": BASE,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v710-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
