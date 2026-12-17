#!/usr/bin/env node
// 生成创始人管理口令的 PBKDF2 哈希，供 `wrangler secret put ADMIN_PASS_HASH` 使用。
// 用法：node scripts/hash-passphrase.mjs '你的长口令'
import crypto from 'node:crypto';

const pass = process.argv[2];
if (!pass || pass.length < 8) {
  console.error("用法：node scripts/hash-passphrase.mjs '<至少 8 位的管理口令>'");
  process.exit(1);
}
const iter = 100000;
const salt = crypto.randomBytes(16);
const hash = crypto.pbkdf2Sync(pass, salt, iter, 32, 'sha256');
console.log(`pbkdf2$sha256$${iter}$${Buffer.from(salt).toString('base64url')}$${Buffer.from(hash).toString('base64url')}`);
