#!/usr/bin/env python3
"""SHIMING V7.9a · 会客厅氛围层（机会星图 / 一盏灯 / 微视差）回归。

覆盖：
  - 静态：氛围层仅装饰（canvas 不拦指针、无新增外链）；顶栏仍只有 2 个链接，灯是 button
  - 桌面：星图画布绘制并持续变化；Hero 指针微视差；普通访客零后端请求
  - 一盏灯：点击切换暖光模式、提示文案、持久化（刷新后保持）、再点恢复；键盘 L 切换
  - 暖光样式：标题与页面变量切换到暖色，恢复正常
  - 手机：顶栏不溢出、可点灯、说明角标隐藏
  - 减少动态：只画静态一帧（不持续动画）、切灯仍安全重绘
  - 子页面：灯按钮隐藏、页面无报错

运行：BASE=http://127.0.0.1:8781/ python3 tests/test_site_v79a.py
"""
from __future__ import annotations

import json
import os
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


def attach_errs(page, bucket="errs"):
    errs: list[str] = []

    def on_console(m):
        if m.type == "error":
            errs.append("console: " + m.text[:140])

    def on_page(e):
        errs.append("pageerror: " + str(e)[:160])

    page.on("console", on_console)
    page.on("pageerror", on_page)
    return errs


