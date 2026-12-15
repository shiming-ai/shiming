# SHIMING 个人官网

- 页面入口：`index.html`
- 在线地址：https://shiming-ai.github.io/shiming/

## 日常更新（不用改 HTML）

只需编辑 `public-products.json`，提交后 GitHub Pages 会在 1 分钟内自动重建，页面读取到新内容。

字段说明：

| 字段 | 说明 |
|---|---|
| `id` | 已有卡片：`hunt`（猎虫）、`xhs`（小红书工作台）；新产品用小写字母+连字符 |
| `status` | `research` 研发中 / `beta` 公开测试 / `live` 已上线 / `paused` 暂停开放 / `concept` 探索中 |
| `title` | 标题（≤100 字） |
| `summary` | 卡片一句话说明（≤240 字） |
| `detail` | 点开弹窗里的详细说明（≤2000 字） |
| `version` | 版本号，如 `V1.6.0` |
| `updated` | 更新日期 `YYYY-MM-DD`，页面顶部"最近更新"取最大值 |
| `demo_url` / `buy_url` | 仅 `beta`/`live` 显示按钮；仅支持 https；`buy_url` 仅 `live` 显示 |
| `image` / `image_caption` | 可选。封面换成 `assets/xxx.png|jpg|webp` 并配说明；不改图时留空 |
| `selected` | `xhs` 专用，`true` 时保留 FRIDAY SELECT 标记 |

## 新增一个作品卡片

1. 把封面图放进 `assets/`，例如 `assets/newprod.png`
2. 在 `public-products.json` 的 `products` 里追加一条：`id`、`status`、`title`、`summary`、`detail`、`image`、`image_caption` 必填
3. 提交后自动出现在「更多探索 / 公开更新」区域

## 注意

- JSON 写错（字段缺失、长度超限、非 https 链接）会导致整份快照被忽略，页面退回内置版本；改完可在页面顶部看"最近更新"日期是否变化来确认。
- 不要直接删掉 `schema: 1`。

## AI 变现日报（每日 3 次自动更新）

页面「精选作品」和「我的事业品牌」之间的折叠条 `AI 变现日报` 读取根目录的 `ai-money-notes.json`。
该文件由 GitHub Actions 每天 07:00 / 12:00 / 19:00（北京时间）自动重新生成并提交，不需要人工操作。

- 工作流：`.github/workflows/update-notes.yml`（支持在 Actions 页手动点 Run workflow）
- 脚本：`scripts/update_money_notes.py`（仅用 Python 标准库）
  - 抓取近 30 小时：量子位、IT之家、极客公园、爱范儿、少数派（RSS）＋ Hacker News、GitHub Trending、Product Hunt
  - 交给 GitHub Models（`openai/gpt-4o-mini`，Actions 内置 `GITHUB_TOKEN`，需 `permissions: models: read`）归纳成：主赛道一句 + 热点 5 条（事件 / 事实 / → 机会）+ 玩法 4-6 条（难度 / 怎么做 / 成本账）
  - LLM 不可用时降级为规则摘要（仍有 5 条热点，但没有「机会」和玩法），不中断更新
  - 全部候选为空时以非零状态退出、不覆盖旧文件
- 数据：`ai-money-notes.json`（schema 2：`issue`、`slot`、`date`、`updated_at`、`lead`、`hot[]`、`plays[]`、`sources[]`、`seen[]`）
  - `issue` 每次运行 +1；`seen` 记录最近用过的链接，避免同一篇在早/午/晚重复出现
  - 前端同时兼容旧的 schema 1（`items[]`）
- 降级：LLM 不可用时输出规则摘要（`mode: rules`）；JSON 缺失或格式错误时页面隐藏整个折叠条
- 想启用「→ 机会」解读：在仓库 Secrets 加 `LLM_API_KEY`（DeepSeek，默认 `deepseek-flash` / `https://api.deepseek.com/chat/completions`，可用 Variables `LLM_URL`、`LLM_MODEL` 改）
- 外部代写（无 key 时）：`python3 scripts/update_money_notes.py --candidates cands.json` 导出候选 → 写草稿 `draft.json`（`lead` / `hot[{src,title,detail,chance}]` / `plays[{src,level,title,body,cost}]`，`src` 是候选编号）→ `python3 scripts/update_money_notes.py --draft draft.json cands.json ai-money-notes.json` 写回
- 想改筛选规则、来源或提示词，只改脚本即可，页面不用动


