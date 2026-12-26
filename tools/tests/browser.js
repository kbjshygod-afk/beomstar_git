// 브라우저 시험이 함께 쓰는 크롬 켜기 — 어느 컴퓨터에서든 돌아가게 크롬 위치를 여기서만 정한다.
// 순서: 환경 변수 CHROMIUM_PATH → Claude 환경의 /opt/pw-browsers/chromium → Playwright가 내려받은 크롬
'use strict';
const fs = require('fs'), { chromium } = require('playwright');
const FIXED = '/opt/pw-browsers/chromium';
const path = process.env.CHROMIUM_PATH || (fs.existsSync(FIXED) ? FIXED : '');
module.exports = { launch: () => chromium.launch(path ? { executablePath: path } : {}) };