def main() -> int:
    html = (ROOT / "friday-room.html").read_text(encoding="utf-8")
    check("static: atmosphere layer present", 'id="v79a-atmos"' in html and 'id="rmSky"' in html and 'id="rmLamp"' in html and 'id="rmGlow"' in html)
    check("static: canvas is decorative", 'class="rm-sky" id="rmSky" aria-hidden="true"' in html and ".rm-sky{" in html and "pointer-events:none" in html.split(".rm-sky{", 1)[1][:220])
    check("static: lamp is button not link", 'id="rmLamp" type="button"' in html and 'aria-pressed="false"' in html and 'id="rmLamp" href' not in html)
    check("static: warm mode tokens scoped to data-room", 'html[data-room="dim"]' in html and "fp_room_light" in html)
    check("static: reduced motion handled", "@media(prefers-reduced-motion:reduce)" in html.split('id="v79a-atmos"', 1)[1][:9000])

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        # ---------------- desktop ----------------
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        p = ctx.new_page()
        errs = attach_errs(p)
        api_reqs: list[str] = []
        p.on("request", lambda r: api_reqs.append(r.url) if "8791" in r.url else None)
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
        p.wait_for_timeout(1700)
        check("desktop: no errors on load", len(errs) == 0, errs[:2])
        check("desktop: ordinary visitor makes zero backend requests", len(api_reqs) == 0, api_reqs[:2])
        check("desktop: header links still 2 (lamp is button)", p.locator("#rmTop a").count() == 2 and p.locator("#rmLamp").is_visible())
        cv = p.evaluate(
            "(()=>{var c=document.querySelector('#rmSky'); if(!c) return null; var s=getComputedStyle(c); var r=c.getBoundingClientRect();"
            "return {w:c.width,h:c.height,pe:s.pointerEvents,z:s.zIndex,op:parseFloat(s.opacity),cw:Math.round(r.width),ch:Math.round(r.height)}})()"
        )
        check("desktop: canvas sized to hero + non-interactive", bool(cv) and cv["w"] > 600 and cv["h"] > 300 and cv["pe"] == "none" and cv["cw"] >= 1300, str(cv))
        check("desktop: canvas fades in", bool(cv) and cv["op"] > 0.9 and p.locator("#rmSky.on").count() == 1, str(cv))
        p.wait_for_timeout(700)
        d1 = p.evaluate("document.querySelector('#rmSky').toDataURL().length")
        p.wait_for_timeout(450)
        d2 = p.evaluate("document.querySelector('#rmSky').toDataURL().length")
        check("desktop: constellation drawn and animating", d1 > 2000 and d2 > 2000 and d1 != d2, f"{d1} -> {d2}")
        z = p.evaluate("(()=>{var h=document.querySelector('#v77Home .rm-hero-in'); return getComputedStyle(h).zIndex})()")
        check("desktop: content sits above canvas", str(z) == "2", str(z))

        # hero pointer parallax
        p.mouse.move(420, 430)
        p.wait_for_timeout(650)
        t1 = p.evaluate("document.querySelector('#v77Home .rm-reel').style.transform")
        p.mouse.move(1300, 860)
        p.wait_for_timeout(900)
        t2 = p.evaluate("document.querySelector('#v77Home .rm-reel').style.transform")
        check("desktop: hero pointer parallax responds", "translate3d(" in t1 and t1 != "translate3d(0px, 0px, 0px)" and t1 != t2, f"{t1} -> {t2}")
        check("desktop: no errors after pointer moves", len(errs) == 0, errs[:2])

        # lamp on/off
        check("desktop: lamp default on-state", p.evaluate("document.documentElement.getAttribute('data-room')") is None and p.locator("#rmLamp").get_attribute("aria-pressed") == "false")
        p.click("#rmLamp")
        p.wait_for_timeout(950)
        st = p.evaluate("({room:document.documentElement.getAttribute('data-room'),st:localStorage.getItem('fp_room_light'),glow:parseFloat(getComputedStyle(document.querySelector('#rmGlow')).opacity),note:parseFloat(getComputedStyle(document.querySelector('#rmLampNote')).opacity)})")
        check("lamp: click turns room dim + persists", st["room"] == "dim" and st["st"] == "off" and p.locator("#rmLamp").get_attribute("aria-pressed") == "true", str(st))
        check("lamp: warm glow + caption visible", st["glow"] > 0.9 and st["note"] > 0.9, str(st))
        check("lamp: toast confirms", "灯关了" in p.inner_text("#toast"))
        bg_em = p.evaluate("getComputedStyle(document.querySelector('#v77Home .rm-h1 em')).backgroundImage")
        check("lamp: headline turns amber", "255, 189, 98" in bg_em or "255, 230, 184" in bg_em, bg_em[:120])
        p.mouse.move(700, 380)
        p.wait_for_timeout(250)
        gx = p.evaluate("getComputedStyle(document.querySelector('#rmGlow')).getPropertyValue('--gx').trim()")
        check("lamp: glow follows pointer", gx == "700px", gx)
        p.reload(wait_until="domcontentloaded")
        p.wait_for_timeout(900)
        check("lamp: preference survives reload", p.evaluate("document.documentElement.getAttribute('data-room')") == "dim" and p.locator("#rmLamp").get_attribute("aria-pressed") == "true")
        p.keyboard.press("l")
        p.wait_for_timeout(700)
        check("lamp: keyboard L toggles back", p.evaluate("document.documentElement.getAttribute('data-room')") is None and p.evaluate("localStorage.getItem('fp_room_light')") == "on" and "灯开了" in p.inner_text("#toast"))
        check("desktop: no errors after lamp toggles", len(errs) == 0, errs[:3])
        ctx.close()

        # ---------------- mobile ----------------
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
        p.wait_for_timeout(1600)
        top = p.evaluate("(()=>{var e=document.querySelector('.rm-topin'); var r=e.getBoundingClientRect(); var l=document.querySelector('#rmLamp').getBoundingClientRect(); return {sw:e.scrollWidth,cw:e.clientWidth,lw:Math.round(l.width),lh:Math.round(l.height),inside:l.right<=innerWidth+0.5&&l.left>=0,page:document.documentElement.scrollWidth<=innerWidth+1}})()")
        check("mobile: lamp fits header without overflow", top["sw"] <= top["cw"] + 1 and top["inside"] and top["page"] and top["lw"] >= 34, str(top))
        p.tap("#rmLamp")
        p.wait_for_timeout(900)
        check("mobile: tap toggles dim", p.evaluate("document.documentElement.getAttribute('data-room')") == "dim" and "灯关了" in p.inner_text("#toast"))
        check("mobile: caption hidden on small screens", p.evaluate("getComputedStyle(document.querySelector('#rmLampNote')).display") == "none")
        check("mobile: no errors", len(errs) == 0, errs[:2])
        ctx.close()

        # ---------------- reduced motion ----------------
        ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
        p.wait_for_timeout(1100)
        r1 = p.evaluate("document.querySelector('#rmSky').toDataURL().length")
        p.wait_for_timeout(500)
        r2 = p.evaluate("document.querySelector('#rmSky').toDataURL().length")
        check("reduced-motion: static frame drawn, no looping animation", r1 > 2000 and r1 == r2, f"{r1} vs {r2}")
        p.mouse.move(300, 300)
        p.wait_for_timeout(300)
        t = p.evaluate("document.querySelector('#v77Home .rm-reel').style.transform")
        check("reduced-motion: no parallax transform", (t or "") == "", t)
        p.click("#rmLamp")
        p.wait_for_timeout(500)
        r3 = p.evaluate("document.querySelector('#rmSky').toDataURL().length")
        check("reduced-motion: lamp switch safe + redraws palette", p.evaluate("document.documentElement.getAttribute('data-room')") == "dim" and r3 > 2000 and r3 != r1, f"{r1} -> {r3}")
        check("reduced-motion: no errors", len(errs) == 0, errs[:2])
        ctx.close()

        # ---------------- subpages ----------------
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        p = ctx.new_page()
        errs = attach_errs(p)
        p.goto(BASE + "friday-room.html#/contact", wait_until="domcontentloaded")
        p.wait_for_timeout(800)
        check("subpage: lamp hidden on non-home pages", p.locator("#rmLamp").is_hidden() and p.locator("#rmSky").count() == 0)
        p.evaluate("location.hash='#/home'")
        p.wait_for_timeout(1200)
        check("route: back home re-mounts canvas + lamp", p.locator("#rmSky").count() == 1 and p.locator("#rmLamp").is_visible())
        p.evaluate("location.hash='#/space'")
        p.wait_for_timeout(700)
        p.evaluate("location.hash='#/home'")
        p.wait_for_timeout(900)
        check("route: repeated home visits stable", p.locator("#rmSky").count() == 1 and len(errs) == 0, errs[:3])
        ctx.close()
        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.9a FRIDAY ROOM atmosphere layer",
        "generated_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S %z"),
        "base": BASE,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v79a-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
