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
目标是由 GitHub Actions 每天 07:00 / 12:00 / 19:00（北京时间）自动生成并提交。
**2026-12-15 核验记录**：当日 3 期内容为 WorkBuddy 定时任务生成的 `mode: draft`（AI 辅助整理）；手动触发（workflow_dispatch）验证了生成 → 降级 → 保护/提交 → Pages 部署链路；GitHub Models 返回 `text/plain OK`（非 JSON），脚本已改为明确识别并记录该错误、按设计降级为规则摘要。

**GitHub Actions `schedule` 实测结论（2026-12-15 21:16–22:04 北京时间）**：在默认分支 main 临时加入 13:23 UTC 一次性 cron + 极简探针（13:40 UTC 一次性，再改每 5 分钟），共等待约 48 分钟，`schedule` 事件运行记录始终为 0（13:50 / 13:55 / 14:00 三个周期均未触发）。已确认仓库非 fork、未归档、Actions enabled、workflow state=active、YAML 有效、手动 dispatch 正常、GitHub Status 全绿，因此属于平台调度侧未投递，不可依赖。临时 cron 与 `cron-probe.yml` 已清理（提交 `143974d`）；当前自动更新主方案为 WorkBuddy 07:00、12:05、19:05 定时任务，Actions 仅作为手动触发兜底。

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


## HUNT BUG 生命系统 · SHIMING. LIFE 2.0（八只猎虫 + 情报虫）

### 八只猎虫（独立行为 + 页面事件职责）

- 保留原「猎虫 HUNT BUG」区块与 8 个角色；`侦察虫` 仍打开设计实验室 `#living-lab`
- 每只猎虫有独立运动签名与工作姿态（侦察扫描 / 分析摆头 / 鉴真点头 / 渠道起伏 / 评论倾听 / 电商轻跳 / 销售前倾 / 跟进摆动），由同一 rAF 驱动，低干扰
- 页面事件驱动：分区在岗（滚动）、日报到达、公开产品更新、复制联系方式、悬停/点击合作与体验入口、隐藏实验等，会触发对应猎虫响应
- 移动端暂停（`暂停动画`）会同时冻结猎虫与 HUNT NET 调度；`prefers-reduced-motion` 下保持静态展示

### HUNT NET 2.0（官网行为模拟）

- 状态行 + 可展开「协作记录」：展示任务事件、虫间消息、职责匹配、协同反馈、活动调度与冲突避免（同一时刻仅 1 个任务；角色忙 / 冷却中不会被重复派单；同类型任务去重）
- 任务文案读取真实页面事实（内容区块数、公开外链数、日报条数、作品卡片数、联系入口数），但**明确标注为官网行为模拟，不代表真实获客系统在运行或真实获客效果**
- 事件入口：`window.__huntNet.snapshot()` 可查看当前任务、队列、忙碌状态与最近日志；`enqueue(task)` 可挂新任务

### 第九只情报虫（独立物种）

- 俯视 Canvas 软体：9 节连续显现的躯干、交替三足步态与足部世界落点、惯性转向、触角感知指针、试探轻触、躲藏、休眠、夜间更安静
- 二维活动带：只在 section 顶部留白区域内取二维目标点，不再沿固定横线来回；当「猎虫」区块在视口内时不出现，避免 9 只虫同时占屏
- 连续成长：`0.2 → 0.42 → 0.64 → 0.86 → 1.0`，幼虫（浅色、5 节、无翅）→ 若虫（翅芽）→ 成虫（鞘翅、背纹、更大体型）；新情报到来触发蜕壳动画
- 点击转场：虫体蜷缩成种子 → 商业情报中心面板从种子形变展开（FLIP 缩放 + 圆角 + 内容淡入）；关闭时面板收拢回原位，虫体反向舒展恢复，随后离开
- 本地匿名记忆（`localStorage.shiming_life_v2`）：已发现彩蛋、已读日报期号、未读 key、上次访问版本、访问次数；无账号、无上报
- **仅在真正未读新情报时**触发成长与「第 N 期 · 新情报」徽标；已读后刷新不再提示、不再成长
- 降级：`prefers-reduced-motion` 下显示静态情报虫（可点击打开情报中心）；`save-data` 下关闭主动画

### 公开数字口径（2026-12-15 核对）

- 已核对：AI营 Pro v7.0 源码中 40 个模块目录 / 232 章 Markdown / 100 个 playbook 玩法 / 300 个工具条目 / 300 条提示词
- 案例库 `10,000` 的构成为 `251` 条精选条目 + `9,749` 条结构化范式（`caselib.json.meta`），页面已标注「含范式」及构成，不再作为 10,000 条真实经营样本宣传
- 日报来源为公开 RSS / Hacker News / GitHub Trending / Product Hunt，每条热点与玩法均带来源与原始链接；每日 3 次「自动更新并上线」口径已在 `intro.html` 改为「定时更新目标（以官网实际发布为准）」，`#notes-mode` 会按实际 `mode` 显示（草稿 / 规则降级 / 模型生成）

