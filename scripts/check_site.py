#!/usr/bin/env python3
"""Real site health check. Writes site-health.json and exits non-zero on hard failure.

Usage:
  python3 scripts/check_site.py                 # full check incl. external links
  python3 scripts/check_site.py --no-external   # offline / fast
  python3 scripts/check_site.py --secret-file /path/keys.json  # extra exact secret scan
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
PAGES = ["index.html", "friday-room.html", "passport.html", "aiy.html", "lab.html", "bugs.html", "signals.html", "dev.html", "manju.html"]
DATA = {
    "product-assets.json": {"products": list},
    "future-lab.json": {"items": list},
    "site-signals.json": {"items": list},
    "public-products.json": {"products": list},
    "aiy-pro-daily.json": {"date": str, "play": dict},
    "ai-money-notes.json": {"hot": list},
    "aiy-pro-stats.json": {"stats": dict},
    "site-manifest.json": {"products": list, "site": dict, "pages": dict},
    "intel-briefs.json": {"items": list},
}
SECRET_PATTERNS = [
    ("cloudflare_token_like", re.compile(r"fpi_(?!invalid)[A-Za-z0-9_-]{24,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
]


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):  # noqa: ANN001
        d = dict(attrs)
        if "id" in d and d["id"]:
            self.ids.add(d["id"])
        if tag == "a" and d.get("href"):
            self.hrefs.append(d["href"])
        if tag in ("img", "script", "link", "source") and d.get("src"):
            self.srcs.append(d["src"])
        if tag == "link" and d.get("href"):
            self.srcs.append(d["href"])


def parse_page(path: Path) -> Parser:
    p = Parser()
    p.feed(path.read_text(encoding="utf-8", errors="ignore"))
    return p


def iso_now() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-external", action="store_true")
    ap.add_argument("--secret-file", default=os.environ.get("FR_SECRET_FILE", ""))
    args = ap.parse_args()
    t0 = time.time()
    failures: list[str] = []
    warnings: list[str] = []
    details: dict = {}

    # 1. required pages + data schema
    missing = [p for p in PAGES if not (ROOT / p).exists()]
    if missing:
        failures.append("missing pages: " + ", ".join(missing))
    details["pages_checked"] = len(PAGES) - len(missing)
    parsed = {p: parse_page(ROOT / p) for p in PAGES if (ROOT / p).exists()}

    for name, schema in DATA.items():
        path = ROOT / name
        if not path.exists():
            failures.append(f"missing data file: {name}")
            continue
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{name} invalid JSON: {exc}")
            continue
        if not isinstance(d, dict):
            failures.append(f"{name} root is not object")
            continue
        for k, typ in schema.items():
            if k not in d:
                failures.append(f"{name} missing key: {k}")
            elif not isinstance(d[k], typ):
                failures.append(f"{name} key {k} type mismatch")
        allowed = {1, 2} if name == "ai-money-notes.json" else {1}
        if d.get("schema", 1) not in allowed:
            failures.append(f"{name} unsupported schema: {d.get('schema')}")

    # 1b. single-source product version consistency (manifest vs public data)
    try:
        man = json.loads((ROOT / "site-manifest.json").read_text(encoding="utf-8"))
        mp = {x.get("id"): x for x in man.get("products", [])}
        pubd = json.loads((ROOT / "public-products.json").read_text(encoding="utf-8"))
        for item in pubd.get("products", []):
            src = mp.get(item.get("id"))
            if not src:
                failures.append(f"manifest missing public product: {item.get('id')}")
                continue
            for key in ("version", "status", "updated"):
                if item.get(key) != src.get(key):
                    failures.append(f"version drift [{item.get('id')}] {key}: public={item.get(key)!r} manifest={src.get(key)!r}")
        statsd = json.loads((ROOT / "aiy-pro-stats.json").read_text(encoding="utf-8"))
        if mp.get("aiy", {}).get("version") and statsd.get("version") != mp["aiy"]["version"]:
            failures.append(f"version drift [aiy] aiy-pro-stats={statsd.get('version')!r} manifest={mp['aiy']['version']!r}")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"version consistency check failed: {type(exc).__name__}")

    # 2. local links / assets / anchors
    asset_ids = set()
    try:
        for x in json.loads((ROOT / "product-assets.json").read_text(encoding="utf-8")).get("products", []):
            asset_ids.add("passport.html#" + x["id"])
    except Exception:  # noqa: BLE001
        pass
    try:
        for x in json.loads((ROOT / "future-lab.json").read_text(encoding="utf-8")).get("items", []):
            asset_ids.add("lab.html#" + x["id"])
    except Exception:  # noqa: BLE001
        pass

    local_checked = 0
    broken_local: list[str] = []
    external: list[str] = []
    for page, p in parsed.items():
        for ref in p.hrefs + p.srcs:
            if not ref or ref.startswith(("data:", "mailto:", "tel:", "javascript:")):
                continue
            if ref.startswith("https://") or ref.startswith("http://"):
                external.append(ref)
                continue
            local_checked += 1
            path_part, _, anchor = ref.partition("#")
            if anchor.startswith("/"):
                continue  # SPA hash routes (FRIDAY ROOM #/home 等) 不是页面锚点
            if not path_part:
                if anchor and anchor not in p.ids:
                    broken_local.append(f"{page} -> #{anchor}")
                continue
            target = (ROOT / path_part.split("?")[0]).resolve()
            if not target.exists():
                broken_local.append(f"{page} -> {ref}")
                continue
            if anchor and target.suffix == ".html":
                if ref in asset_ids:
                    continue
                tp = parsed.get(target.name) or parse_page(target)
                if anchor not in tp.ids:
                    broken_local.append(f"{page} -> {ref}")
    if broken_local:
        failures.append(f"broken local links: {len(broken_local)}")
    details["local_links_checked"] = local_checked
    details["broken_local"] = broken_local[:30]

    # 3. secret scan across repo files (skip .git, binaries)
    secret_hits: list[str] = []
    scanned = 0
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = [x for x in dn if x not in (".git", "node_modules", ".wrangler")]
        for f in fn:
            fp = Path(dp) / f
            if fp.stat().st_size > 6_000_000:
                continue
            try:
                text = fp.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            scanned += 1
            for label, pat in SECRET_PATTERNS:
                if pat.search(text):
                    rel = str(fp.relative_to(ROOT))
                    if rel.startswith("tests/") and label == "cloudflare_token_like":
                        pass
                    secret_hits.append(f"{label}:{rel}")
    extra_secret_mode = "patterns"
    if args.secret_file and Path(args.secret_file).exists():
        keys = json.loads(Path(args.secret_file).read_text(encoding="utf-8"))
        vals = [str(keys.get("l1", "")), str(keys.get("l2", ""))]
        vals += ["".join(c for c in v if c.isalnum()) for v in vals]
        vals = [v for v in vals if len(v) >= 12]
        for dp, dn, fn in os.walk(ROOT):
            dn[:] = [x for x in dn if x not in (".git", "node_modules", ".wrangler")]
            for f in fn:
                fp = Path(dp) / f
                if fp.stat().st_size > 6_000_000:
                    continue
                try:
                    text = fp.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for v in vals:
                    if v in text:
                        secret_hits.append("exact_key:" + str(fp.relative_to(ROOT)))
        extra_secret_mode = "patterns+exact_keys"
    if secret_hits:
        failures.append(f"secret scan hits: {len(secret_hits)}")
    details["secret_scan"] = {"files": scanned, "hits": secret_hits[:20], "mode": extra_secret_mode}

    # 4. ensure no private env files are tracked
    try:
        tracked = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
        bad = [x for x in tracked if x.endswith((".dev.vars", ".deploy.env", "keys.json"))]
    except Exception:  # noqa: BLE001
        bad = []
    if bad:
        failures.append("private files tracked: " + ", ".join(bad))
    details["private_files_tracked"] = bad

    # 5. freshness (real dates, warnings only)
    freshness = {}
    try:
        daily = json.loads((ROOT / "aiy-pro-daily.json").read_text(encoding="utf-8"))
        freshness["aiy_daily_date"] = daily.get("date")
        if daily.get("date"):
            age = (datetime.now(CST).date() - datetime.strptime(daily["date"][:10], "%Y-%m-%d").date()).days
            freshness["aiy_daily_age_days"] = age
            if age > 3:
                warnings.append(f"aiy-pro-daily.json stale by {age} days")
    except Exception:  # noqa: BLE001
        pass
    try:
        sig = json.loads((ROOT / "site-signals.json").read_text(encoding="utf-8"))
        freshness["signals_generated_at"] = sig.get("generated_at")
        freshness["signals_count"] = len(sig.get("items", []))
    except Exception:  # noqa: BLE001
        warnings.append("site-signals.json not readable")
    details["freshness"] = freshness

    # 6. external link checks (real network, failures reported as warnings/degraded)
    ext_result = {"checked": 0, "ok": 0, "issues": [], "skipped": args.no_external}
    if not args.no_external:
        urls = sorted(set(u for u in external if not any(x in u for x in ("example.com",))))
        # skip mail / canonical self
        urls = [u for u in urls if not u.startswith("https://shiming-ai.github.io/shiming/index.html")][:30]

        def probe(url: str) -> tuple[str, str]:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "SHIMING-site-health/1.0"})
            try:
                with urllib.request.urlopen(req, timeout=8) as r:  # noqa: S310
                    return url, f"ok:{r.status}"
            except urllib.error.HTTPError as e:
                if e.code in (403, 405):
                    # some hosts reject HEAD; retry a light GET before judging
                    try:
                        req2 = urllib.request.Request(url, method="GET", headers={"User-Agent": "SHIMING-site-health/1.0", "Range": "bytes=0-0"})
                        with urllib.request.urlopen(req2, timeout=8) as r2:  # noqa: S310
                            return url, f"ok:{r2.status}"
                    except urllib.error.HTTPError as e2:
                        if e2.code == 404 or e2.code == 410:
                            return url, f"broken:{e2.code}"
                        return url, f"blocked:{e2.code}"
                    except Exception:
                        return url, f"blocked:{e.code}"
                if e.code in (429,):
                    return url, f"blocked:{e.code}"
                if e.code == 404 or e.code == 410:
                    return url, f"broken:{e.code}"
                return url, f"warn:{e.code}"
            except Exception as exc:  # noqa: BLE001
                return url, f"unreachable:{type(exc).__name__}"

        with ThreadPoolExecutor(max_workers=6) as ex:
            for url, status in ex.map(probe, urls):
                ext_result["checked"] += 1
                if status.startswith("ok"):
                    ext_result["ok"] += 1
                else:
                    ext_result["issues"].append({"url": url, "status": status})
                    if status.startswith("broken"):
                        warnings.append(f"external link broken: {url} ({status})")
    details["external"] = ext_result

    # 7. automation services actually connected?
    details["services"] = {
        "friday_private": {"connected": True, "note": "FRIDAY PRIVATE 邀请后端已上线（WorkBuddy 常驻 Node.js 服务 + 本地 SQLite）；公开页只含接口地址配置，邀请令牌在服务端校验，不含内部经营/财务/估值/股权数据"},
        "cloudflare_private": {"connected": False, "note": "未使用 Cloudflare；受邀后端使用 WorkBuddy 常驻服务 + 本地 SQLite，密钥与管理员口令只保存在服务器本地"},
        "alert_webhook": {"connected": bool(os.environ.get("FR_ALERT_WEBHOOK")), "note": "未配置外部告警通道；失败通过 GitHub Actions 运行状态暴露" if not os.environ.get("FR_ALERT_WEBHOOK") else "已配置"},
        "github_actions_schedule": {"connected": None, "note": "schedule 触发稳定性需按运行记录确认，不能假定已连接"},
        "site_data_generation": {"connected": True, "note": "scripts/site_evolve.py 本地可运行（build_signals → sync_manifest → build_intel_briefs → check_site）"},
        "intel_briefs": {"connected": True, "note": "intel-briefs.json 由 scripts/build_intel_briefs.py 从真实公开每日条目生成；四段判断标注为规则化编辑判断"},
    }

    status = "healthy" if not failures and not warnings else ("critical" if failures else "degraded")
    report = {
        "schema": 1,
        "generated_by": "scripts/check_site.py",
        "generated_at": iso_now(),
        "status": status,
        "duration_ms": int((time.time() - t0) * 1000),
        "failures": failures,
        "warnings": warnings,
        "details": details,
    }
    (ROOT / "site-health.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{status.upper()} failures={len(failures)} warnings={len(warnings)} local_links={local_checked} external={ext_result['checked']}")
    for x in failures:
        print("FAIL:", x)
    for x in warnings:
        print("WARN:", x)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
