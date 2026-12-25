#!/usr/bin/env bash
# 랭귀지 스타터 시험 전부 돌리기 — 서버를 스스로 켜고 끈다. 하나라도 실패하면 1로 끝난다.
# 사용(저장소 어디서든): bash tools/tests/run_all.sh            전부
#                        bash tools/tests/run_all.sh quick      브라우저가 필요 없는 것만
#                        bash tools/tests/run_all.sh lt_tutor   이름을 준 브라우저 시험만(여러 개 가능)
set -uo pipefail
cd "$(dirname "$0")/../.."
if [ -d /opt/node-tools/node_modules/playwright ]; then export NODE_PATH=/opt/node-tools/node_modules; else export NODE_PATH="${LT_TOOLS:-$HOME/.lt-tools}/node_modules"; fi
bad=0; line() { printf '%-22s %s\n' "$1" "$2"; }
check() { local name="$1"; shift; local out; if out="$("$@" 2>&1)"; then line "$name" "통과 — $(printf '%s\n' "$out" | tail -1 | cut -c1-90)"; else bad=1; line "$name" "✗ 실패"; printf '%s\n' "$out" | grep -E "FAIL|✗|not ok|CRASH|Error" | head -12 | sed 's/^/    /'; fi; }
names=(lt_smoke lt_journey lt_hlr lt_coach lt_tutor)
if [ $# -gt 0 ] && [ "$1" != quick ]; then names=("$@"); else
  check "시작 순서" python3 tools/tests/load_order_check.py
  check "데이터 번호" node tools/stamp-data-ver.mjs --check
  check "음성 목록" node tools/tts/clips.mjs --test
  check "중계 함수" bash -c 'cd functions && node --test test/*.test.js'
  if [ "${1:-}" = quick ]; then exit $bad; fi
fi
if ! node -e "require('playwright')" 2>/dev/null; then echo "Playwright가 없어요 — 먼저: bash tools/tests/setup.sh"; exit 1; fi
PORT="${LT_PORT:-8791}"; python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 & SV=$!
trap 'kill $SV 2>/dev/null' EXIT; sleep 1
for n in "${names[@]}"; do
  if [ "$n" = lt_journey ]; then check "$n" env LT_BASE="http://127.0.0.1:$PORT" node "tools/tests/$n.js"; else check "$n" node "tools/tests/$n.js" "http://127.0.0.1:$PORT"; fi
done
[ $bad = 0 ] && echo "모두 통과" || echo "실패가 있어요"
exit $bad
