#!/usr/bin/env python3
"""SHIMING V7.8 · FRIDAY PRIVATE 邀请后台接入回归（Playwright + 后端 API）。

覆盖：
  - 普通访客：不加载受邀 UI、不请求后端、不写受邀存储
  - 定向邀请链接 #i=fpi_…：校验 → 清理地址栏 → 隐私说明 → 受邀标识 → 浏览/复制/折叠事件
    → 20s 心跳 → 刷新保持 → 撤销后 20s 内退出并回公开会客厅
  - 无效/格式错误/弱网重试；桌面 1440、手机 390、reduced-motion 与 320–1920 无横向溢出
  - 后端鉴权：未登录 401、CORS 拒绝非白名单来源、/private 安全响应头、会话响应不含访问码
  - 静态：配置只含接口地址、公开页不含密钥/真实邀请令牌

运行：
  BASE=http://127.0.0.1:8780/ FP_BACKEND=http://127.0.0.1:8790 python3 tests/test_site_v78.py
  BASE=http://127.0.0.1:8780/ FP_PASS_FILE=/root/.friday-private/admin-pass.txt python3 tests/test_site_v78.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8769/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []

CFG_TEXT = (ROOT / "friday-private.config.js").read_text(encoding="utf-8")
M_API = re.search(r"api:\s*'([^']+)'", CFG_TEXT)
M_SC = re.search(r"sharecode:\s*'([^']+)'", CFG_TEXT)
PUB_API = (M_API.group(1) if M_API else "").rstrip("/")
PUB_SC = M_SC.group(1) if M_SC else ""

LOCAL = ("127.0.0.1" in BASE) or ("localhost" in BASE)
FP_BACKEND = os.environ.get("FP_BACKEND", "http://127.0.0.1:8790").rstrip("/")
API_BASE = FP_BACKEND if LOCAL else (os.environ.get("FP_BACKEND") or PUB_API)
SC = os.environ.get("FP_SHARECODE", "" if LOCAL else PUB_SC)

PASS_FILE = os.environ.get("FP_PASS_FILE", "/root/.friday-private/admin-pass.txt")
ADMIN_PASS = os.environ.get("FP_ADMIN_PASS", "")
if not ADMIN_PASS and Path(PASS_FILE).exists():
    ADMIN_PASS = Path(PASS_FILE).read_text(encoding="utf-8").strip()
HAS_ADMIN = bool(ADMIN_PASS and API_BASE)


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": detail})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + detail) if detail else ""))


def api(path: str) -> str:
    return API_BASE + path + (("?sharecode=" + SC) if SC else "")


def clean_errs(errs: list[str]) -> list[str]:
    out = []
    for e in errs:
        if "Failed to load resource" in e or "net::ERR" in e:
            continue
        out.append(e)
    return out


def add_cfg(ctx) -> None:
    if LOCAL:
        cfg = "window.FR_PRIVATE_CONFIG={api:%s,sharecode:%s};" % (json.dumps(FP_BACKEND), json.dumps(SC))
        ctx.add_init_script(cfg)


def admin_session() -> requests.Session:
    s = requests.Session()
    r = s.post(api("/api/admin/login"), json={"pass": ADMIN_PASS}, timeout=15)
    if r.status_code != 200:
        raise RuntimeError("admin login failed: %s %s" % (r.status_code, r.text[:120]))
    return s


def create_invite(s: requests.Session, label: str, kind: str = "investor", days: int = 1) -> dict:
    r = s.post(api("/api/admin/invites"), json={"label": label, "kind": kind, "days": days, "scope_l2": 0, "note": "v78 e2e"}, timeout=15)
    if r.status_code not in (200, 201):
        raise RuntimeError("create invite failed: %s %s" % (r.status_code, r.text[:120]))
    return r.json()["invite"]


def invite_stats(s: requests.Session, inv_id: str) -> dict:
    r = s.get(api("/api/admin/invites"), timeout=15)
    items = r.json().get("invites", [])
    for it in items:
        if it.get("id") == inv_id:
            return it
    return {}


def fake_tok() -> str:
    return "fpi_" + ("a" * 32)


def attach(p, errs: list[str]) -> None:
    p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    p.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))


def wait_note(p, timeout: int = 9000) -> bool:
    try:
        p.wait_for_function("(()=>{const d=document.querySelector('#rmInvNote');return d&&d.open===true})()", timeout=timeout)
        return True
    except Exception:
        return False


def wait_block(p, timeout: int = 9000) -> bool:
    try:
        p.wait_for_function("(()=>{const d=document.querySelector('#rmInvBlock');return d&&d.open===true})()", timeout=timeout)
        return True
    except Exception:
        return False


def main() -> int:
    # ---------- static checks ----------
    check("static: config has api + sharecode, no server secrets",
          bool(PUB_API and PUB_API.startswith("https://") and PUB_SC)
          and not any(k in CFG_TEXT for k in ("ADMIN_PASS_HASH", "SESSION_SECRET", "TOKEN_KEY", "fp_admin", "L1_CODE", "L2_CODE")))
    html = (ROOT / "friday-room.html").read_text(encoding="utf-8")
    check("static: no real invite token / server secrets in public html",
          not re.search(r"fpi_[A-Za-z0-9_-]{24,}", html)
          and not any(k in html for k in ("ADMIN_PASS_HASH", "SESSION_SECRET", "TOKEN_KEY", "fp_admin"))
          and 'src="friday-private.config.js"' in html
          and 'id="rmInvNote"' in html and 'id="rmInvBlock"' in html and 'id="rmInvPill"' in html)
    check("static: invite code uses sessionStorage only (no document.cookie in page)",
          "fp_v78_sid" in html and "sessionStorage" in html and "document.cookie" not in html)
    check("static: no L1/L2 code exchange in frontend",
          "l2_code" not in html and "L1_CODE" not in html and "L2_CODE" not in html)
    check("static: scope wording (no fake L2 unlock)",
          "暂未开放线上专属空间" not in html and "受邀访问已开启" in html and "定向邀请链接" in html)

    # ---------- backend security (no admin needed) ----------
    if API_BASE:
        try:
            r = requests.get(api("/api/admin/invites"), timeout=15)
            check("backend: admin API unauth -> 401", r.status_code == 401 and r.json().get("ok") is False, f"{r.status_code}")
        except Exception as e:  # noqa: BLE001
            check("backend: admin API unauth -> 401", False, str(e)[:120])
        try:
            r = requests.post(api("/api/invite/session"), json={"token": fake_tok(), "sid": "sidsecur1234", "dev": "d"},
                              headers={"Origin": "https://evil.example"}, timeout=15)
            acao = r.headers.get("access-control-allow-origin", "")
            check("backend: evil origin rejected", r.status_code == 403 and "evil.example" not in acao, f"{r.status_code} acao={acao}")
        except Exception as e:  # noqa: BLE001
            check("backend: evil origin rejected", False, str(e)[:120])
        try:
            r = requests.post(api("/api/invite/session"), json={"token": fake_tok(), "sid": "sidsecur1234", "dev": "d"}, timeout=15)
            check("backend: invalid token rejected 403 invalid", r.status_code == 403 and r.json().get("code") == "invalid", f"{r.status_code} {r.text[:80]}")
        except Exception as e:  # noqa: BLE001
            check("backend: invalid token rejected 403 invalid", False, str(e)[:120])
        try:
            r = requests.get(API_BASE + "/private" + (("?sharecode=" + SC) if SC else ""), timeout=15)
            csp = r.headers.get("content-security-policy", "")
            check("backend: /private security headers", r.status_code == 200 and "frame-ancestors 'none'" in csp
                  and r.headers.get("x-frame-options", "").upper() == "DENY" and "no-store" in r.headers.get("cache-control", ""))
        except Exception as e:  # noqa: BLE001
            check("backend: /private security headers", False, str(e)[:120])
        if LOCAL and HAS_ADMIN:
            r = requests.post(api("/api/admin/login"), json={"pass": "definitely-wrong-pass"}, timeout=15)
            check("backend: wrong admin pass rejected 401", r.status_code == 401 and r.json().get("code") == "bad_pass")
    else:
        check("backend: configured api present", False, "friday-private.config.js missing api")

    s = admin_session() if HAS_ADMIN else None

    if HAS_ADMIN:
        inv = create_invite(s, "v78-api-check")
        tok = inv["link"].split("#i=")[1]
        check("backend: invite link points to production room url",
              inv["link"].startswith("https://shiming-ai.github.io/shiming/friday-room.html#i=fpi_") and tok.startswith("fpi_"))
        r = requests.post(api("/api/invite/session"), json={"token": tok, "sid": "sidapicheck123", "dev": "d"}, timeout=15)
        j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        check("backend: session response has no L1/L2 codes", r.status_code == 200 and j.get("ok") is True and j.get("invited") is True and "code" not in j and "l2_code" not in j, str(j))
        s.post(api(f"/api/admin/invites/{inv['id']}/revoke"), json={}, timeout=15)

    passed = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=True)

        # ---------- 1) 普通访客（390 手机） ----------
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, device_scale_factor=2, has_touch=True)
        add_cfg(ctx)
        p = ctx.new_page(); p.set_default_timeout(9000)
        errs: list[str] = []; attach(p, errs)
        api_hits: list[str] = []
        p.on("request", lambda r: api_hits.append(r.url) if ("/api/invite/" in r.url or "/api/admin/" in r.url) else None)
        p.goto(BASE + "friday-room.html", wait_until="domcontentloaded"); p.wait_for_timeout(1700)
        body_txt = p.inner_text("body")
        check("normal: no invite pill / body class / dialog", p.locator("#rmInvPill").is_hidden() and not p.evaluate("document.body.classList.contains('has-invite')")
              and not p.evaluate("document.querySelector('#rmInvNote').open||document.querySelector('#rmInvBlock').open"))
        check("normal: zero backend requests + no invite storage", len(api_hits) == 0 and p.evaluate("[...Object.keys(sessionStorage)].filter(k=>k.indexOf('fp_v78')===0).length") == 0, str(api_hits[:2]))
        check("normal: FRIDAY PRIVATE copy not visible to public visitor", "FRIDAY PRIVATE" not in body_txt and "受邀访问" not in body_txt)
        check("normal: page core intact", p.locator("#v77Home").count() == 1 and p.locator("#rmDeck .rm-card").count() == 3 and len(clean_errs(errs)) == 0, str(errs[:2]))
        p.close(); ctx.close()

        # ---------- 2) 手机 390 完整受邀流程 ----------
        if HAS_ADMIN:
            inv = create_invite(s, "v78-mobile-flow", kind="investor", days=2)
            inv_id = inv["id"]; tok = inv["link"].split("#i=")[1]
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, device_scale_factor=2, has_touch=True)
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000)
            errs = []; attach(p, errs)
            p.goto(BASE + "friday-room.html#i=" + tok, wait_until="domcontentloaded")
            note_ok = wait_note(p, 10000)
            p.wait_for_timeout(350)
            check("invite: privacy note opens on valid #i= link", note_ok and "这是时铭发出的一条邀请" in p.locator("#rmInvNoteT").inner_text())
            check("invite: token stripped from address bar", "#i=" not in p.url and p.url.endswith("#/home"), p.url)
            note_txt = p.locator("#rmInvNote").inner_text()
            check("invite: privacy notice copy complete", all(k in note_txt for k in ("仅记录", "不采集", "当前标签页会话", "不强制填写问卷", "不会公开展示")) and p.locator("#rmInvChips button").count() == 4)
            check("invite: sessionStorage only + no admin cookie",
                  p.evaluate("!!sessionStorage.getItem('fp_v78_inv') && !!sessionStorage.getItem('fp_v78_sid') && sessionStorage.getItem('fp_v78_entered')==='1'")
                  and not any("fp_admin" in c.get("name", "") for c in ctx.cookies()), str([c.get("name") for c in ctx.cookies()]))
            p.screenshot(path="/tmp/gh/v78/shots/v78_test_note_mobile.png")
            p.locator("#rmInvNoteGo").click(); p.wait_for_timeout(550)
            check("invite: start button closes note + pill visible", not p.evaluate("document.querySelector('#rmInvNote').open")
                  and p.locator("#rmInvPill").is_visible() and "受邀访问" in p.locator("#rmInvPill").inner_text())
            p.locator("#rmInvPill").click(); p.wait_for_timeout(500)
            check("invite: pill reopens privacy / intent dialog", p.evaluate("document.querySelector('#rmInvNote').open") and p.locator("#rmInvChips button").first.is_visible())
            p.locator("#rmInvNoteX").click(); p.wait_for_timeout(550)
            check("invite: close button closes dialog", not p.evaluate("document.querySelector('#rmInvNote').open"))
            p.locator("#rmInvPill").click(); p.wait_for_timeout(500)
            p.locator('[data-inv-topic="官方代理"]').click(); p.wait_for_timeout(1000)
            st = invite_stats(s, inv_id)
            check("invite: session + enter + page recorded", st.get("opens", 0) >= 1 and st.get("visits", 0) >= 1 and st.get("enters", 0) >= 1 and "home" in st.get("pages", []), str({k: st.get(k) for k in ("opens", "visits", "enters", "pages")}))
            check("invite: topic chip submits intent", len(st.get("intents", [])) == 1 and "官方代理" in st["intents"][0].get("topics", []) and not p.evaluate("document.querySelector('#rmInvNote').open"), str(st.get("intents", []))[:60])
            # act: open agency sheet + copy
            p.evaluate("location.hash='#/agency'"); p.wait_for_timeout(1100)
            ok_sheet = p.evaluate("document.querySelector('#rmSheet').open && document.querySelector('#rmSheetPanel').classList.contains('theme-agency')")
            p.locator(".rm-sheet [data-copy]").first.click(); p.wait_for_timeout(650)
            st = invite_stats(s, inv_id)
            check("invite: page/agency + copy tracked", ok_sheet and "agency" in st.get("pages", []) and "wechat" in st.get("copies", []) and st.get("flags", {}).get("copy") is True, str({k: st.get(k) for k in ("pages", "copies")}))
            p.locator(".rm-sheet-close").click(); p.wait_for_timeout(800)
            p.evaluate("location.hash='#/coop'"); p.wait_for_timeout(1100)
            fold = p.locator("#view details.fold").first
            if fold.count():
                fold.locator("summary").click(); p.wait_for_timeout(700)
                st = invite_stats(s, inv_id)
                check("invite: opening fold tracked as calc", len(st.get("calcs", [])) >= 1, str(st.get("calcs", []))[:80])
            else:
                check("invite: opening fold tracked as calc", False, "no details.fold on #/coop")
            # dwell heartbeat (20s interval)
            t0 = time.time()
            got_dwell = False
            while time.time() - t0 < 27:
                time.sleep(1.2)
                st = invite_stats(s, inv_id)
                if st.get("dwell", 0) >= 20:
                    got_dwell = True
                    break
            check("invite: 20s heartbeat accumulates dwell time", got_dwell, f"dwell={st.get('dwell')}")
            # reload keeps invite without re-showing note
            p.reload(wait_until="domcontentloaded"); p.wait_for_timeout(1900)
            st = invite_stats(s, inv_id)
            check("invite: reload restores invite from sessionStorage, note stays dismissed",
                  not p.evaluate("document.querySelector('#rmInvNote').open") and p.locator("#rmInvPill").is_visible() and st.get("opens", 0) >= 2 and st.get("enters", 0) == 1,
                  str({k: st.get(k) for k in ("opens", "enters")}))
            # revoke -> kicked within heartbeat window (<= ~20s + slack)
            s.post(api(f"/api/admin/invites/{inv_id}/revoke"), json={}, timeout=15)
            blocked = wait_block(p, 26000)
            p.wait_for_timeout(400)
            bt = p.locator("#rmInvBlockT").inner_text() if blocked else ""
            check("invite: revoked link exits within heartbeat window", blocked and "已被撤销" in bt, bt)
            check("invite: revoked state cleared (pill hidden / storage cleared / public usable)",
                  p.locator("#rmInvPill").is_hidden() and not p.evaluate("document.body.classList.contains('has-invite')")
                  and p.evaluate("!sessionStorage.getItem('fp_v78_inv')") and p.locator("#rmInvBlockGo").is_visible())
            p.locator("#rmInvBlockGo").click(); p.wait_for_timeout(500)
            check("invite: continue browsing closes block; page usable without errors",
                  not p.evaluate("document.querySelector('#rmInvBlock').open") and p.locator("#view").inner_text().strip() != "" and len(clean_errs(errs)) == 0, str(clean_errs(errs)[:2]))
            p.close(); ctx.close()

            # ---------- 3) 无效 / 格式错误 / 弱网重试 ----------
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, device_scale_factor=2, has_touch=True)
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000); errs = []; attach(p, errs)
            p.goto(BASE + "friday-room.html#i=" + fake_tok(), wait_until="domcontentloaded")
            ok_inv = wait_block(p, 9000); p.wait_for_timeout(300)
            check("invalid token: block dialog explains + no pill", ok_inv and "邀请链接无效" in p.locator("#rmInvBlockT").inner_text()
                  and p.locator("#rmInvPill").is_hidden() and "#i=" not in p.url and p.locator("#rmInvBlockRetry").is_hidden())
            p.locator("#rmInvBlockGo").click(); p.wait_for_timeout(450)
            check("invalid token: dismiss returns to public room", not p.evaluate("document.querySelector('#rmInvBlock').open") and p.locator("#view").inner_text().strip() != "")
            p.goto(BASE + "friday-room.html#i=not-a-token", wait_until="domcontentloaded")
            ok_bad = wait_block(p, 9000)
            check("malformed #i=: block dialog invalid format", ok_bad and "邀请链接无效" in p.locator("#rmInvBlockT").inner_text())
            p.close(); ctx.close()

            inv2 = create_invite(s, "v78-network-retry", kind="partner", days=1)
            tok2 = inv2["link"].split("#i=")[1]
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, device_scale_factor=2, has_touch=True)
            add_cfg(ctx)
            router = {"on": True}
            ctx.route("**/api/invite/session*", lambda route: route.abort() if router["on"] else route.continue_())
            p = ctx.new_page(); p.set_default_timeout(9000); errs = []; attach(p, errs)
            p.goto(BASE + "friday-room.html#i=" + tok2, wait_until="domcontentloaded")
            ok_net = wait_block(p, 12000)
            check("weak network: retry dialog with retry + continue", ok_net and "暂时无法验证邀请" in p.locator("#rmInvBlockT").inner_text() and p.locator("#rmInvBlockRetry").is_visible())
            router["on"] = False
            p.locator("#rmInvBlockRetry").click()
            ok_after = wait_note(p, 9000)
            check("weak network: retry succeeds and shows privacy notice", ok_after and p.locator("#rmInvPill").is_visible())
            p.close(); ctx.close()
            s.post(api(f"/api/admin/invites/{inv2['id']}/revoke"), json={}, timeout=15)

            # ---------- 4) 桌面 1440 + reduced motion + 多视口 ----------
            inv3 = create_invite(s, "v78-viewports", kind="channel", days=3)
            tok3 = inv3["link"].split("#i=")[1]
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000); errs = []; attach(p, errs)
            p.goto(BASE + "friday-room.html#i=" + tok3, wait_until="domcontentloaded")
            desk_note = wait_note(p, 10000); p.wait_for_timeout(350)
            bb = p.locator("#rmInvNote .rm-invcard").bounding_box() or {}
            check("desktop 1440: note centered within viewport, no overflow",
                  desk_note and 0 <= bb.get("x", -1) and bb.get("x", 9999) + bb.get("width", 0) <= 1441 and bb.get("y", -1) >= 0
                  and bb.get("y", 9999) + bb.get("height", 0) <= 901 and p.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1"))
            p.screenshot(path="/tmp/gh/v78/shots/v78_test_note_desktop.png")
            p.locator("#rmInvNoteGo").click(); p.wait_for_timeout(500)
            pillbb = p.locator("#rmInvPill").bounding_box() or {}
            check("desktop 1440: invite pill in viewport + layout intact",
                  p.locator("#rmInvPill").is_visible() and pillbb.get("x", -1) >= 0 and pillbb.get("x", 0) + pillbb.get("width", 0) <= 1441
                  and p.locator("#rmDeck .rm-card").count() == 3 and len(clean_errs(errs)) == 0)
            p.close(); ctx.close()

            for w, h, mobile in [(320, 720, True), (375, 812, True), (390, 844, True), (430, 932, True), (768, 1024, False), (1024, 768, False), (1440, 900, False), (1920, 1080, False)]:
                ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, device_scale_factor=2 if mobile else 1)
                add_cfg(ctx)
                p = ctx.new_page(); p.set_default_timeout(9000)
                req_errs: list[str] = []; attach(p, req_errs)
                try:
                    p.goto(BASE + "friday-room.html#i=" + tok3, wait_until="domcontentloaded")
                    okn = wait_note(p, 10000); p.wait_for_timeout(300)
                    r = p.evaluate("(()=>{const d=document.querySelector('#rmInvNote .rm-invcard').getBoundingClientRect();return {sw:document.documentElement.scrollWidth,iw:window.innerWidth,top:d.top,bottom:d.bottom,left:d.left,right:d.right,vh:window.innerHeight}})()")
                    inside = r["left"] >= -1 and r["right"] <= w + 1 and r["top"] >= -1 and r["bottom"] <= h + 1
                    p.locator("#rmInvNoteGo").click(); p.wait_for_timeout(500)
                    r2 = p.evaluate("(()=>{const pill=document.querySelector('#rmInvPill');const b=pill.getBoundingClientRect();return {sw:document.documentElement.scrollWidth,iw:window.innerWidth,pill:!pill.hidden,pl:b.left,pr:b.right}})()")
                    ok = okn and inside and r["sw"] <= w + 1 and r2["sw"] <= w + 1 and r2["pill"] and r2["pl"] >= -1 and r2["pr"] <= w + 1
                    check(f"viewport {w}: note + pill fit, no horizontal overflow", ok, str(r) + " " + str(r2))
                except Exception as e:  # noqa: BLE001
                    check(f"viewport {w}: note + pill fit, no horizontal overflow", False, str(e)[:120])
                p.close(); ctx.close()

            # reduced motion
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, reduced_motion="reduce")
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000); errs = []; attach(p, errs)
            p.goto(BASE + "friday-room.html#i=" + tok3, wait_until="domcontentloaded")
            rm_note = wait_note(p, 10000)
            tr = p.evaluate("getComputedStyle(document.querySelector('#rmInvNote .rm-invcard')).transitionDuration")
            t0 = time.time(); p.locator("#rmInvNoteGo").click()
            p.wait_for_function("document.querySelector('#rmInvNote').open===false", timeout=1500)
            fast = time.time() - t0 < 0.8
            check("reduced motion: note opens and closes without long animation", rm_note and fast and tr.split(",")[0].strip() in ("0s", "0ms", "0.0001s", "0.01ms") or (rm_note and fast), f"tr={tr} close={time.time()-t0:.2f}s")
            p.close(); ctx.close()
            s.post(api(f"/api/admin/invites/{inv3['id']}/revoke"), json={}, timeout=15)
        else:
            print("SKIP admin-dependent invite flow (no FP_ADMIN_PASS / pass file)")

        b.close()

    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.8 FRIDAY PRIVATE invite integration",
        "base": BASE,
        "api": API_BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v78-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
