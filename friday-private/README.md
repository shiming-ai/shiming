# FRIDAY PRIVATE · 创始人专属邀请管理

FRIDAY ROOM 4.3 的**附加层**：给不同投资人、代理商、渠道合伙人、商业伙伴生成独立邀请链接，并在一个手机可用的私密页面查看访问与关注点。

- **不改 FRIDAY ROOM**：`app.js` / `app.css` / 4.3 应用与 L1/L2 加密数据原样保留；只在门厅 `friday-room.html` 增加 `#i=<随机令牌>` 的邀请进入与最小化统计。
- **不改个人官网**：`index.html` 未改动；没有新增任何公开导航入口。
- **零新增预算**：Cloudflare Workers Free（10 万请求/天）+ D1 Free（500 万行读/天、10 万行写/天、5 GB 存储）即可支撑小规模合作邀请。超过免费额度才需要 Workers Paid（$5/月起）。
- **为什么不能用 GitHub Pages 单独完成**：静态托管没有服务端，无法跨设备记录访问、无法校验有效期、也无法单独撤销某个链接。因此记录与鉴权放在 Cloudflare Worker + D1，GitHub Pages 只继续托管静态门厅。

## 工作方式

```
邀请链接 https://shiming-ai.github.io/shiming/friday-room.html#i=fpi_xxx
        │
        ├─ 门厅把随机令牌 POST 给 Worker /api/invite/session
        │     Worker 校验：令牌哈希存在？未撤销？未过期？→ 返回 L1 访问码（及按权限的 L2 码）
        │
        ├─ 浏览器本地解密并打开现有 FRIDAY ROOM（无需注册、无需填问卷）
        │     地址栏 #i= 立即清除；不把 L1 码写入 sessionStorage
        │
        └─ 页面浏览 / 打开测算 / 解锁 L2 / 复制联系方式 → 事件上报（只上报行为，不采集身份）
              每 20 秒心跳：累计停留时长 + 服务端复查是否被撤销/过期（失效会立即锁回门厅）
```

创始人端：`https://<你的 Worker 域名>/private`，由 Worker 直接提供页面与接口，D1 存记录，密钥全部通过 Wrangler secrets 管理，不在仓库中。

## 目录

```
friday-private/
  wrangler.toml            Worker + D1 绑定与公开配置（不含密钥）
  schema.sql               D1 表结构（invites / sessions / events / views）
  src/worker.js            API + 鉴权 + 管理页路由
  src/admin.js             管理页（单页，移动端优先）
  scripts/hash-passphrase.mjs  生成 ADMIN_PASS_HASH
  scripts/gen-secrets.mjs      生成 SESSION_SECRET / TOKEN_KEY
  .dev.vars.example        本地开发环境变量模板（复制为 .dev.vars，不提交）
  .gitignore
  package.json
```

## 首次部署（需要你自己的 Cloudflare 账号，约 3 分钟）

### 方式一：一键脚本（推荐）

在能打开浏览器的电脑（macOS / Linux 终端）执行。**环境要求：Node.js ≥ 22.19（含 npm）**；macOS 自带 `bash`、`curl`、`tar` 即可，脚本不使用 `sudo`、不改系统目录。先在终端确认：

```bash
node -v    # 需 ≥ v22.19.0；若未安装或版本过低，到 https://nodejs.org 安装 LTS 后重开终端
npm -v
```

然后：

```bash
curl -fsSL https://shiming-ai.github.io/shiming/friday-private/scripts/deploy.sh -o ~/fr-deploy.sh
# 先核对 SHA-256 并通读脚本，再执行（见 部署脚本审查报告.md）
bash ~/fr-deploy.sh
```

脚本会自动：下载最新 `friday-private` 源码 → 安装 Wrangler → 打开浏览器登录 Cloudflare（免费账号即可）→ 创建 D1 并建表 → 生成管理口令与随机密钥并写入 5 个 Secret（L1/L2 访问码由终端隐藏输入）→ 部署 → 自检 → 输出 Worker 地址与 `friday-private.config.js`。部署信息保存在 `~/FRIDAY-PRIVATE-部署信息.txt`（600 权限），密钥保存在 `~/FRIDAY-PRIVATE-deploy/.deploy.env`，都不进入仓库。

### 方式二：手动步骤


在 `friday-private/` 目录执行：

```bash
npm install
npx wrangler login                       # 或设置 CLOUDFLARE_API_TOKEN

# 1) 创建 D1 数据库，把输出的 database_id 填进 wrangler.toml
npx wrangler d1 create friday-private

# 2) 建表（远程）
npx wrangler d1 execute friday-private --remote --file=./schema.sql

# 3) 生成并写入 5 个密钥（值只在终端显示，不进入仓库）
node scripts/gen-secrets.mjs             # 得到 SESSION_SECRET 与 TOKEN_KEY
node scripts/hash-passphrase.mjs '你的长管理口令'   # 得到 ADMIN_PASS_HASH
npx wrangler secret put ADMIN_PASS_HASH
npx wrangler secret put SESSION_SECRET
npx wrangler secret put TOKEN_KEY
npx wrangler secret put L1_CODE          # 当前 FRIDAY ROOM L1 访问码（私有资料 keys.json）
npx wrangler secret put L2_CODE          # 当前 L2 授权码

# 4) 部署
npx wrangler deploy
```

部署后：

1. 打开 `https://friday-private.<你的子域>.workers.dev/private`，用管理口令登录，确认能生成邀请。
2. 编辑仓库根目录 `friday-private.config.js`，把 Worker 地址填进去（不要带末尾斜杠）：
   ```js
   window.FR_PRIVATE_API = 'https://friday-private.<你的子域>.workers.dev';
   ```
   提交并推送到 `main`，等 GitHub Pages 更新。
