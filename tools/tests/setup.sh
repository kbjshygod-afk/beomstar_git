#!/usr/bin/env bash
# 시험 준비(처음 한 번) — Playwright와 크롬을 ~/.lt-tools 에 설치한다. 저장소에는 아무것도 남기지 않는다.
# ChatGPT(Codex) 환경의 'setup script' 칸에는 이 한 줄: bash tools/tests/setup.sh
set -euo pipefail
if [ -d /opt/node-tools/node_modules/playwright ]; then echo "이미 준비돼 있어요(/opt/node-tools)"; exit 0; fi
T="${LT_TOOLS:-$HOME/.lt-tools}"
mkdir -p "$T"
npm install --prefix "$T" --no-audit --no-fund --silent playwright@1.63.0
if [ -z "${CHROMIUM_PATH:-}" ] && [ -z "${PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD:-}" ]; then
  "$T/node_modules/.bin/playwright" install --with-deps chromium || "$T/node_modules/.bin/playwright" install chromium
fi
echo "준비 끝: $T"
