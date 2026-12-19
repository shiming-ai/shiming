#!/usr/bin/env python3
"""One-command site evolution pipeline (real run, logged, retried, rollback-safe).

Steps:
  1. scripts/build_signals.py      -> site-signals.json
  2. scripts/sync_manifest.py      -> site-manifest.json (reconciles product versions)
  3. scripts/build_intel_briefs.py -> intel-briefs.json (from real public daily items)
  4. scripts/check_site.py         -> site-health.json

Writes automation-status.json and appends automation.log. On a hard step failure
after retries, restores the previous copies of all generated/synced files.

This script does NOT schedule itself. Scheduling is done by the existing
WorkBuddy timed task and/or GitHub Actions workflow — whether those actually
ran is recorded from real runs, never faked here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CST = timezone(timedelta(hours=8))
STATUS = ROOT / "automation-status.json"
LOG = ROOT / "automation.log"
SNAPSHOT = [
    "site-signals.json", "site-manifest.json", "intel-briefs.json", "site-health.json",
    "public-products.json", "aiy-pro-stats.json", "aiy-pro-daily.json",
]


def now_cst() -> str:
    return datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S +08:00")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else ""


def run_step(name: str, cmd: list[str], retries: int) -> dict:
    attempts: list[dict] = []
    t0 = time.time()
    ok = False
    for i in range(1, retries + 1):
        a0 = time.time()
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=180)
        attempt = {
            "attempt": i,
            "returncode": proc.returncode,
            "duration_ms": round((time.time() - a0) * 1000),
            "stdout": (proc.stdout or "").strip()[-800:],
            "stderr": (proc.stderr or "").strip()[-800:],
        }
        attempts.append(attempt)
        if proc.returncode == 0:
            ok = True
            break
        time.sleep(0.4)
    display_cmd = " ".join(["python3", *cmd[1:]]) if cmd and Path(cmd[0]).name.lower().startswith("python") else " ".join(cmd)
    return {
        "name": name,
        "command": display_cmd,
        "ok": ok,
        "attempts": len(attempts),
        "duration_ms": round((time.time() - t0) * 1000),
        "log": attempts,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--external", action="store_true", help="also probe external links in health check")
    ap.add_argument("--retries", type=int, default=2)
    args = ap.parse_args()

    before = {f: (ROOT / f).read_bytes() if (ROOT / f).exists() else None for f in SNAPSHOT}
    py = sys.executable
    steps_spec = [
        ("build_signals", [py, "scripts/build_signals.py"]),
        ("sync_manifest", [py, "scripts/sync_manifest.py"]),
        ("build_intel_briefs", [py, "scripts/build_intel_briefs.py"]),
        ("check_site", [py, "scripts/check_site.py"] + ([] if args.external else ["--no-external"])),
    ]
    steps = []
    rolled_back = False
    for name, cmd in steps_spec:
        res = run_step(name, cmd, max(1, args.retries))
        steps.append(res)
        if not res["ok"]:
            # restore all tracked outputs to the last known good state
            for f, content in before.items():
                p = ROOT / f
                if content is None:
                    if p.exists():
                        p.unlink()
                else:
                    p.write_bytes(content)
            rolled_back = True
            break

    health_status = "unknown"
    try:
        health_status = json.loads((ROOT / "site-health.json").read_text(encoding="utf-8")).get("status", "unknown")
    except Exception:  # noqa: BLE001
        pass

    all_ok = all(s["ok"] for s in steps) and len(steps) == len(steps_spec)
    overall = "failed" if not all_ok else ("healthy" if health_status == "healthy" else "degraded")
    status = {
        "schema": 1,
        "generated_by": "scripts/site_evolve.py",
        "ran_at": now_cst(),
        "mode": "site_evolve",
        "offline_health_check": not args.external,
        "overall": overall,
        "rolled_back": rolled_back,
        "health_status": health_status,
        "steps": steps,
        "outputs": {f: {"exists": (ROOT / f).exists(), "sha256_16": sha256(ROOT / f)} for f in SNAPSHOT},
        "schedule": {
            "primary": "WorkBuddy 定时任务：每日 07:00 / 12:05 / 19:05（北京时间）",
            "fallback": "GitHub Actions site-evolve.yml：支持手动 workflow_dispatch；schedule 曾实测未触发，不作为唯一依赖",
            "note": "本脚本不会自行建立定时调度；是否按时运行以外部调度器的真实执行记录为准。",
        },
    }
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    record = {
        "at": status["ran_at"], "overall": overall, "health": health_status,
        "rolled_back": rolled_back,
        "steps": [{"name": s["name"], "ok": s["ok"], "attempts": s["attempts"], "ms": s["duration_ms"]} for s in steps],
    }
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"SITE_EVOLVE {overall} health={health_status} rolled_back={rolled_back} steps={len(steps)}/{len(steps_spec)}")
    for s in steps:
        print(f"  {'OK ' if s['ok'] else 'FAIL'} {s['name']} attempts={s['attempts']} {s['duration_ms']}ms")
        if not s["ok"]:
            print("   ", (s["log"][-1].get("stderr") or s["log"][-1].get("stdout") or "")[:400])
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