### 图片去重

- 首页两处预览图改为复用项目卡片图（`img[data-copy]` + `<script id="img-alias">`），首页体积约 −345KB

### 产品数字单一数据源

- `aiy-pro-stats.json`：数量、`updated` 日期、`roadmap` 预告文案与案例口径说明
- 首页 `#pro` 产品条、`#pro-dialog` 弹层、`intro.html` 一页介绍打开时读取并同步；读取失败时保留 HTML 默认值

### 海外合作入口

- 首页联系区邮箱 `shim16506@gmail.com`（海外业务 / 全球发行），`mailto:` + 复制按钮，标注 `OVERSEAS`
- `intro.html` 联系区、NEXT 预告（GLOBAL）与彩蛋同步露出海外业务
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

## AI营 Pro · 每日动态（2026-12-15 上线）

- `scripts/update_aiy_daily.py`：按北京时间日期确定性轮换「今日玩法 / 今日变现任务 / 今日机会雷达 / 今日热榜 / 今日案例 / 今日工具」，并同步当天 `ai-money-notes.json` 的头条情报，输出根目录 `aiy-pro-daily.json`（含近 7 天更新记录 `history`）
- 内容池：`scripts/aiy_pro_pool.json`（来自 AI营 Pro v7.0 内容库：100 玩法 / 6 机会 / 10 热榜 / 16 案例 / 300 工具，另含 8 条每日变现任务）
- 自动更新：`.github/workflows/update-notes.yml` 每天 3 个时段（北京 07:00 / 12:00 / 19:00）在生成日报后运行该脚本并一起提交；WorkBuddy 定时任务（早 07:00 / 午 12:05 / 晚 19:05）也会运行后提交
- 页面：首页 AI营 Pro 产品条显示「今日已更新 · 今日推荐玩法 / 今日情报条数」；产品弹层新增「TODAY」动态面板（玩法、任务、机会、热榜、情报、案例、工具、更新历史）；`intro.html` 同步一行今日更新；`aiy-pro-stats.json` 仍是规模数字的唯一数据源

## HUNT BUG SECRET LIFE「猎虫秘密生活」（2026-12-15 上线）

- 八只猎虫各有独立性格、专属台词、自然动作、隐藏秘密与每日彩蛋；第九只情报虫保持独立，不加入八虫阵列、不参与该气泡系统
- 进入 `#hunt-motion` 区域后，今日主推虫会主动互动（抬头 / 观察 / 摆触角），在虫子上方出现轻量文字气泡；同一时间只显示一条，会话最多自动出现 6 次，间隔约 30–45 秒，`prefers-reduced-motion`、`save-data`、暂停动画、弹层打开时不再自动出现
- 点击任意猎虫：先播放性格反应（惊讶 / 害羞 / 慌张 + 台词），随后展开原有入口——侦察虫打开隐藏设计实验室、评论虫打开 AI营 商业情报中心；其余六只展开底部秘密卡片并保留原有「滚动到职责区域」行为
- 秘密卡片非模态、无遮罩、不锁滚动、可关闭、约 14 秒自动收起（悬停 / 聚焦暂停计时），不自动播放声音
- 每日轮换：以本地日期哈希决定今日主推虫、主动台词、反应台词、虫间调侃与卡片自白；秘密正文优先引用官网真实公开 JSON（`aiy-pro-daily.json` 今日玩法/雷达/工具/案例、`ai-money-notes.json` 期号与头条来源、`dev-status.json` 最近更新），不可用时回落到本地日期轮换文案——不调用大模型，不虚构访客身份或经营数据
- 本地记录：`localStorage.shiming_life_v2` 新增 `secrets[YYYY-MM-DD]`（仅记录本机当天点过哪些虫，最近 21 天），卡片显示「本机今日已发现 n/8」；情报中心本机记录行同步显示「今日秘密 n/8」
- 虫间调侃：10 组双虫短对话（A 说完 B 回一句），按日期哈希轮换，不涉及虚构经营数据
- 测试：桌面 1440 / 手机 390 / 320 宽 / 减少动效，0 控制台错误、0 横向溢出；猎虫区域 60 fps、0 long task；跨日场景模拟（2026-12-15 → 2026-12-16）主推虫、主动台词与自白发生变化

## AI营 Pro · 每日真实内容流（2026-12-15 上线）

