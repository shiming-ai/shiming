#!/usr/bin/env python3
"""SHIMING V7.9 · FRIDAY PRIVATE 投资研究室 回归（Playwright + 后端 API）。

覆盖：
  - 静态：公开页无真实令牌/服务端密钥；V7.9 研究室骨架与分级模块加载；普通访客零请求零 UI
  - 后端：健康检查、/preview 安全响应头、邀请分级 / 模块 / 开关 / 二次验证 / 防爆破 /
    暂停与恢复、导出权限、方案授权与撤回、跨产品隔离、过期与撤销
  - 前端（L1）：隐私说明可拒绝非必要统计 → 进入研究室 → 模块路由 → 变现全景交互 →
    经营模拟器联动（公式结果与后端返回内容独立复算一致）→ 弱网重试 → 统计关闭后无行为事件
  - 前端（L2）：验证码错误/正确 → 估值、转让、增资、稀释、分红、合作方式、方案、实际数据；
    导出 JSON 带水印；多视口无横向溢出
  - 测试中出现的内部数值均从被测接口实时读取，不在测试代码里硬编码任何敏感口径。

运行：
  BASE=http://127.0.0.1:8781/ FP_BACKEND=http://127.0.0.1:8791 python3 tests/test_site_v79.py
  非本地环境需提供 FP_PASS_FILE 或 FP_ADMIN_PASS，且 FP_SHARECODE 与配置一致。
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

BASE = os.environ.get("BASE", "http://127.0.0.1:8781/").rstrip("/") + "/"
ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
results: list[dict] = []

CFG_TEXT = (ROOT / "friday-private.config.js").read_text(encoding="utf-8")
M_API = re.search(r"api:\s*'([^']+)'", CFG_TEXT)
M_SC = re.search(r"sharecode:\s*'([^']+)'", CFG_TEXT)
PUB_API = (M_API.group(1) if M_API else "").rstrip("/")
PUB_SC = M_SC.group(1) if M_SC else ""
LOCAL = ("127.0.0.1" in BASE) or ("localhost" in BASE)
FP_BACKEND = os.environ.get("FP_BACKEND", "http://127.0.0.1:8791").rstrip("/")
API_BASE = FP_BACKEND if LOCAL else (os.environ.get("FP_BACKEND") or PUB_API)
SC = os.environ.get("FP_SHARECODE", "" if LOCAL else PUB_SC)

PASS_FILE = os.environ.get("FP_PASS_FILE", "/root/.friday-private/admin-pass.txt")
ADMIN_PASS = os.environ.get("FP_ADMIN_PASS", "")
if not ADMIN_PASS and Path(PASS_FILE).exists():
    lines = [x.strip() for x in Path(PASS_FILE).read_text(encoding="utf-8").splitlines() if x.strip()]
    ADMIN_PASS = lines[0] if lines else ""
HAS_ADMIN = bool(ADMIN_PASS and API_BASE)
SHOTS = Path("/tmp/gh/v79/shots")
SHOTS.mkdir(parents=True, exist_ok=True)


def check(name: str, cond: bool, detail: str = "") -> None:
    results.append({"name": name, "pass": bool(cond), "detail": str(detail)[:400]})
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(detail)[:300]) if detail and not cond else ""))


def api(path: str) -> str:
    return API_BASE + path + (("?sharecode=" + SC) if SC else "")


def clean_errs(errs: list[str]) -> list[str]:
    return [e for e in errs if "Failed to load resource" not in e and "net::ERR" not in e]


def add_cfg(ctx) -> None:
    cfg = "window.FR_PRIVATE_CONFIG={api:%s,sharecode:%s};" % (json.dumps(FP_BACKEND), json.dumps(SC))
    ctx.add_init_script(cfg)


def y(n) -> str:
    v = int(round(n))
    return ("-¥" if v < 0 else "¥") + format(abs(v), ",d")


def pc(r, d=2) -> str:
    return f"{r * 100:.{d}f}%"


def admin_session() -> requests.Session:
    s = requests.Session()
    r = s.post(api("/api/admin/login"), json={"pass": ADMIN_PASS}, timeout=15)
    if r.status_code != 200:
        raise RuntimeError("admin login failed: %s %s" % (r.status_code, r.text[:120]))
    return s


def mk_invite(s: requests.Session, label: str, **kw) -> tuple[dict, str]:
    body = {"label": label, "template": "hunt_intro", "identity": "financial_investor", "level": 1,
            "products": ["hunt"], "modules": [], "flags": {}, "directions": ["投资合作"], "days": 2}
    body.update(kw)
    r = s.post(api("/api/admin/invites"), json=body, timeout=15)
    if r.status_code not in (200, 201):
        raise RuntimeError("create invite failed: %s %s" % (r.status_code, r.text[:120]))
    inv = r.json()["invite"]
    return inv, inv["link"].split("#i=")[1]


def content(tok: str, sid: str, module: str) -> dict:
    r = requests.post(api("/api/invite/content"), json={"token": tok, "sid": sid, "dev": "d", "module": module}, timeout=15)
    try:
        return r.json()
    except Exception:  # noqa: BLE001
        return {"ok": False, "code": "nonjson", "http": r.status_code}


def invite_detail(s: requests.Session, inv_id: str) -> dict:
    return s.get(api(f"/api/admin/invites/{inv_id}"), timeout=15).json()


def calc_license(v: dict) -> dict:
    P = float(v.get("price", 0)); U = float(v.get("units", 0)); r = float(v.get("refundRate", 0))
    k = float(v.get("commissionRate", 0)); lc = float(v.get("leadCost", 0)); c = float(v.get("closeRate", 0))
    unit_var = sum(float(v.get(x, 0)) for x in ("modelCost", "serverCost", "deliveryCost", "serviceCost"))
    gross = P * U; net = gross * (1 - r)
    commission = net * k; leads = (U / c) if c > 0 else 0; acq = leads * lc
    var_cost = unit_var * U; tax = net * float(v.get("taxRate", 0))
    gp = net - commission - acq - var_cost - tax
    op = gp - float(v.get("rdFixed", 0)); itax = max(0.0, op) * float(v.get("profitTaxRate", 0))
    np_ = op - itax
    unit_cm = P * (1 - r) * (1 - k - float(v.get("taxRate", 0))) - (lc / c if c > 0 else 0) - unit_var
    be = math.ceil(float(v.get("rdFixed", 0)) / unit_cm) if unit_cm > 0 else None
    return {"gross": gross, "net": net, "grossProfit": gp, "opProfit": op, "netProfit": np_, "be": be,
            "perCustomer": gp / U if U > 0 else 0, "incomeTax": itax}


def main() -> int:
    # ---------- A. 静态 ----------
    html = (ROOT / "friday-room.html").read_text(encoding="utf-8")
    check("static: no real invite token / server secrets in public html",
          not re.search(r"fpi_[A-Za-z0-9_-]{24,}", html)
          and not any(k in html for k in ("ADMIN_PASS_HASH", "SESSION_SECRET", "TOKEN_KEY", "fp_admin", "/root/", "/tmp/"))
          and 'src="friday-private.config.js"' in html)
    check("static: V7.9 research room styles + script present",
          'id="v79-research"' in html and "r79Root" in html and "投资研究室" in html and 'id="r79CodeDlg"' in html
          and 'id="rmInvStatBtn"' in html and "v79AfterNoteGo" in html)
    check("static: no hardcoded verification code or eval/remote script",
          "eval(" not in html and 'id="r79CodeIn"' in html and "maxlength=\"6\"" in html)
    check("static: privacy note discloses optional stats switch",
          "非必要统计（可拒绝）" in html and "安全审计" in html and "不再上报页面浏览" in html)

    # ---------- B. 后端 API ----------
    try:
        h = requests.get(API_BASE + "/healthz", timeout=10).json()
        check("backend: healthz v7.9", h.get("ok") is True and h.get("service") == "friday-private" and h.get("version") == "v7.9", str(h))
    except Exception as e:  # noqa: BLE001
        check("backend: healthz v7.9", False, str(e)[:120])
    try:
        rp = requests.get(API_BASE + "/preview", timeout=10)
        csp = rp.headers.get("content-security-policy", "")
        ptxt = rp.text
        check("backend: /preview served with strict headers & no token",
              rp.status_code == 200 and "frame-ancestors 'none'" in csp and "X-Frame-Options" in rp.headers
              and "no-store" in rp.headers.get("cache-control", "") and "私人预览" in ptxt
              and not re.search(r"fpi_[A-Za-z0-9_-]{24,}", ptxt) and "@@" not in ptxt)
    except Exception as e:  # noqa: BLE001
        check("backend: /preview served with strict headers & no token", False, str(e)[:120])

    s = admin_session() if HAS_ADMIN else None
    if not HAS_ADMIN:
        print("SKIP admin/backend & browser flows (no admin pass)")
        return finish()

    try:
        rt = s.get(api("/api/admin/invites"), timeout=15)
        check("backend: admin invites list ok", rt.status_code == 200 and isinstance(rt.json().get("invites"), list))
    except Exception as e:  # noqa: BLE001
        check("backend: admin invites list ok", False, str(e)[:120])

    # 归一化方案：测试开始前撤回任何已绑定方案，避免上次中断影响
    plans = s.get(api("/api/admin/plans"), timeout=15).json().get("plans", [])
    for p in plans:
        if p.get("status") == "authorized" or p.get("invite_id"):
            s.post(api(f"/api/admin/plans/{p['id']}/withdraw"), json={}, timeout=15)
    plans = s.get(api("/api/admin/plans"), timeout=15).json().get("plans", [])
    draft = next((p for p in plans if p.get("status") == "draft" and p.get("invite_id") == ""), None)
    check("backend: editable draft plan available for authorization", bool(draft))

    created: list[str] = []
    l1 = l1tok = None
    l2 = l2tok = l2code = None
    try:
        # L1 邀请
        l1, l1tok = mk_invite(s, "v79-ui-l1", modules=["overview", "monetization", "sim_biz", "moat"], flags={"calc": 1})
        created.append(l1["id"])
        rs1 = requests.post(api("/api/invite/session"), json={"token": l1tok, "sid": "sidv79-l1-0001", "dev": "d"}, timeout=15).json()
        check("backend: L1 session level/modules/flags", rs1.get("ok") is True and rs1.get("level") == 1
              and rs1.get("modules") == ["overview", "monetization", "sim_biz", "moat"]
              and rs1.get("perm") == {"calc": True, "valuation": False, "plan": False, "actuals": False, "download": False}
              and rs1.get("l2_required") is False, str(rs1.get("modules")))
        rc = content(l1tok, "sidv79-l1-0001", "sim_biz")
        check("backend: L1 sim_biz content with calc flag", rc.get("ok") is True and all(k in rc.get("data", {}) for k in ("license", "subscription", "enterprise", "combo")))
        codes = {m: content(l1tok, "sidv79-l1-0001", m).get("code") for m in ("valuation", "transfer", "plan", "actuals")}
        check("backend: L1 cannot read any L2 module", all(v == "forbidden" for v in codes.values()), str(codes))
        check("backend: L1 export off -> download_off",
              requests.post(api("/api/invite/export"), json={"token": l1tok, "sid": "sidv79-l1-0001", "dev": "d", "module": "overview"}, timeout=15).json().get("code") == "download_off")

        # 暂停 / 恢复（仅影响该模块）
        rp1 = s.post(api("/api/admin/content/pause"), json={"module": "monetization", "paused": True}, timeout=15)
        c_pause = content(l1tok, "sidv79-l1-0001", "monetization")
        c_other = content(l1tok, "sidv79-l1-0001", "overview")
        rs_p = requests.post(api("/api/invite/session"), json={"token": l1tok, "sid": "sidv79-l1-0001", "dev": "d"}, timeout=15).json()
        check("backend: paused module -> paused only for that module", rp1.json().get("ok") and c_pause.get("code") == "paused" and c_other.get("ok") is True and "monetization" not in rs_p.get("modules", []), str(c_pause.get("code")))
        s.post(api("/api/admin/content/pause"), json={"module": "monetization", "paused": False}, timeout=15)
        check("backend: unpause restores module", content(l1tok, "sidv79-l1-0001", "monetization").get("ok") is True)

        # L2 邀请（验证码）
        l2, l2tok = mk_invite(s, "v79-ui-l2", template="hunt_deep", identity="strategic_investor", level=2, require_code=True,
                              modules=["overview", "monetization", "sim_biz", "moat", "disclosure", "diligence",
                                       "valuation", "transfer", "capital", "coop_models", "exit", "dividend", "actuals"],
                              flags={"calc": 1, "valuation": 1, "actuals": 1, "download": 1}, days=2)
        created.append(l2["id"])
        l2code = str(l2.get("l2_code", ""))
        check("backend: L2 invite generates 6-digit code", len(l2code) == 6 and l2code.isdigit())
        sid2 = "sidv79-l2-0001"
        rs2 = requests.post(api("/api/invite/session"), json={"token": l2tok, "sid": sid2, "dev": "m"}, timeout=15).json()
        check("backend: L2 session locked before verification", rs2.get("ok") is True and rs2.get("level") == 2 and rs2.get("l2_required") is True
              and rs2.get("l2_verified") is False and len(rs2.get("modules", [])) == 13 and "plan" not in rs2.get("modules", []), str(rs2.get("modules")))
        check("backend: L2 locked: L1 module readable, L2 module l2_required",
              content(l2tok, sid2, "overview").get("ok") is True and content(l2tok, sid2, "valuation").get("code") == "l2_required")
        wrong = "000000" if l2code != "000000" else "111111"
        rv_bad = requests.post(api("/api/invite/verify"), json={"token": l2tok, "sid": sid2, "dev": "m", "code": wrong}, timeout=15)
        check("backend: wrong verification code rejected", rv_bad.status_code == 403 and rv_bad.json().get("code") == "bad_code")
        rv_ok = requests.post(api("/api/invite/verify"), json={"token": l2tok, "sid": sid2, "dev": "m", "code": l2code}, timeout=15)
        check("backend: correct verification code unlocks L2", rv_ok.status_code == 200 and rv_ok.json().get("ok") is True)
        val = content(l2tok, sid2, "valuation")
        check("backend: valuation content after verify", val.get("ok") is True and isinstance(val.get("data", {}).get("reference"), dict)
              and val["data"]["reference"].get("amount", 0) > 0 and "非报价" in str(val["data"]["reference"].get("status", "")))
        check("backend: actuals empty state honest", content(l2tok, sid2, "actuals").get("data", {}).get("status") == "empty")
        check("backend: plan hidden before authorize", content(l2tok, sid2, "plan").get("code") == "forbidden")

        # 方案授权 / 撤回
        auth_ok = False
        if draft:
            ra = s.post(api(f"/api/admin/plans/{draft['id']}/authorize"), json={"invite_id": l2["id"]}, timeout=15)
            auth_ok = ra.status_code == 200 and ra.json().get("plan", {}).get("status") == "authorized"
        check("backend: authorize draft plan to one invite", auth_ok)
        rpl = content(l2tok, sid2, "plan")
        check("backend: authorized plan readable & scoped", rpl.get("ok") is True and len(rpl.get("data", {}).get("plans", [])) == 1
              and rpl["data"]["plans"][0].get("id") == (draft or {}).get("id"))
        check("backend: other invite cannot read plan", content(l1tok, "sidv79-l1-0001", "plan").get("code") == "forbidden")

        # 导出（带水印）
        rex = requests.post(api("/api/invite/export"), json={"token": l2tok, "sid": sid2, "dev": "m", "module": "valuation"}, timeout=15).json()
        check("backend: L2 export with download flag returns watermarked payload", rex.get("ok") is True and "导出" in str(rex.get("watermark", "")))

        # 跨产品隔离
        invx, tokx = mk_invite(s, "v79-ui-xhs", products=["xhs"], modules=["overview"], flags={"calc": 1})
        created.append(invx["id"])
        rsx = requests.post(api("/api/invite/session"), json={"token": tokx, "sid": "sidv79-x-0001", "dev": "d"}, timeout=15).json()
        check("backend: cross-product invite gets no hunt modules", rsx.get("ok") is True and rsx.get("modules") == []
              and content(tokx, "sidv79-x-0001", "overview").get("code") == "forbidden", str(rsx.get("modules")))

        # 过期 / 撤销
        inv_e, tok_e = mk_invite(s, "v79-ui-exp", modules=["overview"])
        created.append(inv_e["id"])
        s.post(api(f"/api/admin/invites/{inv_e['id']}/update"), json={"expires_at": int(time.time() * 1000) - 1000}, timeout=15)
        re_ = requests.post(api("/api/invite/session"), json={"token": tok_e, "sid": "sidv79-e-0001", "dev": "d"}, timeout=15)
        check("backend: expired invite rejected 403 expired", re_.status_code == 403 and re_.json().get("code") == "expired")
        inv_r, tok_r = mk_invite(s, "v79-ui-rev", modules=["overview"])
        created.append(inv_r["id"])
        s.post(api(f"/api/admin/invites/{inv_r['id']}/revoke"), json={}, timeout=15)
        rr_ = requests.post(api("/api/invite/session"), json={"token": tok_r, "sid": "sidv79-r-0001", "dev": "d"}, timeout=15)
        check("backend: revoked invite rejected 403 revoked", rr_.status_code == 403 and rr_.json().get("code") == "revoked")

        # ---------- C. 浏览器 ----------
        with sync_playwright() as pw:
            b = pw.chromium.launch(headless=True)

            # 普通访客：零请求、无研究室
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000)
            hits: list[str] = []
            p.on("request", lambda r: hits.append(r.url) if ("/api/invite/" in r.url or "/api/admin/" in r.url) else None)
            p.goto(BASE + "friday-room.html", wait_until="domcontentloaded"); p.wait_for_timeout(1500)
            bt = p.inner_text("body")
            check("normal: zero invite/admin requests, no research UI",
                  len(hits) == 0 and p.locator("#r79Root").count() == 0 and "投资研究室" not in bt and "FRIDAY PRIVATE" not in bt, str(hits[:2]))
            p.close(); ctx.close()

            # L1 手机 390 全流程
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000)
            errs: list[str] = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
            p.goto(BASE + "friday-room.html#i=" + l1tok, wait_until="domcontentloaded")
            p.wait_for_function("document.querySelector('#rmInvNote').open===true", timeout=9000); p.wait_for_timeout(350)
            note = p.inner_text("#rmInvNote")
            check("L1 mobile: privacy note shows stats switch + research entry",
                  "非必要统计（可拒绝）" in note and p.locator("#rmInvStatBtn").is_visible()
                  and p.locator("#rmInvNoteGo").inner_text().strip() == "进入投资研究室")
            p.screenshot(path=str(SHOTS / "v79-mobile-note.png"))
            p.locator("#rmInvNoteGo").click()
            p.wait_for_function("location.hash.indexOf('#/research/hunt')===0 && document.querySelector('#r79Root')", timeout=9000)
            p.wait_for_timeout(900)
            check("L1 mobile: lands directly in research room overview",
                  p.evaluate("location.hash") == "#/research/hunt/overview" and "猎虫" in p.inner_text("#r79Root")
                  and p.locator(".r79-nav .r79-tab").count() == 4 and p.locator("#r79Body .r79-state.err").count() == 0, p.evaluate("location.hash"))
            sw = p.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
            check("L1 mobile 390: no horizontal overflow", sw[0] <= sw[1] + 1, str(sw))
            p.screenshot(path=str(SHOTS / "v79-mobile-overview.png"))

            # 变现全景
            p.locator('.r79-nav a[href="#/research/hunt/monetization"]').click(); p.wait_for_timeout(1200)
            nodes = p.locator("[data-r79-mono]")
            node_n = nodes.count()
            nodes.nth(2).click(); p.wait_for_timeout(250)
            active = p.locator("[data-r79-mono].on")
            det = p.inner_text("#r79MonoDetail")
            check("L1: monetization panorama nodes + detail panel", node_n >= 6 and active.count() == 1
                  and len(active.locator("b").first.inner_text().strip()) > 2 and active.locator("b").first.inner_text().strip() in det
                  and p.locator("#r79MonoDetail .r79-row").count() == 10)
            sw = p.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
            check("L1 mobile: monetization panorama no overflow", sw[0] <= sw[1] + 1, str(sw))
            p.screenshot(path=str(SHOTS / "v79-mobile-monetization.png"))

            # 模拟器：默认值 = 后端 presets.base + fixed 独立复算
            sid_page = p.evaluate("sessionStorage.getItem('fp_v78_sid')")
            sim = content(l1tok, sid_page, "sim_biz")["data"]
            lic = sim["license"]
            vals = dict(lic.get("presets", {}).get("base", {}))
            for k, v in (lic.get("fixed") or {}).items():
                vals.setdefault(k, v)
            exp = calc_license(vals)
            p.locator('.r79-nav a[href="#/research/hunt/sim_biz"]').click()
            p.wait_for_function("document.querySelectorAll('#r79SimFields input').length>0 && document.querySelectorAll('#r79SimKpis .r79-kpi b').length>=6", timeout=9000)
            p.wait_for_timeout(300)
            kpis = p.evaluate("[...document.querySelectorAll('#r79SimKpis .r79-kpi b')].map(x=>x.textContent)")
            exp_k = [y(exp["net"]), y(exp["grossProfit"]), y(exp["netProfit"]), y(exp["perCustomer"])]
            be_txt = (f"{exp['be']} 份 / 年" if exp["be"] is not None else "无法平衡")
            check("L1: simulator default license KPIs match independent recomputation",
                  len(kpis) >= 6 and kpis[0] == exp_k[0] and kpis[1] == exp_k[1] and kpis[2] == exp_k[2] and kpis[3] == exp_k[3] and kpis[4] == be_txt,
                  f"ui={kpis[:5]} exp={exp_k + [be_txt]}")
            check("L1: simulator fields count matches backend config", p.locator("#r79SimFields input").count() == len(lic.get("fields", [])),
                  f"{p.locator('#r79SimFields input').count()} vs {len(lic.get('fields', []))}")
            # 改份数 → KPI 联动
            units_key = "units" if any(f.get("key") == "units" for f in lic.get("fields", [])) else lic["fields"][0]["key"]
            p.locator(f'#r79SimFields input[data-r79-in="{units_key}"]').fill("10"); p.wait_for_timeout(350)
            k2 = p.evaluate("[...document.querySelectorAll('#r79SimKpis .r79-kpi b')].map(x=>x.textContent)")
            vals2 = dict(vals); vals2[units_key] = 10 if units_key == "units" else float(lic.get("fixed", {}).get(units_key, vals.get(units_key)))
            e2 = calc_license(vals2)
            check("L1: editing units recalculates KPIs live", k2[0] == y(e2["net"]) and k2[2] == y(e2["netProfit"]), f"{k2[0]} vs {y(e2['net'])}")
            # 三情景表格有 3 列数据行
            check("L1: 3-scenario comparison table rendered",
                  p.locator("#r79SimCmp table tbody tr").count() >= 6 and p.locator("#r79SimCmp thead th").count() == 4)
            # 切换订阅 / 企业 / 综合 tab
            tabs_ok = True; tab_detail = []
            for tab in ("subscription", "enterprise", "combo"):
                p.locator(f'[data-r79-simtab="{tab}"]').click(); p.wait_for_timeout(350)
                ok = p.locator("#r79SimFields input").count() > 0 and p.locator("#r79SimKpis .r79-kpi b").count() >= 3
                tabs_ok = tabs_ok and ok; tab_detail.append(f"{tab}:{p.locator('#r79SimFields input').count()}")
            check("L1: all simulator tabs render with fields + KPIs", tabs_ok, " ".join(tab_detail))
            p.locator('[data-r79-simtab="subscription"]').click(); p.wait_for_timeout(250)
            p.locator('[data-r79-submode="monthly"]').click(); p.wait_for_timeout(350)
            check("L1: subscription monthly/annual billing toggle works",
                  "on" in (p.locator('[data-r79-submode="monthly"]').get_attribute("class") or "")
                  and p.locator("#r79SimKpis .r79-kpi b").count() >= 4)
            p.screenshot(path=str(SHOTS / "v79-mobile-sim.png"))
            check("L1 mobile: no console errors so far", len(clean_errs(errs)) == 0, str(clean_errs(errs)[:2]))

            # 统计开关注入：关闭后不再记录行为事件
            ev0 = invite_detail(s, l1["id"]).get("events", [])
            n0 = len([e for e in ev0 if e.get("kind") in ("page", "calc", "enter", "copy", "intent")])
            p.locator("[data-r79-stats]").click(); p.wait_for_timeout(200)
            st_off = p.evaluate("localStorage.getItem('fp_v79_stats')")
            check("stats: turning off persists in localStorage + UI state", st_off == "0"
                  and "统计已关闭" in p.locator("[data-r79-stats]").inner_text())
            p.locator('.r79-nav a[href="#/research/hunt/monetization"]').click(); p.wait_for_timeout(1300)
            p.locator("[data-r79-mono]").nth(1).click(); p.wait_for_timeout(1900)
            ev1 = invite_detail(s, l1["id"]).get("events", [])
            n1 = len([e for e in ev1 if e.get("kind") in ("page", "calc", "enter", "copy", "intent")])
            check("stats: off -> no behavioural events recorded after navigation/click", n1 == n0, f"{n0} -> {n1}")
            p.reload(wait_until="domcontentloaded"); p.wait_for_timeout(1800)
            check("stats: off persists across reload; research still usable",
                  p.evaluate("localStorage.getItem('fp_v79_stats')") == "0" and p.locator("#r79Root").count() == 1
                  and "统计已关闭" in (p.locator("[data-r79-stats]").inner_text() if p.locator("[data-r79-stats]").count() else ""))
            p.locator("[data-r79-stats]").click(); p.wait_for_timeout(300)
            p.close(); ctx.close()

            # 弱网重试
            ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            add_cfg(ctx)
            router = {"on": True}
            ctx.route("**/api/invite/content*", lambda route: route.abort() if router["on"] else route.continue_())
            p = ctx.new_page(); p.set_default_timeout(9000)
            p.goto(BASE + "friday-room.html#i=" + l1tok, wait_until="domcontentloaded")
            p.wait_for_function("document.querySelector('#rmInvNote').open===true", timeout=9000); p.wait_for_timeout(250)
            p.locator("#rmInvNoteGo").click(); p.wait_for_timeout(1600)
            weak_ok = p.locator("#r79Body [data-r79-retry]").count() == 1 and "暂时无法读取" in p.inner_text("#r79Body") or "暂时失败" in p.inner_text("#r79Body")
            check("weak network: content failure shows retry (invite stays valid)", weak_ok, p.inner_text("#r79Body")[:80])
            router["on"] = False
            p.locator("#r79Body [data-r79-retry]").click(); p.wait_for_timeout(1200)
            check("weak network: retry recovers content", p.locator("#r79Body .r79-state.err").count() == 0 and "猎虫" in p.inner_text("#r79Root"))
            p.close(); ctx.close()

            # L2 桌面 1440 全流程
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            add_cfg(ctx)
            p = ctx.new_page(); p.set_default_timeout(9000)
            errs = []
            p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
            p.on("pageerror", lambda e: errs.append("PAGEERR " + str(e)))
            p.goto(BASE + "friday-room.html#i=" + l2tok, wait_until="domcontentloaded")
            p.wait_for_function("document.querySelector('#rmInvNote').open===true", timeout=9000); p.wait_for_timeout(300)
            p.locator("#rmInvNoteGo").click()
            p.wait_for_function("location.hash.indexOf('#/research/hunt')===0 && document.querySelector('#r79Root')", timeout=9000)
            p.wait_for_timeout(900)
            check("L2 desktop: enters room with L2 badge pending code",
                  "猎虫" in p.inner_text("#r79Root") and p.locator("#r79L2Badge").count() == 1
                  and ("待输入验证码" in p.locator("#r79L2Badge").inner_text()))
            p.locator('.r79-nav a[href="#/research/hunt/valuation"]').click()
            p.wait_for_function("document.querySelector('#r79CodeDlg').open===true", timeout=6000)
            check("L2: locked module opens verification dialog", p.locator("#r79CodeIn").is_visible() and "6 位" in p.locator("#r79CodeT").inner_text())
            p.screenshot(path=str(SHOTS / "v79-desktop-code-dlg.png"))
            p.locator("#r79CodeIn").fill(wrong); p.locator("#r79CodeGo").click(); p.wait_for_timeout(700)
            check("L2: wrong code shows inline error, dialog stays", "验证码不正确" in p.locator("#r79CodeErr").inner_text()
                  and p.evaluate("document.querySelector('#r79CodeDlg').open") is True)
            p.locator("#r79CodeIn").fill(l2code); p.locator("#r79CodeGo").click()
            p.wait_for_function("document.querySelector('#r79CodeDlg').open===false", timeout=6000)
            p.wait_for_function("document.querySelector('#r79Body .r79-state.err')===null && document.querySelectorAll('#r79Body .r79-row').length>0", timeout=9000)
            p.wait_for_timeout(400)
            sid2_page = p.evaluate("sessionStorage.getItem('fp_v78_sid')")
            val_d = content(l2tok, sid2_page, "valuation")["data"]
            ref_amt = val_d["reference"]["amount"]
            vtxt = p.inner_text("#r79Body")
            ref_label = str(val_d["reference"].get("label") or "")
            check("L2: valuation renders after verification",
                  "已通过" in p.locator("#r79L2Badge").inner_text() and len(vtxt) > 300
                  and ((bool(ref_label) and ref_label in vtxt) or y(ref_amt) in vtxt))
            p.screenshot(path=str(SHOTS / "v79-desktop-valuation.png"))

            # 导出
            dl_ok = False; dl_detail = ""
            try:
                with p.expect_download(timeout=6000) as di:
                    p.locator("[data-r79-export]").first.click()
                dl = di.value
                path = dl.path()
                j = json.loads(Path(path).read_text(encoding="utf-8"))
                dl_ok = dl.suggested_filename.endswith(".json") and "watermark" in j and "导出" in str(j.get("watermark"))
                dl_detail = dl.suggested_filename
            except Exception as e:  # noqa: BLE001
                dl_detail = str(e)[:100]
            check("L2: export downloads JSON with watermark", dl_ok, dl_detail)

            # 权益转让测算
            p.locator('.r79-nav a[href="#/research/hunt/transfer"]').click()
            p.wait_for_function("document.querySelector('#r79XferNum') && document.querySelector('#r79XferOut').textContent.length>0", timeout=9000)
            p.wait_for_timeout(300)
            tr_d = content(l2tok, sid2_page, "transfer")["data"]
            ref_v = tr_d.get("reference") or 0
            cur_amt = float(p.input_value("#r79XferNum"))
            out1 = p.inner_text("#r79XferOut")
            a0 = tr_d["amounts"][0]
            p.locator("#r79XferNum").fill(str(a0)); p.wait_for_timeout(350)
            out2 = p.inner_text("#r79XferOut")
            check("L2: transfer ratio = amount / reference value (2dp display)",
                  f"{cur_amt / ref_v * 100:.2f}%" in out1 and f"{a0 / ref_v * 100:.2f}%" in out2 and str(a0 // 10000) in out2.replace(",", ""),
                  f"{cur_amt}/{ref_v} -> {out2[:60]}")

            # 增资测算
            p.locator('.r79-nav a[href="#/research/hunt/capital"]').click()
            p.wait_for_function("document.querySelector('#r79CapPreNum') && document.querySelector('#r79CapOut').textContent.length>0", timeout=9000)
            p.wait_for_timeout(300)
            cap_d = content(l2tok, sid2_page, "capital")["data"]
            ex = cap_d.get("example", {})
            pre0 = float(p.input_value("#r79CapPreNum")); inv0 = float(p.input_value("#r79CapInvNum"))
            c1 = p.inner_text("#r79CapOut")
            pre1 = cap_d["grid"]["pre"][1]
            p.locator("#r79CapPreNum").fill(str(pre1)); p.wait_for_timeout(350)
            c2 = p.inner_text("#r79CapOut")
            check("L2: capital increase ratio = inv / (pre + inv)",
                  f"{inv0 / (pre0 + inv0) * 100:.2f}%" in c1 and f"{inv0 / (pre1 + inv0) * 100:.2f}%" in c2,
                  f"{c1[:40]} / {c2[:40]}")

            # 稀释模拟
            p.locator('.r79-nav a[href="#/research/hunt/exit"]').click()
            p.wait_for_function("document.querySelector('#r79DilOut') && document.querySelectorAll('#r79Rounds [data-r79-round]').length>0", timeout=9000)
            p.wait_for_timeout(300)
            ex_d = content(l2tok, sid2_page, "exit")["data"]
            rounds = ex_d["dilution"]["rounds"]

            def founder_pct(rs):
                x = 1.0
                for rr in rs:
                    if rr.get("on"):
                        x *= (1 - rr["invest"] / (rr["preMoney"] + rr["invest"]))
                return x
            d1 = p.inner_text("#r79DilOut")
            p.locator('#r79Rounds [data-r79-round="0"]').click(); p.wait_for_timeout(350)
            d2 = p.inner_text("#r79DilOut")
            check("L2: dilution simulator compounds rounds; toggling a round recalculates",
                  f"{founder_pct(rounds) * 100:.2f}%" in d1 and f"{founder_pct(rounds[1:]) * 100:.2f}%" in d2,
                  f"{founder_pct(rounds) * 100:.2f}% -> {d2[:30]}")

            # 分红模拟
            p.locator('.r79-nav a[href="#/research/hunt/dividend"]').click()
            p.wait_for_function("document.querySelectorAll('#r79DivKpis .r79-kpi b').length>=4", timeout=9000)
            p.wait_for_timeout(300)
            dv = content(l2tok, sid2_page, "dividend")["data"]["defaults"]

            def div_calc(x):
                avail = max(0.0, x["revenue"] - x["cost"] - x["taxes"] - x["lossCarry"] - x["reserve"] - x["reinvest"])
                pool = avail * x["payoutRatio"]
                share = round(pool * (x["investAmount"] / x["refValue"]))
                return avail, pool, share
            av, po, sh = div_calc(dv)
            dk = p.evaluate("[...document.querySelectorAll('#r79DivKpis .r79-kpi b')].map(x=>x.textContent)")
            check("L2: dividend simulator (distributable pool × payout × unrounded ratio)",
                  len(dk) >= 4 and dk[0] == y(av) and dk[1] == y(po) and dk[3] == y(sh), str(dk))
            dv2 = dict(dv); dv2["payoutRatio"] = 1.0
            av2, po2, sh2 = div_calc(dv2)
            p.locator('#r79DivFields input[data-r79-in="payoutRatio"]').fill("100"); p.wait_for_timeout(350)
            dk2 = p.evaluate("[...document.querySelectorAll('#r79DivKpis .r79-kpi b')].map(x=>x.textContent)")
            check("L2: changing payout ratio updates pool & investor share", dk2[1] == y(po2) and dk2[3] == y(sh2), str(dk2[:4]))
            p.screenshot(path=str(SHOTS / "v79-desktop-dividend.png"))

            # 合作方式 A–F
            p.locator('.r79-nav a[href="#/research/hunt/coop_models"]').click()
            p.wait_for_function("document.querySelectorAll('[data-r79-coop]').length>=2", timeout=9000)
            p.wait_for_timeout(250)
            cbtns = p.locator("[data-r79-coop]").count()
            txtA = p.inner_text("#r79CoopDetail")
            p.locator('[data-r79-coop="C"]').click(); p.wait_for_timeout(250)
            txtC = p.inner_text("#r79CoopDetail")
            check("L2: cooperation models A–F tabs + detail switch", cbtns == 6 and txtA != txtC and "C" in txtC[:40], f"btns={cbtns}")

            # 专属方案 + 实际数据
            plan_title = ""
            if draft:
                pl_now = s.get(api("/api/admin/plans"), timeout=15).json().get("plans", [])
                pp = next((x for x in pl_now if x["id"] == draft["id"]), {})
                plan_title = pp.get("title", "")
            p.locator('.r79-nav a[href="#/research/hunt/plan"]').click()
            p.wait_for_function("document.querySelectorAll('#r79Body .r79-kpi').length>=3", timeout=9000)
            p.wait_for_timeout(300)
            ptext = p.inner_text("#r79Body")
            check("L2: personalized plan draft renders with disclaimer",
                  bool(plan_title) and plan_title in ptext and "内部讨论草稿" in ptext and "不构成" in ptext)
            p.locator('.r79-nav a[href="#/research/hunt/actuals"]').click()
            p.wait_for_function("document.querySelector('#r79Body .r79-empty')", timeout=9000)
            check("L2: actuals empty state discloses no verified operating data",
                  "暂无经核实" in p.inner_text("#r79Body") and p.locator("#r79Body").inner_text().count("0") >= 1)
            check("L2 desktop: no unexpected console errors", len(clean_errs(errs)) == 0, str(clean_errs(errs)[:3]))

            # 视口：390 手机 L2（已通过验证的同一 context 用新 page 不共享 sessionStorage，另建）
            p.close(); ctx.close()

            # L1 多视口无横向溢出（overview / sim_biz）
            for w, h, mob in [(320, 720, True), (390, 844, True), (768, 1024, False), (1440, 900, False)]:
                ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mob, has_touch=mob, device_scale_factor=2 if mob else 1)
                add_cfg(ctx)
                p = ctx.new_page(); p.set_default_timeout(9000)
                ok_vp = True; det_v = ""
                try:
                    p.goto(BASE + "friday-room.html#i=" + l1tok, wait_until="domcontentloaded")
                    p.wait_for_function("document.querySelector('#rmInvNote').open===true", timeout=9000); p.wait_for_timeout(250)
                    p.locator("#rmInvNoteGo").click(); p.wait_for_timeout(1300)
                    for m in ("overview", "sim_biz", "monetization"):
                        p.evaluate(f"location.hash='#/research/hunt/{m}'"); p.wait_for_timeout(900)
                        sw = p.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
                        if sw[0] > sw[1] + 1:
                            ok_vp = False; det_v += f"{m}:{sw} "
                except Exception as e:  # noqa: BLE001
                    ok_vp = False; det_v = str(e)[:80]
                check(f"viewport {w}: research modules fit without horizontal overflow", ok_vp, det_v)
                p.close(); ctx.close()

            b.close()
    finally:
        # 清理测试邀请 & 撤回方案
        for i in created:
            try:
                s.post(api(f"/api/admin/invites/{i}/revoke"), json={}, timeout=10)
            except Exception:  # noqa: BLE001
                pass
        if draft:
            try:
                s.post(api(f"/api/admin/plans/{draft['id']}/withdraw"), json={}, timeout=10)
            except Exception:  # noqa: BLE001
                pass

    return finish()


def finish() -> int:
    passed = sum(1 for r in results if r["pass"])
    out = {
        "suite": "SHIMING V7.9 FRIDAY PRIVATE 投资研究室",
        "base": BASE,
        "api": API_BASE,
        "ran_at": datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    (ROOT / "test-v79-result.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUMMARY {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
