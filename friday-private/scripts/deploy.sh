#!/usr/bin/env bash
# FRIDAY PRIVATE · Cloudflare Worker + D1 一键部署脚本（macOS / Linux）
#
# 用法（在能打开浏览器的电脑终端里执行）：
#   curl -fsSL https://shiming-ai.github.io/shiming/friday-private/scripts/deploy.sh -o ~/fr-deploy.sh
#   bash ~/fr-deploy.sh
#
# 也可以设置环境变量后非交互执行：
#   CLOUDFLARE_API_TOKEN=... CLOUDFLARE_ACCOUNT_ID=... FR_L1=... FR_L2=... bash deploy.sh
#
# 脚本做的事：
#   1) 下载仓库最新 friday-private 源码到 ~/FRIDAY-PRIVATE-deploy（不会改动其他文件）
#   2) 安装 wrangler；未登录时打开浏览器登录 Cloudflare（免费账号即可）
#   3) 创建（或复用）D1 数据库 friday-private，写入 wrangler.toml 的 database_id
#   4) 远程建表（schema.sql）
#   5) 生成管理口令与随机密钥，写入 5 个 Worker Secret（只存在 Cloudflare 与你本机 .deploy.env）
#   6) 部署 Worker，校验线上可用，并生成新的 friday-private.config.js
#
# 费用：Workers 免费计划 100,000 请求/天、D1 免费计划 5M 行读/天 + 100K 行写/天 + 5GB 存储，
#       本邀请管理场景远低于免费额度，不需要绑卡、不需要付费计划。

set -euo pipefail

REPO_TARBALL="${FR_REPO_TARBALL:-https://codeload.github.com/shiming-ai/shiming/tar.gz/refs/heads/main}"
WORK="${FR_DEPLOY_DIR:-$HOME/FRIDAY-PRIVATE-deploy}"
ENVFILE="$WORK/.deploy.env"
INFOFILE="$HOME/FRIDAY-PRIVATE-部署信息.txt"
LOCATION="${FR_D1_LOCATION:-apac}"

say()  { printf '\n\033[1;32m▶ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

need() { command -v "$1" >/dev/null 2>&1 || die "未找到 $1，请先安装。"; }
need curl; need tar; need node; need npm
node -e 'const [a,b]=process.versions.node.split(".").map(Number);process.exit((a>22)||(a===22&&b>=19)?0:1)' || die "需要 Node.js 22.19 或更高版本（当前 $(node -v)）。请到 https://nodejs.org 安装 LTS 后重新打开终端。"

mkdir -p "$WORK"
say "工作目录：$WORK"

# ---------------------------------------------------------------- 1. 取源码
cd "$WORK"
if [ -f "$WORK/friday-private/package.json" ] && [ "${FR_FRESH:-0}" != "1" ]; then
  echo "复用已下载的源码（如需重新下载：FR_FRESH=1 bash $0）"
else
  echo "下载 friday-private 最新源码…"
  rm -rf "$WORK/_dl" && mkdir -p "$WORK/_dl"
  curl -fsSL "$REPO_TARBALL" | tar -xz -C "$WORK/_dl"
  SRC="$(echo "$WORK"/_dl/shiming-*)"
  [ -d "$SRC/friday-private" ] || die "下载内容里没有 friday-private 目录。"
  rm -rf "$WORK/friday-private"
  cp -R "$SRC/friday-private" "$WORK/friday-private"
  rm -rf "$WORK/_dl"
fi
cd "$WORK/friday-private"

# ---------------------------------------------------------------- 2. 安装 wrangler
say "安装 Wrangler（首次约 1–2 分钟）…"
if [ ! -x "$WORK/friday-private/node_modules/.bin/wrangler" ]; then
  npm install --no-audit --no-fund --loglevel=error
fi
WR="$WORK/friday-private/node_modules/.bin/wrangler"
[ -x "$WR" ] || die "Wrangler 安装失败，请检查网络后重试。"
"$WR" --version | head -1

# ---------------------------------------------------------------- 3. 登录 Cloudflare
say "检查 Cloudflare 登录状态…"
if [ -z "${CLOUDFLARE_API_TOKEN:-}" ]; then
  if ! "$WR" whoami >/dev/null 2>&1; then
    echo "即将打开浏览器登录 Cloudflare（免费账号即可，不需要付费计划、不需要绑卡）。"
    echo "如果浏览器没有自动打开，请复制终端里显示的链接到浏览器。"
    "$WR" login
  fi
  "$WR" whoami >/dev/null 2>&1 || die "Cloudflare 登录未完成。请重新运行本脚本并完成浏览器授权。"
fi
echo "Cloudflare 登录正常。"

# ---------------------------------------------------------------- 4. D1 数据库
say "检查 / 创建 D1 数据库 friday-private…"
LIST_JSON="$("$WR" d1 list --json 2>/dev/null || true)"
DB_ID="$(printf '%s' "$LIST_JSON" | node -e '
let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{
  const i=s.indexOf("["); if(i<0) return; let a=[]; try{a=JSON.parse(s.slice(i));}catch(e){}
  const hit=(Array.isArray(a)?a:[]).find(x=>x && x.name==="friday-private");
  if(hit) console.log(hit.uuid||hit.database_id||"");
});')"