- `scripts/update_aiy_feed.py`：从 8 个公开 RSS 来源（量子位 / IT之家 / 爱范儿 / Product Hunt / TechCrunch AI / Hugging Face / OpenAI / MIT Tech Review）抓取 AI、工具、商业、行业条目，标题级过滤 + 噪音过滤 + URL/标题去重后，按天追加到 `aiy-pro-feed.json`
- 每天 07:00 / 12:05 / 19:05 的更新流程（WorkBuddy 定时任务与 GitHub Actions 工作流）都会先运行该脚本，再生成 `aiy-pro-daily.json`；每次最多新增 10 条，保留真实标题、摘要、来源、原文链接与发布时间，只追加不篡改
- 官网 AI营 Pro 产品条显示「日期 · 新增 N 条 · 推荐玩法」；产品弹层新增「今日新增内容」区，列出最新 8 条（标题、摘要、分类、来源、时间、原文链接）并显示「内容库累计 N 条 · 覆盖 K 个来源 · 累计/连续更新天数」；更新历史按天显示「MM-DD +N 条」；`intro.html` 同步显示今日新增与累计数
- 降级：抓取失败时保留旧内容库并继续生成快照；无新内容时不虚构条目（当天新增为 0）
- 测试：本地 Playwright 桌面 1440 / 手机 390 / 320 / intro 全部无报错、无横向溢出；隔离目录模拟次日运行，新增 4 条、累计 41 条、连续更新 2 天、历史记录正确

## FRIDAY ROOM · 受邀研究空间（2026-12-17 上线 / 视觉 3.1 升级）

- 独立页面 `friday-room.html`，不占主导航、不改首页结构；入口只有两处低调位置：页脚「受邀空间」、隐藏设计实验室底部「FRIDAY ROOM · 受邀研究空间 ↗」
- 访问控制：页面正文（L1）与深度资料（L2）分别加密写入 `friday-room.data.js`（PBKDF2-HMAC-SHA256 210000 次 + AES-256-GCM，AAD `friday-room`）；无访问码只显示门厅，仓库与静态页面中不含明文正文；`<meta name="robots" content="noindex,nofollow">` 避免被收录
- 两层钥匙：L1 访问码随专属链接 `friday-room.html#k=...` 发送，解锁合作方向 / 研究档案 / 商业模式 / 研究简报 / 创始人；L2 尽调授权码单独发送，在「商业模式」页解锁利润测算、估值逻辑与内部目标、股权与融资框架、授权框架、尽调索引
- 视觉与交互（App 化）：纯黑背景 + 荧光绿强调 + 线性图标 + 统一圆角卡片；移动端底部五栏导航，桌面端顶部导航；首层极简（6 个合作方向 + 可多选圆点 + 底部复制意向条），卡片进入独立方向详情（`#/p/<id>`），含重点、相关业务实图 / 数据、边界与建议路径；深层为 6 份档案独立页（`#/dossiers`）、档案详情（`#/d/<id>`）、利润测算与创始人时间轴
- 合作方向：Crazy Friday 整体股权与长期战略合作 / HUNT BUG 独立投资交流 / 其他独立产品 / 产品授权 / 产业资源 / 战略合伙人；可多选，底部「复制合作意向 (n)」一键复制研究简报；简报支持「先保持关注」开关与补充说明
- 内容：三层档案（NOW / NEXT / HORIZON）、6 份档案（带产品实图与图表可视化）、可调假设的 12 个月利润测算（保守 / 基准 / 增长三情景）、研究简报（编号 + 邀请来源 `?from=` 归因）
- 自动同步：解锁后读取 `aiy-pro-daily.json`、`aiy-pro-feed.json`、`public-products.json`、`dev-status.json`，更新 AI营 今日新增 / 累计 / 连续天数 / 来源数、每日新增条形图、工作台与猎虫版本号；读取失败时回退到构建快照
- 密钥与源文件不进入仓库：源内容与 `keys.json`、`build_room.py` 保存在仓库外 `FRIDAY-ROOM-私有资料/`；修改内容后运行 `python3 build_room.py --repo .` 重新加密；`--new-l1` / `--new-l2` 轮换对应访问码（旧链接或旧授权码立即失效）
- 口径：所有估值与定价均标注为假设推演或内部研究目标，不构成预测、收益承诺、估值报价或正式条款；融资 / 股权 / 授权 / 收益分配具体条件未确认前不写入；猎虫保持「研发中 · 未开放试点」
- 能力边界：访问码属于能力型凭证（持有链接或访问码即可查看），不是账号级身份验证；如需按邮箱 / 人绑定，需要接入 Cloudflare Access 等服务器侧鉴权；轮换 L1 访问码即可吊销所有旧链接