3. 在管理页生成第一条测试邀请，用**手机和电脑各打开一次**，确认管理页记录到访问次数、设备、产品、停留时长与撤销效果。
4. 确认 `wrangler.toml` 的 `ALLOWED_ORIGINS` 包含 `https://shiming-ai.github.io`（默认已包含）；本地测试来源可按需保留或删除。

> 以后用 `build_room.py --new-l1 / --new-l2` 轮换访问码后，记得同步更新 Worker 的两个密钥（`npx wrangler secret put L1_CODE`、`L2_CODE`），否则旧邀请链接会换到旧访问码（旧码已失效 → 邀请会解不开）。更新 secret 后立即生效，无需改代码。

## 创始人端使用

- 打开 `/private` 登录（会话 Cookie 为 HttpOnly + SameSite=Strict，12 小时有效）。
- 「生成独立邀请链接」：填备注（仅自己可见）、类型、授权范围（L1 基础 / L1 + L2 深度资料）、有效期（1/3/7/14/30 天）。
- 每条记录显示：访问次数（按浏览器会话计，刷新不重复）、首次/最近访问、停留时长（约值）、手机/桌面、查看过的产品与合作方向、是否打开测算 / 查看 L2 / 复制联系方式、链接打开次数、状态（未打开 / 已打开未进入 / 已进入 / 已过期 / 已撤销）、最近动态时间线。
- 「撤销邀请」需二次确认；撤销后新打开与在线会话（20 秒内）都会失效。

## 安全与隐私边界（请务必知道）

- **身份未验证**：邀请链接是「持有即访问」的凭证，记录的是链接访问者的行为，不能证明屏幕前是谁；链接被转发时多人共用一条记录（管理页显示访问次数与设备数，可据此发现异常）。
- **撤销的范围**：撤销会阻止用该链接重新换取访问码，并让在线会话在一个心跳（≤20 秒）内退出；但已经解密并保存了页面或访问码的人无法被远程收回。需要彻底作废时，请用 `build_room.py --new-l1` 轮换 L1（同时更新 Worker 的 `L1_CODE`），并重新生成邀请。
- **L2 权限**：`L1 + L2` 邀请会在进入时自动解锁 L2；只授权 L1 的邀请不会拿到 L2 码，仍可在 L2 框手动输入 L2 授权码。
- **采集范围**：链接打开/进入时间、页面路径、可见停留时长（20 秒心跳，约值）、测算/L2/复制动作、设备粗分类（手机/桌面）。**不采集**姓名、邮箱、手机号、IP、User-Agent、精确设备信息，不使用跨站 Cookie 或设备指纹；访客端只用 `sessionStorage` 的随机会话 ID（关闭标签页即失效）。访问前门厅会显示一行简洁隐私告知。
- **统计口径**：事件由浏览器上报、服务端校验令牌与字段并限制长度；用于了解关注点，不作为计费或身份证明。心跳约每人每小时 180 次 D1 写入，免费额度下可支撑每天数百个活跃会话小时；如邀请规模明显扩大，可把 `friday-room.html` 的心跳间隔调大或升级 Workers Paid。
- **管理安全**：口令只存 PBKDF2 哈希；登录失败按 IP 在隔离实例内存中限流（8 次/10 分钟，不落库）；管理页有严格 CSP、禁止被嵌入。建议使用 16 位以上随机口令；如需更强保护，可在 Cloudflare 侧再叠加 Access / WAF。
- **令牌存储**：D1 只存令牌 SHA-256 哈希与 AES-GCM 密文，明文令牌只在创始人页面解密显示；仓库、日志与 URL 之外不出现明文令牌（访客 URL 的 `#i=` 在进入后立即清除）。

## 本地开发 / 验收

```bash
cp .dev.vars.example .dev.vars   # 填入本地测试口令哈希、随机密钥、当前 L1/L2
npm install
npx wrangler d1 execute friday-private --local --file=./schema.sql
npx wrangler dev --ip 127.0.0.1 --port 8787
```

把仓库静态页复制到本地静态服务（如 `python3 -m http.server 8916`），并在本地副本的 `friday-private.config.js` 里把 `FR_PRIVATE_API` 指向 `http://127.0.0.1:8787`。完整端到端验收脚本与结果见交付目录 `FRIDAY-PRIVATE/验收记录.md`。

## 4.3 最终整合补充（2026-12-17）

- **主动合作意向**：访客在 `#/contact` 可自愿多选「希望合作的方向」与「可提供的资源」，并可写一句补充；通过专属邀请进入时显示「提交给创始人」，内容与当前邀请记录关联，仅创始人可见。全部可跳过，不强制填写；资源信息为访客自述，管理页标注「访客自述 · 待核实」。
- **新增数据表**：`intents`（`invite_id`, `sid`, `topics`, `resources`, `topic`, `note`, `name`, `ts`）；已有 D1 需重新执行一次 `schema.sql`（`CREATE TABLE IF NOT EXISTS`，不会影响已有数据）。
- **管理页**：每张邀请卡新增「主动意向」区块，直接显示提交时间、称呼（未填显示未留称呼）、勾选方向与资源、想了解的产品/方向、补充说明；最近动态时间线新增「提交合作意向与资源」事件；筛选标签新增「主动意向」。
- **隐私告知**：更新为「仅记录浏览页面、停留时长、是否复制联系方式与你主动提交的合作意向；全部可跳过，不采集设备指纹」。不新增 IP、UA、指纹采集。
- **接口**：新增 `POST /api/invite/intent`（校验邀请令牌、有效期、字段白名单与长度，单邀请最多 30 条）；其余接口不变。仍为本地验收，尚未部署到线上 Cloudflare。