if [ -z "$DB_ID" ]; then
  echo "未找到同名数据库，正在创建（区域：$LOCATION）…"
  CREATE_OUT="$("$WR" d1 create friday-private --location "$LOCATION" 2>&1 || true)"
  printf '%s\n' "$CREATE_OUT"
  DB_ID="$(printf '%s' "$CREATE_OUT" | grep -Eo '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}' | head -1 || true)"
  [ -n "$DB_ID" ] || die "D1 创建失败或未解析到 database_id。请把上面的输出发回给 WorkBuddy。"
fi
echo "D1 database_id: $DB_ID"

node -e '
const fs=require("fs"); const p="wrangler.toml"; let s=fs.readFileSync(p,"utf8");
s=s.replace(/database_id\s*=\s*"[^"]*"/, `database_id = "${process.argv[1]}"`);
fs.writeFileSync(p,s);
' "$DB_ID"

say "远程建表（schema.sql）…"
"$WR" d1 execute friday-private --remote --file=./schema.sql --yes >/dev/null

# ---------------------------------------------------------------- 5. 密钥
say "准备管理口令与 Worker 密钥…"
if [ -f "$ENVFILE" ]; then
  # shellcheck disable=SC1090
  . "$ENVFILE"
  echo "复用上次生成的本机密钥文件：$ENVFILE（如需重新生成：删除该文件后重跑）"
fi
rand_pass() { node -e 'const c=require("crypto");const A="ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";let s="";for(const b of c.randomBytes(22))s+=A[b%A.length];console.log(s+"-"+String(c.randomInt(1000,9999)))'; }
if [ -z "${ADMIN_PASS:-}" ]; then
  ADMIN_PASS="$(rand_pass)"
  ADMIN_PASS_HASH="$(node scripts/hash-passphrase.mjs "$ADMIN_PASS")"
fi
if [ -z "${SESSION_SECRET:-}" ] || [ -z "${TOKEN_KEY:-}" ]; then
  GEN="$(node scripts/gen-secrets.mjs)"
  SESSION_SECRET="$(printf '%s\n' "$GEN" | sed -n 's/^SESSION_SECRET=//p')"
  TOKEN_KEY="$(printf '%s\n' "$GEN" | sed -n 's/^TOKEN_KEY=//p')"
fi

if [ -z "${FR_L1:-}" ] || [ -z "${FR_L2:-}" ]; then
  echo
  echo "请输入当前 FRIDAY ROOM 访问码（只用于写入 Cloudflare Secret，不会出现在脚本或仓库里）。"
  echo "L1 / L2 请从你的《访问码与链接》私有文件复制；输入时不显示字符。"
  [ -n "${FR_L1:-}" ] || { read -r -s -p "L1 访问码（形如 XXXX-XXXX-XXXX-XXXX-XXXX）: " FR_L1; echo; }
  [ -n "${FR_L2:-}" ] || { read -r -s -p "L2 授权码（形如 L2-XXXX-…）: " FR_L2; echo; }
fi
FR_L1="$(printf '%s' "$FR_L1" | tr -d '[:space:]' | tr 'a-z' 'A-Z')"
FR_L2="$(printf '%s' "$FR_L2" | tr -d '[:space:]' | tr 'a-z' 'A-Z')"
[ -n "$FR_L1" ] && [ -n "$FR_L2" ] || die "L1 / L2 不能为空。"

