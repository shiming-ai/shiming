-- FRIDAY PRIVATE · D1 schema
-- 仅保存邀请管理与最小化访问统计；不保存 IP、User-Agent、设备指纹。

CREATE TABLE IF NOT EXISTS invites (
  id TEXT PRIMARY KEY,                 -- inv_xxxxxxxx
  label TEXT NOT NULL DEFAULT '',      -- 邀请对象 / 备注（仅创始人可见）
  kind TEXT NOT NULL DEFAULT 'partner', -- investor | agent | channel | partner | other
  note TEXT NOT NULL DEFAULT '',
  scope_l2 INTEGER NOT NULL DEFAULT 0, -- 1 = 同时授权 L2 深度资料
  token_hash TEXT NOT NULL UNIQUE,     -- SHA-256(token)，用于查找
  token_iv TEXT NOT NULL,              -- AES-GCM 加密后的令牌（用于创始人复制链接）
  token_ct TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  expires_at INTEGER NOT NULL,
  revoked_at INTEGER
);

CREATE TABLE IF NOT EXISTS sessions (
  invite_id TEXT NOT NULL,
  sid TEXT NOT NULL,                   -- 随机会话 ID（仅存在浏览器 sessionStorage）
  dev TEXT NOT NULL DEFAULT '',        -- m = 手机 / d = 桌面（粗分类）
  first_ts INTEGER NOT NULL,           -- 首次打开链接
  enter_ts INTEGER,                    -- 首次真正进入页面
  last_ts INTEGER NOT NULL,            -- 最近活动
  dwell INTEGER NOT NULL DEFAULT 0,    -- 累计可见停留秒数（约值）
  enters INTEGER NOT NULL DEFAULT 0,   -- 进入页面次数
  PRIMARY KEY (invite_id, sid)
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invite_id TEXT NOT NULL,
  sid TEXT NOT NULL,
  kind TEXT NOT NULL,                  -- open | enter | page | calc | copy | l2
  path TEXT NOT NULL DEFAULT '',
  meta TEXT NOT NULL DEFAULT '',
  ts INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_invite_ts ON events (invite_id, ts);
CREATE INDEX IF NOT EXISTS idx_events_invite_kind ON events (invite_id, kind);

CREATE TABLE IF NOT EXISTS views (
  invite_id TEXT NOT NULL,
  kind TEXT NOT NULL,                  -- page | calc | copy | l2
  value TEXT NOT NULL,
  first_ts INTEGER NOT NULL,
  PRIMARY KEY (invite_id, kind, value)
);

CREATE TABLE IF NOT EXISTS intents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  invite_id TEXT NOT NULL,
  sid TEXT NOT NULL,
  topics TEXT NOT NULL DEFAULT '[]',     -- 访客主动勾选的合作方向（JSON 数组）
  resources TEXT NOT NULL DEFAULT '[]',  -- 访客主动勾选的资源（JSON 数组，自述）
  topic TEXT NOT NULL DEFAULT '',        -- 想了解的产品 / 方向
  note TEXT NOT NULL DEFAULT '',         -- 一句话补充
  name TEXT NOT NULL DEFAULT '',         -- 访客自愿填写的称呼
  ts INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_intents_invite_ts ON intents(invite_id, ts);
