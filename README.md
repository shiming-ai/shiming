# SHIMING 个人官网

- 页面入口：`index.html`
- 在线地址：https://shiming-ai.github.io/shiming/

## 日常更新（不用改 HTML）

只需编辑 `public-products.json`，提交后 GitHub Pages 会在 1 分钟内自动重建，页面读取到新内容。

字段说明：

| 字段 | 说明 |
|---|---|
| `id` | 已有卡片：`hunt`（猎虫）、`xhs`（小红书工作台）；新产品用小写字母+连字符 |
| `status` | `research` 研发中 / `beta` 公开测试 / `live` 已上线 / `paused` 暂停开放 / `concept` 概念设计 |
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

- JSON 写错（字段缺失、长度超限、非 https 链接）会导致整份快照被忽略，页面退回内置版本；`validate-snapshot` 工作流会在提交时提示。
- 不要直接删掉 `schema: 1`。