umask 077
cat > "$ENVFILE" <<EOF
ADMIN_PASS='$ADMIN_PASS'
ADMIN_PASS_HASH='$ADMIN_PASS_HASH'
SESSION_SECRET='$SESSION_SECRET'
TOKEN_KEY='$TOKEN_KEY'
FR_L1='$FR_L1'
FR_L2='$FR_L2'
EOF
umask 022

say "写入 5 个 Worker Secret…"
printf '%s' "$ADMIN_PASS_HASH" | "$WR" secret put ADMIN_PASS_HASH >/dev/null
printf '%s' "$SESSION_SECRET"  | "$WR" secret put SESSION_SECRET  >/dev/null
printf '%s' "$TOKEN_KEY"       | "$WR" secret put TOKEN_KEY       >/dev/null
printf '%s' "$FR_L1"           | "$WR" secret put L1_CODE         >/dev/null
printf '%s' "$FR_L2"           | "$WR" secret put L2_CODE         >/dev/null
echo "5 个 Secret 已写入。"

# ---------------------------------------------------------------- 6. 部署
say "部署 Worker…"
DEPLOY_LOG="$WORK/deploy.log"
"$WR" deploy 2>&1 | tee "$DEPLOY_LOG"
URL="$(grep -Eo 'https://[A-Za-z0-9.-]+\.workers\.dev' "$DEPLOY_LOG" | head -1 || true)"
[ -n "$URL" ] || die "部署输出里没有找到 workers.dev 地址。请把上面输出发回给 WorkBuddy。"

say "线上自检…"
CODE_PRIVATE="$(curl -sS -m 10 -o /dev/null -w '%{http_code}' "$URL/private" || true)"
BODY_BAD="$(curl -sS -m 10 -X POST -H 'Content-Type: application/json' -H 'Origin: https://shiming-ai.github.io' -d '{"token":"fpi_invalid_invalid_invalid0000","sid":"deploycheck01"}' "$URL/api/invite/session" || true)"
PREFLIGHT="$(curl -sS -m 10 -o /dev/null -w '%{http_code}' -X OPTIONS -H 'Origin: https://shiming-ai.github.io' -H 'Access-Control-Request-Method: POST' "$URL/api/invite/session" || true)"
echo "管理页 /private HTTP $CODE_PRIVATE"
echo "无效令牌校验返回：$BODY_BAD"
[ "$CODE_PRIVATE" = "200" ] || warn "管理页返回 $CODE_PRIVATE（稍等 10 秒后可重试访问）"
printf '%s' "$BODY_BAD" | grep -q '"invalid"' || warn "无效令牌响应不是预期的 invalid，请把这段发回给 WorkBuddy。"
[ "$PREFLIGHT" = "204" ] || warn "来源预检返回 $PREFLIGHT（稍后可在线上验收里复查）。"

cat > "$WORK/friday-private.config.js" <<EOF
// FRIDAY PRIVATE · 访客 API 地址（由 deploy.sh 自动生成，2026-12-17）
window.FR_PRIVATE_API = '$URL';
EOF

cat > "$INFOFILE" <<EOF
FRIDAY PRIVATE · 部署信息（请只保存在自己电脑，不要发到公开仓库）
生成时间：$(date '+%Y-%m-%d %H:%M:%S')

Worker 地址：$URL
创始人管理页：$URL/private
管理口令：$ADMIN_PASS
D1 database_id：$DB_ID
L1 访问码（已写入 Secret）：$FR_L1
L2 授权码（已写入 Secret）：$FR_L2
本机密钥文件：$ENVFILE
配置片段：$WORK/friday-private.config.js

下一步：
1. 把 Worker 地址（$URL）发回给 WorkBuddy，由后台更新线上 friday-private.config.js 并做真实线上验收。
2. 或自行把 $WORK/friday-private.config.js 覆盖仓库同名文件并推送。
3. 以后轮换 L1/L2 访问码时，需要同步执行：
   npx wrangler secret put L1_CODE   （在 $WORK/friday-private 目录）
   npx wrangler secret put L2_CODE
EOF
chmod 600 "$INFOFILE"

say "部署完成"
echo "Worker 地址：$URL"
echo "管理页：$URL/private"
echo "管理口令：$ADMIN_PASS  （已保存到 $INFOFILE）"
echo
echo "请把 Worker 地址发回给 WorkBuddy，由我更新线上配置并完成真实线上验收；"
echo "也可以直接打开管理页登录，确认能正常生成邀请。"
