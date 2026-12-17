/* FRIDAY PRIVATE · Cloudflare Worker + D1
 * 创始人邀请管理 + 最小化访问统计。密钥全部走 Wrangler secrets，不写入仓库。
 */
import { ADMIN_HTML } from './admin.js';

const enc = new TextEncoder();
const dec = new TextDecoder();
const SESSION_COOKIE = 'fp_admin';
const SESSION_TTL = 12 * 3600 * 1000;
const KINDS = ['investor', 'agent', 'channel', 'partner', 'other'];
const TOKEN_RE = /^fpi_[A-Za-z0-9_-]{24,48}$/;
const SID_RE = /^[A-Za-z0-9_-]{8,64}$/;
const EVENT_KINDS = ['enter', 'page', 'calc', 'copy', 'l2'];
const INTENT_TOPICS = ['投资与资本合作', '官方代理', '商业授权', '渠道销售', '企业服务合作', '行业及产业合作', '创意/项目共创', '项目推荐', '一对一商业服务', '先聊聊'];
const INTENT_RES = ['资金', '企业客户', '销售渠道', '实体门店/产业资源', '技术与人才', '创业项目', '商业创意', '品牌/媒体/海外资源'];
const loginFails = new Map(); // 仅在当前 isolate 内存中，不落库

