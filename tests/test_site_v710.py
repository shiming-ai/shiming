#!/usr/bin/env python3
"""SHIMING V7.10 · AI 漫剧专题页 回归（去「装」版：一页纸、平白话）。

覆盖：
  - 静态：manju.html 结构（548.2 万 / 6 类能接的单 / 怎么合作 / 联系方式 / 4 问 FAQ）
  - 静态：无表单、无外部资源；无编号区块 / 英文小标 / 巨大字号卡 / 仪式化步骤
  - 静态：首页与 FRIDAY ROOM 的直达入口、首页布局未改
  - 桌面 1440：零报错、零外部请求、548.2 万首屏可见、数字字号不过火、复制、FAQ
  - 手机 320 / 360 / 375 / 390 / 430：无横向溢出、单列、复制按钮可点按
  - 平板 768 / 1024 与减少动态偏好：可用、无报错
  - 性能与长度：2 个请求、DOMContentLoaded、页高

运行：BASE=http://127.0.0.1:8781/ python3 tests/test_site_v710.py
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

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
    check("static: topic-specific share card (not site-wide og-cover)", 'property="og:image" content="https://shiming-ai.github.io/shiming/assets/manju-cover.jpg"' in html and 'name="twitter:image" content="https://shiming-ai.github.io/shiming/assets/manju-cover.jpg"' in html and 'property="og:image:width" content="1200"' in html and 'property="og:image:height" content="630"' in html and "og-cover.png" not in html)
    _cv = ROOT / "assets" / "manju-cover.jpg"
    _cv_ok = False
    _cv_detail = "missing"
    if _cv.exists():
        from PIL import Image as _Img
        with _Img.open(_cv) as _im:
            _cv_ok = _im.size == (1200, 630) and _im.format == "JPEG"
            _cv_detail = f"{_im.size} {_im.format} {_cv.stat().st_size} bytes"
    check("static: share card file 1200x630 JPEG under 120 KB", _cv_ok and _cv.stat().st_size < 120_000, _cv_detail)
    check("static: no stale date stamp (year-month wording)", "2026-12-21" not in html and "截至 2026 年 12 月" in html)
    check("static: headline + plain-spoken h1", "<h1>AI 漫剧，接单中。</h1>" in html)
    check("static: 548.2 万 stat in hero, one line of context", '<b>548.2<i>万</i></b>' in html and "单条作品累计播放" in html and "截至 2026 年 12 月" in html and "平台创作者后台" in html)
    check("static: 6 service rows as plain list", html.count("<li><b>") == 6 and all(x in html for x in ["品牌定制漫剧", "小说 / IP 改编样片", "漫剧 / 短剧承制", "账号内容更新", "广告 / 电商内容", "<b>其他</b>"]))
    check("static: 4 FAQ entries", html.count("<details>") == 4)
    check("static: contact = 2 WeChat copy buttons + FRIDAY ROOM link", html.count('class="mj-copy"') == 2 and 'data-copy="R26184352Y"' in html and 'data-copy="Yshim16506"' in html and CONTACT_LINK in html)
    check("static: no form / no network from page", "<form" not in html and "<input" not in html and "<textarea" not in html and "<select" not in html and "fetch(" not in html and "XMLHttpRequest" not in html)
    check("static: no staged gadgetry (no numbered blocks / EN kicker / ticket / step columns)", all(x not in html for x in ["AI COMIC DRAMA", "PROOF &amp; SCOPE", 'class="mj-no"', 'class="mj-head"', 'class="mj-ticket"', 'class="mj-steps"', 'class="mj-work-no"']))
    check("static: old over-written / staged copy removed", all(x not in html for x in ["VERIFIED DATA", "只写可核实", "需求简报器", "我会做到的", "对齐需求", "交付清单", "书面确认", "发三句话", "不用填表", "方便优先看到", "每一步留一个确认点", "从一个设定开始", "AI 漫剧 · AI Comic Drama"]))
    check("static: only shared stylesheet, no external resources", 'src="http' not in html and "src='http" not in html and 'href="http' not in html.replace('href="https://shiming-ai.github.io/shiming/manju.html"', "") and '<link rel="stylesheet" href="assets/seven.css">' in html)
    check("static: reduced motion + responsive rules", "@media (prefers-reduced-motion:reduce)" in html and "@media (max-width:640px)" in html and "@media (max-width:360px)" in html)
    check("static: homepage kept intact", 'class="footer-room"' in idx and 'class="hero"' in idx and '<h1>时铭' in idx and 'data-id="cap-content"' in idx)
    check("static: homepage cap-content mentions 548.2 万 + link", "548.2 万" in idx and "查看 AI 漫剧专题与商业接单" in idx and "a.href='manju.html'" in idx)
    check("static: FRIDAY ROOM footer links to manju", '<a href="manju.html">AI 漫剧专题</a>' in room)
    check("static: page size stays light (< 16 KB)", len(html.encode("utf-8")) < 16_000, f"{len(html.encode('utf-8'))} bytes")

    # 小红书 AI 运营工作台：体验 / 购买链接改为带 sharecode 的新地址（旧地址 403「链接不完整」）
    xhs_files = ["index.html", "intro.html", "friday-room.html", "product-assets.json", "public-products.json"]
    xhs_urls: list[str] = []
    for fn in xhs_files:
        txt = (ROOT / fn).read_text(encoding="utf-8")
        xhs_urls += re.findall(r'https://af3da2f9900991ade\.app\.workbuddy\.link[^"\'<>\s]*', txt)
    xhs_urls = [u.rstrip("\\") for u in xhs_urls]
    demo_old = [u for u in xhs_urls if "demo=1" in u and "sharecode=57IATHJP6N" not in u]
    buy_old = [u for u in xhs_urls if u.endswith("/buy.html")]
    check("static: xhs demo/buy links carry sharecode (no 403 legacy urls)", len(xhs_urls) >= 10 and not demo_old and not buy_old, f"total={len(xhs_urls)} demo_old={demo_old[:2]} buy_old={buy_old[:2]}")

    # AI 营日报：午报 12:05 已暂停，实际每天 2 更（早 07:00 / 晚 19:05），页面口径不能再说每天 3 次
    stale_cadence = ["12:00 / 19:00", "12:05", "每日 3 次", "每天 3 次", "3× / DAY", "3 次 / 天", "三次同步", "每天三次"]
    cadence_pages = {fn: (ROOT / fn).read_text(encoding="utf-8") for fn in ["aiy.html", "index.html", "friday-room.html", "intro.html"]}
    stale_hits = {fn: [x for x in stale_cadence if x in t] for fn, t in cadence_pages.items()}
    check("static: AI营 cadence says 2/day 07:00 / 19:05 (no stale 3/day claims)",
          all(not v for v in stale_hits.values())
          and "每天 07:00 / 19:05 自动更新" in cadence_pages["aiy.html"]
          and "每天 07:00 / 19:05 自动更新" in cadence_pages["index.html"]
          and "2 次 / 天" in cadence_pages["friday-room.html"]
          and "每天 07:00 / 19:05" in cadence_pages["intro.html"],
          str(stale_hits))
    check("static: homepage daily strip shows precise relative time (昨天/今日 HH:MM, no coarse '天前')",
          "天前" not in cadence_pages["index.html"]
          and "'昨天 ' + hm + ' 更新'" in cadence_pages["index.html"]
          and "'今日 ' + hm + ' 更新'" in cadence_pages["index.html"])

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
    check("static: all local links resolve", len(local_hrefs) >= 10 and not missing, f"{local_hrefs} missing={missing}")
    check("static: all in-page anchors exist", not missing_anchors and "#contact" in hrefs and {"work", "process", "contact", "faq"} <= ids, str(missing_anchors))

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
        check("desktop: fast first paint (DCL < 800ms) and light transfer", perf["dcl"] < 800 and res_total < 40_000, f"{perf} res_total={res_total}")
        check("desktop: no horizontal overflow", p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
        hgt = p.evaluate("document.documentElement.scrollHeight")
        check("desktop: one-pager height (< 2600px)", hgt < 2600, str(hgt))
        st = p.evaluate("(()=>{var t=document.querySelector('.mj-stat').getBoundingClientRect();var b=document.querySelector('.mj-stat b');return {l:Math.round(t.left),r:Math.round(t.right),top:Math.round(t.top),b:Math.round(t.bottom),vw:innerWidth,vh:innerHeight,fs:parseFloat(getComputedStyle(b).fontSize),txt:document.querySelector('.mj-stat').innerText.replace(/\\s+/g,' ').trim()}})()")
        check("desktop: 548.2 万 stat visible in hero", st["r"] <= st["vw"] and st["l"] >= 0 and st["b"] < st["vh"] and st["txt"].startswith("548.2万"), str(st)[:240])
        check("desktop: number bold but not billboard-sized (56–96px)", 56 <= st["fs"] <= 96, str(st["fs"]))
        check("desktop: hero stays sparse (no hero button inside copy)", p.locator(".mj-hero .btn").count() == 0)
        check("desktop: 6 rows visible with name + one-liner", p.locator(".mj-what li").count() == 6 and p.locator(".mj-what li b").first.inner_text() == "品牌定制漫剧" and "卖点" in p.locator(".mj-what li span").first.inner_text())
        check("desktop: rows are one line each (no wrap in description)", p.evaluate("(()=>{var a=document.querySelectorAll('.mj-what li span');return Array.from(a).every(function(e){return e.getBoundingClientRect().height < 34})})()"))

        # top nav contact anchor
        p.click('.top .cta[href="#contact"]')
        p.wait_for_timeout(800)
        inview = p.evaluate("(()=>{var r=document.querySelector('#contact').getBoundingClientRect();return r.top>=-5 && r.top<innerHeight*0.6})()")
        check("desktop: 联系方式 anchor scrolls to contact", bool(inview))

        # copy wechat 1
        p.click('.mj-copy[data-copy="R26184352Y"]')
        p.wait_for_timeout(220)
        tshow = p.evaluate("document.querySelector('#mjToast').classList.contains('show')")
        ttxt = p.inner_text("#mjToast")
        clip = p.evaluate("navigator.clipboard.readText()")
        check("wechat: copy button copies ID + toast", tshow and "R26184352Y" in ttxt and clip.strip() == "R26184352Y", f"{ttxt} / {clip}")
        # copy wechat 2
        p.click('.mj-copy[data-copy="Yshim16506"]')
        p.wait_for_timeout(220)
        clip2 = p.evaluate("navigator.clipboard.readText()")
        check("wechat: second ID copies too", clip2.strip() == "Yshim16506" and "Yshim16506" in p.inner_text("#mjToast"), clip2)
        btntxt = p.locator('.mj-copy[data-copy="Yshim16506"]').inner_text()
        check("wechat: copy button flashes 已复制", "已复制" in btntxt, btntxt)

        # FAQ
        d0 = p.locator(".mj-faq details").first
        d0.locator("summary").scroll_into_view_if_needed()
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
        check("home → manju: navigates to topic page", p.url.endswith("/manju.html") and "548.2" in p.inner_text(".mj-stat"), p.url)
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
            check("friday-room → manju: navigates", p.url.endswith("/manju.html") and p.locator(".mj-stat").inner_text().replace(" ", "").startswith("548.2"))
        check("friday-room → manju: no errors", len(errs) == 0, errs[:3])
        ctx.close()

        # ---------------- mobile widths ----------------
        for w, h in [(320, 640), (360, 740), (375, 812), (390, 844), (430, 932)]:
            ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=2, permissions=["clipboard-read", "clipboard-write"])
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "manju.html", wait_until="load")
            p.wait_for_timeout(300)
            m = p.evaluate("""(()=>{
              var vw=innerWidth, de=document.documentElement;
              var st=document.querySelector('.mj-stat').getBoundingClientRect();
              var over=[];
              document.querySelectorAll('body *').forEach(function(el){var r=el.getBoundingClientRect(); if(r.width>0 && (r.right>vw+1.5 || r.left<-1.5) && getComputedStyle(el).position!=='fixed'){ over.push(el.tagName+'.'+(el.className||'').toString().slice(0,24)+':'+Math.round(r.left)+'-'+Math.round(r.right)); }});
              var cols=getComputedStyle(document.querySelector('.mj-what li')).gridTemplateColumns.split(' ').length;
              var cps=getComputedStyle(document.querySelector('.mj-copy')).paddingTop;
              var cpb=document.querySelector('.mj-copy').getBoundingClientRect();
              return {sw:de.scrollWidth,vw:vw,over:over.slice(0,5),sR:Math.round(st.right),sL:Math.round(st.left),cols:cols,cp:parseFloat(cps),cpH:Math.round(cpb.height)}
            })()""")
            ok = m["sw"] <= m["vw"] + 1 and m["sR"] <= m["vw"] + 1 and m["sL"] >= -1 and not m["over"] and m["cols"] == 1 and m["cp"] >= 8 and m["cpH"] >= 32
            check(f"mobile {w}: no overflow, single-column rows, comfortable copy button", ok, str(m))
            check(f"mobile {w}: no errors", len(errs) == 0, errs[:2])
            if w == 390:
                p.evaluate("document.querySelector('#contact').scrollIntoView()")
                p.wait_for_timeout(200)
                p.locator('.mj-copy[data-copy="R26184352Y"]').tap()
                p.wait_for_timeout(300)
                check("mobile 390: tap copy works + toast shows", "R26184352Y" in p.inner_text("#mjToast") and p.evaluate("document.querySelector('#mjToast').classList.contains('show')"), p.inner_text("#mjToast"))
                check("mobile 390: no errors after tap", len(errs) == 0, errs[:2])
            ctx.close()

        # ---------------- tablet / desktop widths ----------------
        for w, h in [(768, 1024), (1024, 768)]:
            ctx = b.new_context(viewport={"width": w, "height": h})
            p = ctx.new_page()
            errs = attach_errs(p)
            p.goto(BASE + "manju.html", wait_until="load")
            p.wait_for_timeout(250)
            t = p.evaluate("({sw:document.documentElement.scrollWidth,vw:innerWidth,h:document.documentElement.scrollHeight})")
            check(f"viewport {w}: no overflow, page compact (< 2700px)", t["sw"] <= t["vw"] + 1 and t["h"] < 2700, str(t))
            check(f"viewport {w}: no errors", len(errs) == 0, errs[:2])
            ctx.close()

        # ---------------- reduced motion ----------------
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "manju.html", wait_until="load")
        p.wait_for_timeout(300)
        rm = p.evaluate("(()=>{var c=document.querySelector('.mj-faq summary');var b=getComputedStyle(c,'::after');return {sw:document.documentElement.scrollWidth<=innerWidth+1,td:b.transitionDuration}})()")
        check("reduced-motion: loads clean, no overflow", rm["sw"] and len(errs) == 0, f"{rm} {errs[:2]}")
        ctx.close()

        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.10 AI 漫剧专题页（去装版：一页纸、平白话）",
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
