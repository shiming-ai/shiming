#!/usr/bin/env python3
"""SHIMING V7.9b · 手机端合作抽屉贴合视口 & 底部悬浮 CTA 条回归。

背景：iOS 内置浏览器里 dvh 可能粘在键盘弹出时的高度，导致合作抽屉只占半屏、
下方露出一大片被模糊遮罩的页面（看起来像“坏掉”）。本套件锁定修复：
  - 静态：抽屉/灯箱不再用 dvh 定高，改为跟随 JS 实测的可视视口；底部条改为悬浮玻璃 dock
  - 手机：打开投资合作抽屉后，面板贴底、CTA 在视口内、无横向溢出
  - 自愈：人为把对话框高度改小并触发 resize，会重新贴合视口
  - 键盘：视口高度缩小时抽屉跟着缩、CTA 仍可见；恢复后回到全高
  - 关闭：内联尺寸被清空、面板消失
  - 灯箱：同样贴合视口并在关闭后清空
  - 多宽度：320 / 390 / 768 / 1440 底部条不裁切按钮、不溢出
  - 普通访客：仍然零后端请求

运行：BASE=http://127.0.0.1:8781/ python3 tests/test_site_v79b.py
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


GEO_JS = """(() => {
  var d = document.querySelector('#rmSheet'), pn = document.querySelector('#rmSheetPanel'),
      c = document.querySelector('.rm-sheet-cta'), a = c.querySelector('a'), tx = c.querySelector('.rsc-tx');
  var r = d.getBoundingClientRect(), q = pn.getBoundingClientRect(), cr = c.getBoundingClientRect(),
      ar = a.getBoundingClientRect(), tr = tx.getBoundingClientRect();
  return {vh: innerHeight, dh: Math.round(r.height), dhTop: Math.round(r.top),
          ptop: Math.round(q.top), pbot: Math.round(q.bottom),
          dockTop: Math.round(cr.top), dockBot: Math.round(cr.bottom),
          dockL: Math.round(cr.left), dockR: Math.round(cr.right),
          dockRadius: getComputedStyle(c).borderRadius,
          btnR: Math.round(ar.right), btnClipped: ar.right > cr.right - 1 || ar.left < cr.left - 1,
          txWrap: tx.scrollHeight <= tx.clientHeight + 2,
          sw: document.documentElement.scrollWidth, iw: innerWidth};
})()"""


def main() -> int:
    html = (ROOT / "friday-room.html").read_text(encoding="utf-8")
    sheet_css = html.split("dialog.rm-sheet{", 1)[1][:900]
    panel_css = html.split(".rm-sheet-panel{", 1)[1][:700]
    check("static: sheet dialog no longer sized by dvh", "100dvh" not in sheet_css and "height:100%" in sheet_css)
    check("static: sheet panel sizes in % of dialog", "height:94%" in panel_css and "94dvh" not in panel_css)
    check("static: lightbox dialog no longer sized by dvh",
          "100dvh" not in html.split("dialog.rm-lb{", 1)[1][:400])
    check("static: viewport fitter present and hooked",
          "function v77FitDlg(" in html and "visualViewport" in html and "v77FitDlg(dlg);" in html
          and "V77.fitOpen=v77FitOpen" in html and "v77FitReset(dlg);" in html)
    dock_css = html.split(".rm-sheet-cta{", 1)[1][:600]
    check("static: cta restyled as floating glass dock",
          "border-radius:20px" in dock_css and "margin:0 10px" in dock_css and "linear-gradient(180deg" in dock_css)
    check("static: bottom fade under dock", ".rm-sheet-panel::after{" in html)

    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        # ---------- mobile 390 x 844 ----------
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        reqs: list[str] = []
        ctx.route("**/*", lambda route: (reqs.append(route.request.url), route.continue_()))
        p = ctx.new_page()
        errs: list[str] = []
        p.on("console", lambda m: errs.append("console: " + m.text[:120]) if m.type == "error" else None)
        p.on("pageerror", lambda e: errs.append("pageerror: " + str(e)[:160]))
        p.goto(BASE + "friday-room.html#/invest", wait_until="domcontentloaded")
        p.wait_for_timeout(1400)

        g = p.evaluate(GEO_JS)
        check("m390: dialog fills visible viewport", g["dh"] == g["vh"] and g["dhTop"] == 0, g)
        check("m390: panel is glued to the bottom (no blurred gap)", abs(g["pbot"] - g["vh"]) <= 1 and g["ptop"] >= g["vh"] * 0.04, g)
        check("m390: dock sits inside viewport with bottom margin", g["vh"] - g["dockBot"] >= 8 and g["vh"] - g["dockBot"] <= 16, g)
        check("m390: dock is floating & rounded", g["dockRadius"] == "20px" and g["dockL"] >= 8 and g["iw"] - g["dockR"] >= 8, g)
        check("m390: button not clipped, text wraps inside", (not g["btnClipped"]) and g["txWrap"], g)
        check("m390: no horizontal overflow", g["sw"] == g["iw"], g)
        cta_txt = p.inner_text(".rm-sheet-cta")
        check("m390: cta copy kept", "不强制填资料" in cta_txt and "与时铭聊聊投资合作" in cta_txt, cta_txt)

        # self-heal after a stuck dvh height
        p.evaluate("document.querySelector('#rmSheet').style.height='380px'")
        p.wait_for_timeout(80)
        stuck = p.evaluate("Math.round(document.querySelector('#rmSheet').getBoundingClientRect().height)")
        p.evaluate("window.dispatchEvent(new Event('resize'))")
        p.wait_for_timeout(160)
        healed = p.evaluate(GEO_JS)
        check("m390: stuck dialog height self-heals on resize", stuck == 380 and healed["dh"] == 844 and abs(healed["pbot"] - 844) <= 1,
              {"stuck": stuck, "healed": healed})

        # keyboard-like viewport shrink
        p.set_viewport_size({"width": 390, "height": 520})
        p.wait_for_timeout(260)
        k = p.evaluate(GEO_JS)
        check("m390: sheet follows shrunk viewport (keyboard)", k["dh"] == 520 and abs(k["pbot"] - 520) <= 1 and k["dockBot"] <= 520 and not k["btnClipped"], k)
        p.set_viewport_size({"width": 390, "height": 844})
        p.wait_for_timeout(260)
        r = p.evaluate(GEO_JS)
        check("m390: sheet restores after keyboard closes", r["dh"] == 844 and abs(r["pbot"] - 844) <= 1, r)

        # scroll to the verdict block & make sure nothing overlaps the dock
        p.evaluate("document.querySelector('#rmSheetBody').scrollTop = 1200")
        p.wait_for_timeout(300)
        ok_scroll = p.evaluate("(() => { var c = document.querySelector('.rm-sheet-cta').getBoundingClientRect(); var q = document.querySelector('#rmSheetPanel').getBoundingClientRect(); return Math.abs(c.bottom - (q.bottom - 10)) <= 1 && document.querySelector('#rmSheetBody').scrollTop > 100; })()")
        check("m390: dock stays pinned while body scrolls", ok_scroll)

        # close sheet -> inline fit styles cleared
        p.evaluate("location.hash='#/home'")
        p.wait_for_timeout(900)
        closed = p.evaluate("(() => { var d = document.querySelector('#rmSheet'); return {open: d.open, style: d.getAttribute('style') || '', body: document.querySelector('#rmSheetBody').innerHTML.length}; })()")
        check("m390: closing clears fit styles & body", closed["open"] is False and closed["style"] == "" and closed["body"] == 0, closed)

        # lightbox also fits viewport & resets
        p.evaluate("document.querySelector('[data-zoom-src]').click()")
        p.wait_for_timeout(450)
        lb = p.evaluate("(() => { var d = document.querySelector('#rmLb'); var q = d.getBoundingClientRect(); return {open: d.open, h: Math.round(q.height), vh: innerHeight}; })()")
        check("m390: lightbox fits visible viewport", lb["open"] and lb["h"] == lb["vh"], lb)
        p.evaluate("document.querySelector('#rmLb').click()")
        p.wait_for_timeout(450)
        lb2 = p.evaluate("(() => { var d = document.querySelector('#rmLb'); return {open: d.open, style: d.getAttribute('style') || ''}; })()")
        check("m390: lightbox close resets fit styles", (not lb2["open"]) and lb2["style"] == "", lb2)

        # ordinary visitor: no backend requests (config points to 8791 only when local && !predefined -> block by aborting)
        p.evaluate("location.hash='#/agency'")
        p.wait_for_timeout(1200)
        g2 = p.evaluate(GEO_JS)
        check("m390: agency sheet also glued to bottom", g2["dh"] == 844 and abs(g2["pbot"] - 844) <= 1, g2)
        back_reqs = [u for u in reqs if "8791" in u or "a20074ec3c273fc10" in u]
        check("m390: no unintended backend calls from home/sheet browsing", len(back_reqs) == 0, back_reqs[:3])
        check("m390: no page errors", len([e for e in errs if e.startswith("pageerror")]) == 0, errs[:3])
        ctx.close()

        # ---------- widths ----------
        for w, h, route, mobile in [(320, 568, "invest", True), (768, 1024, "biz", False), (1440, 900, "invest", False)]:
            ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
            p = ctx.new_page()
            e2: list[str] = []
            p.on("pageerror", lambda e: e2.append(str(e)[:120]))
            p.goto(BASE + "friday-room.html#/" + route, wait_until="domcontentloaded")
            p.wait_for_timeout(1300)
            g3 = p.evaluate(GEO_JS)
            glued = abs(g3["pbot"] - g3["vh"]) <= 1 or (not mobile and 0 < g3["vh"] - g3["pbot"] <= g3["vh"] * 0.06)
            check(f"w{w}: dock fits, no clipping/overflow",
                  g3["sw"] == g3["iw"] and (not g3["btnClipped"]) and g3["txWrap"]
                  and g3["dockBot"] <= g3["vh"] and g3["dockL"] >= 6
                  and glued and len(e2) == 0,
                  g3)
            if not mobile:
                check(f"w{w}: desktop sheet capped & inset from bottom",
                      g3["dh"] == g3["vh"] and g3["ptop"] >= 0 and g3["pbot"] <= g3["vh"]
                      and (g3["dockR"] - g3["dockL"]) <= 802, g3)
            ctx.close()

        # ---------- home -> hash navigation -> sheet: fit listeners must survive cleanup ----------
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        p = ctx.new_page()
        e3: list[str] = []
        p.on("pageerror", lambda e: e3.append(str(e)[:140]))
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded")
        p.wait_for_timeout(1400)
        p.evaluate("location.hash='#/invest'")
        p.wait_for_timeout(1400)
        p.evaluate("document.querySelector('#rmSheet').style.height='380px'")
        p.wait_for_timeout(80)
        p.evaluate("window.dispatchEvent(new Event('resize'))")
        p.wait_for_timeout(220)
        hh = p.evaluate("Math.round(document.querySelector('#rmSheet').getBoundingClientRect().height)")
        check("hash-nav: fit self-heals after entering sheet from home", hh == 844, {"height": hh, "errs": e3[:2]})
        p.evaluate("location.hash='#/home'")
        p.wait_for_timeout(900)
        p.evaluate("location.hash='#/biz'")
        p.wait_for_timeout(1300)
        g4 = p.evaluate(GEO_JS)
        check("hash-nav: second sheet still glued to bottom", g4["dh"] == 844 and abs(g4["pbot"] - 844) <= 1 and g4["sw"] == 390 and len(e3) == 0, g4)
        ctx.close()

        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.9b sheet viewport fit + floating CTA dock",
        "generated_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S %z"),
        "base": BASE,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v79b-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
