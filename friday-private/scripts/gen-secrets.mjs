#!/usr/bin/env node
// 生成 Worker 所需随机密钥：SESSION_SECRET（会话签名）+ TOKEN_KEY（邀请令牌加密）。
// 用法：node scripts/gen-secrets.mjs
import crypto from 'node:crypto';

console.log('SESSION_SECRET=' + crypto.randomBytes(32).toString('base64url'));
console.log('TOKEN_KEY=' + crypto.randomBytes(32).toString('base64url'));