function json(data, status, extra) {
  const h = new Headers({ 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
  if (extra) for (const k of Object.keys(extra)) h.set(k, extra[k]);
  return new Response(JSON.stringify(data), { status: status || 200, headers: h });
}

function b64uEncode(bytes) {
  let s = '';
  for (let i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function b64uDecode(str) {
  let s = String(str || '').replace(/-/g, '+').replace(/_/g, '/');
  while (s.length % 4) s += '=';
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
function timingSafeEqual(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a[i] ^ b[i];
  return r === 0;
}
async function sha256hex(s) {
  const d = await crypto.subtle.digest('SHA-256', enc.encode(s));
  return Array.from(new Uint8Array(d)).map((x) => x.toString(16).padStart(2, '0')).join('');
}
function cleanText(v, max) {
  return String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f]/g, ' ').trim().slice(0, max);
}

/* ---------- 创始人认证 ---------- */
async function hmacSign(secret, data) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', key, enc.encode(data)));
}
async function hmacVerify(secret, data, sig) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
  return crypto.subtle.verify('HMAC', key, sig, enc.encode(data));
}
async function verifyPass(pass, env) {
  const stored = String(env.ADMIN_PASS_HASH || '').trim();
  const m = stored.split('$');
  if (m.length !== 5 || m[0] !== 'pbkdf2' || m[1] !== 'sha256') return false;
  const iter = parseInt(m[2], 10);
  if (!(iter >= 10000 && iter <= 100000)) return false;
  const salt = b64uDecode(m[3]);
  const expected = b64uDecode(m[4]);
  if (!expected.length) return false;
  const p = String(pass || '');
  if (p.length > 200) return false;
  const base = await crypto.subtle.importKey('raw', enc.encode(p), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256' }, base, expected.length * 8);
  return timingSafeEqual(new Uint8Array(bits), expected);
}
async function makeSession(env) {
  const payload = b64uEncode(enc.encode(JSON.stringify({ exp: Date.now() + SESSION_TTL, iat: Date.now() })));
  const sig = await hmacSign(env.SESSION_SECRET, payload);
  return payload + '.' + b64uEncode(sig);
}
function getCookie(req, name) {
  const raw = req.headers.get('Cookie') || '';
  for (const part of raw.split(';')) {
    const i = part.indexOf('=');
    if (i < 0) continue;
    if (part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return '';
}
async function isAdmin(req, env) {
  const tok = getCookie(req, SESSION_COOKIE);
  if (!tok || !env.SESSION_SECRET) return false;
  const i = tok.lastIndexOf('.');
  if (i <= 0) return false;
  const payload = tok.slice(0, i);
  const sig = tok.slice(i + 1);
  let sigBytes;
  try { sigBytes = b64uDecode(sig); } catch (e) { return false; }
  if (!(await hmacVerify(env.SESSION_SECRET, payload, sigBytes))) return false;
  try {
    const p = JSON.parse(dec.decode(b64uDecode(payload)));
    return !!(p && typeof p.exp === 'number' && p.exp > Date.now());
  } catch (e) { return false; }
}
/* ---------- 邀请令牌 ---------- */
async function tokenKey(env) {
  return crypto.subtle.importKey('raw', b64uDecode(env.TOKEN_KEY), { name: 'AES-GCM' }, false, ['encrypt', 'decrypt']);
}
async function encryptToken(plain, env) {
  const key = await tokenKey(env);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ct = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, enc.encode(plain));
  return { iv: b64uEncode(iv), ct: b64uEncode(new Uint8Array(ct)) };
}
async function decryptToken(row, env) {
  try {
    const key = await tokenKey(env);
    const pt = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64uDecode(row.token_iv) }, key, b64uDecode(row.token_ct));
    return dec.decode(pt);
  } catch (e) { return ''; }
}
async function newInviteToken() {
  const b = crypto.getRandomValues(new Uint8Array(20));
  return 'fpi_' + b64uEncode(b);
}
function inviteState(row, now) {
  if (row.revoked_at) return 'revoked';
  if (row.expires_at <= now) return 'expired';
  return 'active';
}
async function findInvite(token, env) {
  if (typeof token !== 'string' || !TOKEN_RE.test(token)) return null;
  const h = await sha256hex(token);
  return (await env.DB.prepare('SELECT * FROM invites WHERE token_hash = ?').bind(h).first()) || null;
}

/* ---------- CORS ---------- */
function allowedOrigin(req, env) {
  const origin = req.headers.get('Origin') || '';
  if (!origin) return '';
  const list = String(env.ALLOWED_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
  return list.includes(origin) ? origin : null;
}
function corsFor(req, env) {
  const origin = allowedOrigin(req, env);
  if (origin === null) return { ok: false, headers: { Vary: 'Origin' } };
  const h = { Vary: 'Origin', 'Cache-Control': 'no-store' };
  if (origin) {
    h['Access-Control-Allow-Origin'] = origin;
    h['Access-Control-Allow-Methods'] = 'POST, OPTIONS';
    h['Access-Control-Allow-Headers'] = 'Content-Type';
    h['Access-Control-Max-Age'] = '86400';
  }
  return { ok: true, headers: h };
}

/* ---------- 访客 API ---------- */
async function readJson(req) {
  const len = parseInt(req.headers.get('Content-Length') || '0', 10);
  if (len > 16384) throw new Error('TOO_LARGE');
  const text = await req.text();
  if (text.length > 16384) throw new Error('TOO_LARGE');
  try { return JSON.parse(text || '{}'); } catch (e) { throw new Error('BAD_JSON'); }
}

async function ensureSession(env, inviteId, sid, dev, now) {
  const d = dev === 'm' ? 'm' : 'd';
  await env.DB.prepare(
    'INSERT INTO sessions (invite_id, sid, dev, first_ts, enter_ts, last_ts, dwell, enters) VALUES (?, ?, ?, ?, NULL, ?, 0, 0) '
    + 'ON CONFLICT(invite_id, sid) DO UPDATE SET last_ts = excluded.last_ts, dev = excluded.dev'
  ).bind(inviteId, sid, d, now, now).run();
}

async function handleInviteSession(req, env) {
  const body = await readJson(req);
  const now = Date.now();
  const token = String(body.token || '');
  const sid = String(body.sid || '');
  const dev = body.dev === 'm' ? 'm' : 'd';
  if (!SID_RE.test(sid)) return json({ ok: false, code: 'bad_request' }, 400);
  const row = await findInvite(token, env);
  if (!row) return json({ ok: false, code: 'invalid' }, 403);
  const st = inviteState(row, now);
  if (st !== 'active') return json({ ok: false, code: st }, 403);
  if (!env.L1_CODE) return json({ ok: false, code: 'server_config' }, 500);

  await ensureSession(env, row.id, sid, dev, now);
  await env.DB.batch([
    env.DB.prepare('INSERT INTO events (invite_id, sid, kind, path, meta, ts) VALUES (?, ?, ?, ?, ?, ?)').bind(row.id, sid, 'open', '', '', now),
    env.DB.prepare('UPDATE sessions SET last_ts = ? WHERE invite_id = ? AND sid = ?').bind(now, row.id, sid),
  ]).catch(() => {});

  return json({
    ok: true,
    code: env.L1_CODE,
    l2_code: row.scope_l2 ? (env.L2_CODE || '') : '',
    scope_l2: !!row.scope_l2,
  });
}

async function handleInviteEvent(req, env) {
  const body = await readJson(req);
  const now = Date.now();
  const token = String(body.token || '');
  const sid = String(body.sid || '');
  const dev = body.dev === 'm' ? 'm' : 'd';
  const kind = String(body.kind || '');
  if (!SID_RE.test(sid) || EVENT_KINDS.indexOf(kind) < 0) return json({ ok: false, code: 'bad_request' }, 400);
  const row = await findInvite(token, env);
  if (!row) return json({ ok: false, code: 'invalid' }, 403);
  const st = inviteState(row, now);
  if (st !== 'active') return json({ ok: false, code: st }, 403);

  const path = cleanText(body.path, 120);
  const meta = cleanText(body.meta, 120);
  const stmts = [
    env.DB.prepare('INSERT INTO events (invite_id, sid, kind, path, meta, ts) VALUES (?, ?, ?, ?, ?, ?)').bind(row.id, sid, kind, path, meta, now),
    env.DB.prepare('UPDATE sessions SET last_ts = ? WHERE invite_id = ? AND sid = ?').bind(now, row.id, sid),
  ];
  if (kind === 'enter') {
    stmts.push(env.DB.prepare('UPDATE sessions SET enter_ts = COALESCE(enter_ts, ?), enters = enters + 1, last_ts = ? WHERE invite_id = ? AND sid = ?').bind(now, now, row.id, sid));
  } else if (kind === 'page') {
    if (path) stmts.push(env.DB.prepare('INSERT OR IGNORE INTO views (invite_id, kind, value, first_ts) VALUES (?, ?, ?, ?)').bind(row.id, 'page', path, now));
  } else if (kind === 'calc') {
    stmts.push(env.DB.prepare('INSERT OR IGNORE INTO views (invite_id, kind, value, first_ts) VALUES (?, ?, ?, ?)').bind(row.id, 'calc', meta || '收益测算', now));
  } else if (kind === 'copy') {
    stmts.push(env.DB.prepare('INSERT OR IGNORE INTO views (invite_id, kind, value, first_ts) VALUES (?, ?, ?, ?)').bind(row.id, 'copy', meta || 'contact', now));
  } else if (kind === 'l2') {
    stmts.push(env.DB.prepare('INSERT OR IGNORE INTO views (invite_id, kind, value, first_ts) VALUES (?, ?, ?, ?)').bind(row.id, 'l2', meta || 'unlock', now));
  }
  await env.DB.batch(stmts);
  return json({ ok: true });
}

async function handleInvitePing(req, env) {
  const body = await readJson(req);
  const now = Date.now();
  const token = String(body.token || '');
  const sid = String(body.sid || '');
  if (!SID_RE.test(sid)) return json({ ok: false, code: 'bad_request' }, 400);
  const row = await findInvite(token, env);
  if (!row) return json({ ok: false, code: 'invalid' }, 403);
  const st = inviteState(row, now);
  if (st !== 'active') return json({ ok: false, code: st }, 403);
  let delta = parseInt(body.dwell, 10);
  if (!Number.isFinite(delta) || delta < 0) delta = 0;
  if (delta > 120) delta = 120;
  if (delta > 0) {
    await env.DB.prepare('UPDATE sessions SET dwell = dwell + ?, last_ts = ? WHERE invite_id = ? AND sid = ?').bind(delta, now, row.id, sid).run();
  } else {
    await env.DB.prepare('UPDATE sessions SET last_ts = ? WHERE invite_id = ? AND sid = ?').bind(now, row.id, sid).run();
  }
  return json({ ok: true });
}

async function handleInviteIntent(req, env) {
  const body = await readJson(req);
  const now = Date.now();
  const token = String(body.token || '');
  const sid = String(body.sid || '');
  if (!SID_RE.test(sid)) return json({ ok: false, code: 'bad_request' }, 400);
  const row = await findInvite(token, env);
  if (!row) return json({ ok: false, code: 'invalid' }, 403);
  const st = inviteState(row, now);
  if (st !== 'active') return json({ ok: false, code: st }, 403);

  const cleanList = (v, allowed, max) => Array.isArray(v)
    ? Array.from(new Set(v.map((x) => String(x == null ? '' : x)).filter((x) => allowed.indexOf(x) >= 0))).slice(0, max)
    : [];
  const topics = cleanList(body.topics, INTENT_TOPICS, 12);
  const resources = cleanList(body.resources, INTENT_RES, 12);
  const topic = cleanText(body.topic, 120);
  const note = cleanText(body.msg != null ? body.msg : body.note, 300);
  const name = cleanText(body.name, 40);
  if (!topics.length && !resources.length && !topic && !note) {
    return json({ ok: false, code: 'empty' }, 400);
  }
  const countRow = await env.DB.prepare('SELECT COUNT(*) AS n FROM intents WHERE invite_id = ?').bind(row.id).first();
  if (countRow && countRow.n >= 30) return json({ ok: false, code: 'limit' }, 429);

  const summary = (topics.concat(resources).join(' / ') || topic || '合作意向').slice(0, 120);
  await env.DB.batch([
    env.DB.prepare(
      'INSERT INTO intents (invite_id, sid, topics, resources, topic, note, name, ts) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
    ).bind(row.id, sid, JSON.stringify(topics), JSON.stringify(resources), topic, note, name, now),
    env.DB.prepare('INSERT INTO events (invite_id, sid, kind, path, meta, ts) VALUES (?, ?, ?, ?, ?, ?)').bind(row.id, sid, 'intent', 'contact', summary, now),
    env.DB.prepare('UPDATE sessions SET last_ts = ? WHERE invite_id = ? AND sid = ?').bind(now, row.id, sid),
  ]);
  return json({ ok: true });
}

/* ---------- 创始人管理 API ---------- */
const NEXT_KINDS = ['home', 'coop', 'invest', 'agency', 'biz', 'contact', 'why', 'founder', 'rights', 'roadmap', 'faq', 'system', 'space', 'match'];
const DIR_LABELS = {
  invest: '投资入股', agency: '代理与授权', biz: '商业合作', coop: '合作总览',
  'p/agent': '官方代理', 'p/license': '商业授权', 'p/channel': '渠道合作',
  'p/industry': '产业资源', 'p/advisory': '一对一商业服务', 'p/shareholder': '事业入股（股东）',
  contact: '联系我', space: '专属空间', match: '方向匹配',
};
const PRODUCT_IDS = ['hunt', 'xhs', 'aiy'];

function summarizeInvite(row, token, linkBase, agg, views, opens, intents) {
  const now = Date.now();
  const state = inviteState(row, now);
  const a = agg || { sessions: 0, visits: 0, enters: 0, dwell: 0, first_visit: null, last_activity: null, mobile_sessions: 0, desktop_sessions: 0 };
  const pages = [];
  const calcs = [];
  const copies = [];
  const l2 = [];
  for (const v of views || []) {
    if (v.kind === 'page') pages.push(v.value);
    else if (v.kind === 'calc') calcs.push(v.value);
    else if (v.kind === 'copy') copies.push(v.value);
    else if (v.kind === 'l2') l2.push(v.value);
  }
  const products = PRODUCT_IDS.filter((id) => pages.indexOf('prod/' + id) >= 0);
  const directions = Object.keys(DIR_LABELS).filter((k) => pages.indexOf(k) >= 0).map((k) => ({ key: k, label: DIR_LABELS[k] }));
  const flags = {
    invest: pages.indexOf('invest') >= 0,
    agency: ['agency', 'p/agent', 'p/license', 'p/channel'].some((k) => pages.indexOf(k) >= 0),
    license: pages.indexOf('p/license') >= 0,
    calc: calcs.length > 0,
    l2: l2.length > 0,
    copy: copies.length > 0,
  };
  return {
    id: row.id,
    label: row.label || '',
    kind: row.kind || 'partner',
    note: row.note || '',
    scope_l2: !!row.scope_l2,
    status: state,
    created_at: row.created_at,
    expires_at: row.expires_at,
    revoked_at: row.revoked_at || null,
    link: token ? (linkBase + '#i=' + token) : '',
    token_hint: token ? token.slice(0, 8) + '…' + token.slice(-4) : '',
    visits: a.visits || 0,
    enters: a.enters || 0,
    opens: opens || 0,
    sessions: a.sessions || 0,
    first_visit: a.first_visit || null,
    last_activity: a.last_activity || null,
    dwell: a.dwell || 0,
    devices: { m: a.mobile_sessions || 0, d: a.desktop_sessions || 0 },
    pages,
    products,
    directions,
    calcs,
    copies,
    l2,
    intents,
    flags,
  };
}

async function loadInviteSummaries(env, onlyId) {
  const now = Date.now();
  const invites = onlyId
    ? ((await env.DB.prepare('SELECT * FROM invites WHERE id = ?').bind(onlyId).all()).results || [])
    : ((await env.DB.prepare('SELECT * FROM invites ORDER BY created_at DESC LIMIT 300').all()).results || []);
  const sessionsRows = ((await env.DB.prepare(
    'SELECT invite_id, COUNT(*) AS sessions, '
    + 'SUM(CASE WHEN enter_ts IS NOT NULL THEN 1 ELSE 0 END) AS visits, '
    + 'SUM(enters) AS enters, '
    + 'SUM(dwell) AS dwell, '
    + 'MIN(enter_ts) AS first_visit, '
    + 'MAX(last_ts) AS last_activity, '
    + 'SUM(CASE WHEN dev = \'m\' THEN 1 ELSE 0 END) AS mobile_sessions, '
    + 'SUM(CASE WHEN dev = \'d\' THEN 1 ELSE 0 END) AS desktop_sessions '
    + 'FROM sessions GROUP BY invite_id'
  ).all()).results || []);
  const viewsRows = ((await env.DB.prepare('SELECT invite_id, kind, value FROM views').all()).results || []);
  const openRows = ((await env.DB.prepare("SELECT invite_id, COUNT(*) AS n FROM events WHERE kind = 'open' GROUP BY invite_id").all()).results || []);
  const intentRows = onlyId
    ? ((await env.DB.prepare('SELECT invite_id, topics, resources, topic, note, name, ts FROM intents WHERE invite_id = ? ORDER BY ts DESC LIMIT 20').bind(onlyId).all()).results || [])
    : ((await env.DB.prepare('SELECT invite_id, topics, resources, topic, note, name, ts FROM intents ORDER BY ts DESC LIMIT 500').all()).results || []);
  const intentMap = new Map();
  const parseList = (v) => { try { const a = JSON.parse(v || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; } };
  for (const r of intentRows) {
    if (!intentMap.has(r.invite_id)) intentMap.set(r.invite_id, []);
    intentMap.get(r.invite_id).push({ ts: r.ts, topics: parseList(r.topics), resources: parseList(r.resources), topic: r.topic || '', note: r.note || '', name: r.name || '' });
  }
  const aggMap = new Map();
  for (const r of sessionsRows) aggMap.set(r.invite_id, r);
  const viewMap = new Map();
  for (const r of viewsRows) {
    if (!viewMap.has(r.invite_id)) viewMap.set(r.invite_id, []);
    viewMap.get(r.invite_id).push(r);
  }
  const openMap = new Map();
  for (const r of openRows) openMap.set(r.invite_id, r.n);
  const linkBase = String(env.PUBLIC_ROOM_URL || 'https://shiming-ai.github.io/shiming/friday-room.html').replace(/#.*$/, '');
  const out = [];
  for (const row of invites) {
    const token = await decryptToken(row, env);
    out.push(summarizeInvite(row, token, linkBase, aggMap.get(row.id), viewMap.get(row.id), openMap.get(row.id) || 0, intentMap.get(row.id) || []));
  }
  return out;
}

async function handleAdmin(req, env, path) {
  const origin = req.headers.get('Origin');
  const selfOrigin = new URL(req.url).origin;
  if (req.method === 'POST' && origin && origin !== selfOrigin) return json({ ok: false, code: 'bad_origin' }, 403);

  if (path === '/api/admin/login' && req.method === 'POST') {
    const ip = req.headers.get('CF-Connecting-IP') || 'local';
    const now = Date.now();
    const rec = loginFails.get(ip);
    if (rec && rec.resetAt > now && rec.count >= 8) return json({ ok: false, code: 'too_many' }, 429);
    const body = await readJson(req);
    const ok = await verifyPass(body.pass, env);
    if (!ok) {
      const next = (rec && rec.resetAt > now) ? { count: rec.count + 1, resetAt: rec.resetAt } : { count: 1, resetAt: now + 10 * 60 * 1000 };
      loginFails.set(ip, next);
      return json({ ok: false, code: 'bad_pass' }, 401);
    }
    loginFails.delete(ip);
    const token = await makeSession(env);
    const secure = new URL(req.url).protocol === 'https:' ? '; Secure' : '';
    return json({ ok: true }, 200, {
      'Set-Cookie': SESSION_COOKIE + '=' + token + '; HttpOnly' + secure + '; SameSite=Strict; Path=/; Max-Age=43200',
    });
  }

  if (path === '/api/admin/logout' && req.method === 'POST') {
    const secure = new URL(req.url).protocol === 'https:' ? '; Secure' : '';
    return json({ ok: true }, 200, { 'Set-Cookie': SESSION_COOKIE + '=; HttpOnly' + secure + '; SameSite=Strict; Path=/; Max-Age=0' });
  }

  const authed = await isAdmin(req, env);
  if (path === '/api/admin/me' && req.method === 'GET') {
    return authed ? json({ ok: true }) : json({ ok: false }, 401);
  }
  if (!authed) return json({ ok: false, code: 'unauthorized' }, 401);

  if (path === '/api/admin/invites' && req.method === 'GET') {
    const list = await loadInviteSummaries(env, null);
    return json({ ok: true, now: Date.now(), invites: list });
  }

  if (path === '/api/admin/invites' && req.method === 'POST') {
    const body = await readJson(req);
    const label = cleanText(body.label, 60) || '未命名邀请';
    const kind = KINDS.indexOf(body.kind) >= 0 ? body.kind : 'partner';
    const note = cleanText(body.note, 200);
    const scopeL2 = body.scope_l2 ? 1 : 0;
    let days = parseInt(body.days, 10);
    if (!Number.isFinite(days)) days = 7;
    days = Math.max(1, Math.min(90, days));
    const now = Date.now();
    const id = 'inv_' + Array.from(crypto.getRandomValues(new Uint8Array(8))).map((x) => x.toString(16).padStart(2, '0')).join('');
    const token = await newInviteToken();
    const tokenHash = await sha256hex(token);
    const sealed = await encryptToken(token, env);
    const expiresAt = now + days * 86400000;
    await env.DB.prepare(
      'INSERT INTO invites (id, label, kind, note, scope_l2, token_hash, token_iv, token_ct, created_at, expires_at, revoked_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)'
    ).bind(id, label, kind, note, scopeL2, tokenHash, sealed.iv, sealed.ct, now, expiresAt).run();
    const list = await loadInviteSummaries(env, id);
    return json({ ok: true, invite: list[0] }, 201);
  }

  const m = path.match(/^\/api\/admin\/invites\/(inv_[a-f0-9]{16})(\/revoke)?$/);
  if (m) {
    const id = m[1];
    if (!m[2] && req.method === 'GET') {
      const list = await loadInviteSummaries(env, id);
      if (!list.length) return json({ ok: false, code: 'not_found' }, 404);
      const ev = ((await env.DB.prepare('SELECT kind, path, meta, ts FROM events WHERE invite_id = ? ORDER BY ts DESC LIMIT 50').bind(id).all()).results || []);
      return json({ ok: true, invite: list[0], events: ev });
    }
    if (m[2] && req.method === 'POST') {
      const now = Date.now();
      const r = await env.DB.prepare('UPDATE invites SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL').bind(now, id).run();
      if (!r.meta || !r.meta.changes) {
        const exists = await env.DB.prepare('SELECT id FROM invites WHERE id = ?').bind(id).first();
        if (!exists) return json({ ok: false, code: 'not_found' }, 404);
      }
      const list = await loadInviteSummaries(env, id);
      return json({ ok: true, invite: list[0] });
    }
  }
  return json({ ok: false, code: 'not_found' }, 404);
}

/* ---------- 路由 ---------- */
export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const path = url.pathname;
    try {
      if (path === '/private' || path === '/private/') {
        if (req.method !== 'GET' && req.method !== 'HEAD') return new Response('Method Not Allowed', { status: 405 });
        return new Response(ADMIN_HTML, {
          status: 200,
          headers: {
            'Content-Type': 'text/html; charset=utf-8',
            'Cache-Control': 'no-store',
            'X-Frame-Options': 'DENY',
            'X-Content-Type-Options': 'nosniff',
            'Referrer-Policy': 'no-referrer',
            'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
          },
        });
      }
      if (path.startsWith('/api/admin/')) return await handleAdmin(req, env, path);

      if (path.startsWith('/api/invite/')) {
        const cors = corsFor(req, env);
        if (!cors.ok) return json({ ok: false, code: 'origin' }, 403, cors.headers);
        if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors.headers });
        if (req.method !== 'POST') return json({ ok: false, code: 'method' }, 405, cors.headers);
        let res;
        if (path === '/api/invite/session') res = await handleInviteSession(req, env);
        else if (path === '/api/invite/event') res = await handleInviteEvent(req, env);
        else if (path === '/api/invite/ping') res = await handleInvitePing(req, env);
        else if (path === '/api/invite/intent') res = await handleInviteIntent(req, env);
        else res = json({ ok: false, code: 'not_found' }, 404);
        for (const k of Object.keys(cors.headers)) res.headers.set(k, cors.headers[k]);
        res.headers.set('Cache-Control', 'no-store');
        return res;
      }
      if (path === '/') return new Response('FRIDAY PRIVATE', { status: 404, headers: { 'Cache-Control': 'no-store' } });
      return new Response('Not Found', { status: 404 });
    } catch (e) {
      const msg = String(e && e.message || '');
      if (msg === 'BAD_JSON' || msg === 'TOO_LARGE') return json({ ok: false, code: 'bad_request' }, 400);
      return json({ ok: false, code: 'server_error' }, 500);
    }
  },
};