## HUNT BUG 生命系统（八只猎虫 + 情报虫）

- 八只猎虫：保留原「猎虫 HUNT BUG」区块；`侦察虫` 仍打开设计实验室 `#living-lab`，其余七只点击会滚到各自对应的内容区并在上方显示一句职责说明
- 第九只「情报虫」：`index.html` 里的 `<script id="bugs-js">` 用 Canvas 程序化绘制（分节身体、六足交替步态、触角/眼睛独立运动），按 `dormant → observe → patrol / curious / hide / sleep / alert` 状态机在 section 顶部留白处活动，不遮挡正文
- 状态数据：读取 `ai-money-notes.json` 渲染出的 `#notes` 区块；有当日情报时体型 +12%、触角微光、带「第 N 期 · 点开看」徽标
- 点击情报虫（或「评论虫」）打开 `#intel-center`（AI营 商业情报中心），把 `#notes-box` 临时移入弹层，关闭后还原；`index.html` 里的 `#pro-dialog` 仍为 AI营 Pro 产品入口
- 降级：`prefers-reduced-motion` / `save-data` 下不生成情报虫，页面保持原日报折叠条与「评论虫」入口可用

### 虫群通讯网 HUNT NET

- 统一事件总线 `window.__huntNet`：`emit('call'|'intel:new', …)`，单个监听失败不影响其它虫
- 分区在岗：滚动到内容区时，负责该区的猎虫标签亮起（`bug-on`，同一时刻只亮一只）
- 虫间传讯：点击一只虫，左右相邻两只收到一次信号（`bug-echo`）；日报情报更新时从侦察虫依次传到评论虫（`bug-signal`，130ms 间隔）
- 产品更新：`public-products.json` 的 `updated` 晚于上次访问记录时，对应产品虫提醒一次（`localStorage.shiming_pro_seen`）
- 图片去重：两处预览图改为复用项目卡片图（`img[data-copy]` + `<script id="img-alias">`），首页体积约 −345KB
- 入口栏「我在做什么？」指向 `#now`

### 产品数字单一数据源

- `aiy-pro-stats.json`：AI营 Pro 的模块 / 课程 / 玩法 / 工具 / 案例数量与 `updated` 日期、`roadmap` 三条预告文案
- 首页 `#pro` 产品条、`#pro-dialog` 弹层、`intro.html` 一页介绍在打开时读取该文件并同步数字；读取失败时保留 HTML 里的默认值
- 内容增加时只改这一个 JSON（`stats` / `updated`），两处页面会自动跟上
- `intro.html` 页脚有折叠彩蛋（下一步：在研 / 共创 / 投资），PDF 版仅保留 NEXT 预告条

### 海外合作入口

- 首页联系区新增邮箱 `shim16506@gmail.com`（海外业务 / 全球发行），点击可 `mailto:`，带复制按钮；文案标注 `OVERSEAS`
- 首页「渠道与出海」入口点击后，联系区提示改为走邮箱；`intro.html` 的联系区、NEXT 预告（GLOBAL）与彩蛋同步露出海外业务
- `aiy-pro-stats.json` 的 `roadmap.global` 控制 `intro.html` 的 GLOBAL 文案

### 开发工作台（dev.html）

- 地址：`/dev.html`（首页页脚有「开发工作台」入口）
- 数据单一来源：`dev-status.json`
  - `version` / `updated`：版本号与更新时间
  - `streams[]`：整体进度条（`name` / `pct` / `note`）
  - `now[]`：正在做（`title` / `desc` / `pct` / `eta`）
  - `next[]`：接下来（`title` / `desc`）
  - `shipped[]`：最近上线（`date` / `title` / `desc`）
- 更新方式：改 `dev-status.json` → 提交推送；页面打开时自动读取，进度条宽度按 `pct` 渲染
- 页面只读该 JSON，无后端、无统计、无第三方依赖
