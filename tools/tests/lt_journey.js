// 🚶 처음 쓰는 사람의 길 시험 — 화면 단추로 그대로 따라가 본다(저장된 기록 없음, 서비스 워커 켠 채):
// 언어 고르기 → 첫 레슨 → 퀴즈를 화면에서 풀어 통과 → 복습 카드 생김 → 맞춤 연습 한 판 → 새로고침 뒤 기록 유지 → 인터넷을 끊고 다시 열기
// 다른 시험은 상태를 코드로 심고 새로고침하지 않아서, "쓴 뒤 다시 열면 앱이 안 켜지는" 오류(2026-12, 맞춤 연습 기록을 읽다 멈춤)를 놓쳤다. 이 시험이 그 빈틈을 막는다.
// 사용: 저장소 맨 위에서 python3 -m http.server 8765 --bind 127.0.0.1 을 켜 두고
//       NODE_PATH=/opt/node-tools/node_modules node tools/tests/lt_journey.js [언어 …]   (기본: zh en ja es fr)
'use strict';
const { chromium } = require('playwright');
const URL = 'http://127.0.0.1:8765/language-teacher/index.html';
let bad = 0; const chk = (c, m) => { console.log((c ? '  ✓ ' : '  ✗ FAIL ') + m); if (!c) bad++; };
const MOCK = () => {
  try { Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: { speak(u) { setTimeout(() => u.onend && u.onend({}), 10); }, cancel() { }, getVoices() { return []; } } }); } catch (e) { }
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
};
(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium' });
  for (const code of process.argv.slice(2).length ? process.argv.slice(2) : ['zh', 'en', 'ja', 'es', 'fr']) {
    console.log('=== ' + code + ' — 처음 쓰는 사람 ===');
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const p = await ctx.newPage(), errors = [], conErr = [];
    p.on('pageerror', e => errors.push(e.message)); p.on('dialog', d => d.accept());
    p.on('console', m => { if (m.type() === 'error' && !/firebase|googleapis|gstatic|net::ERR|Failed to load resource/i.test(m.text())) conErr.push(m.text().slice(0, 140)); });
    await p.addInitScript(MOCK); await p.route('**/vendor/firebase/**', r => r.abort());
    await p.goto(URL); await p.waitForTimeout(800);
    chk(await p.evaluate(() => typeof S !== 'undefined' && S.view === 'picker'), '기록이 없으면 언어 고르는 화면');
    await p.click('.lang-card[data-lang="' + code + '"]');
    await p.waitForFunction(c => typeof CUR !== 'undefined' && CUR && CUR.code === c && DATA && S.view === 'home', code, { timeout: 30000 });
    for (let i = 0; i < 4 && await p.$('#overlay'); i++) { await p.evaluate(() => closeModal(true)); await p.waitForTimeout(150); }   // 환영 안내 닫기
    chk(await p.evaluate(() => document.getElementById('main').innerText.length > 50 && document.documentElement.scrollWidth <= 390), '홈 화면이 보임(가로 넘침 없음)');
    // 첫 레슨 열기
    if (!(await p.$('.lesson-row[data-lesson="0"]'))) { await p.click('.unit-head'); await p.waitForTimeout(200); }
    await p.click('.lesson-row[data-lesson="0"]'); await p.waitForFunction(() => S.view === 'lesson', null, { timeout: 5000 });
    for (let i = 0; i < 4 && await p.$('#overlay'); i++) { await p.evaluate(() => closeModal(true)); await p.waitForTimeout(150); }
    for (const st of [1, 2, 3]) { await p.click('.step-chip[data-step="' + st + '"]'); await p.waitForTimeout(250); chk(await p.evaluate(() => document.getElementById('main').innerText.length > 40), '레슨 ' + (st + 1) + '단계 화면'); }
    await p.click('.step-chip[data-step="4"]'); await p.waitForTimeout(250);
    await p.click('#startQuiz'); await p.waitForTimeout(250);
    let asked = 0;
    for (let guard = 0; guard < 60; guard++) {
      const info = await p.evaluate(() => { const l = ALL[S.lessonIdx], q = S.quiz; if (!q) return null; const order = q.only || q.order || l.quiz.map((_, i) => i); if (q.i >= order.length) return { done: true }; const it = l.quiz[order[q.i]]; return { type: it.type, answer: it.answer, n: (it.tokens || []).length }; });
      if (!info || info.done) break;
      if (info.type === 'arrange') { for (let k = 0; k < info.n; k++) await p.click('.token-bank [data-bank="' + k + '"]'); await p.click('#arrCheck'); }
      else await p.click('[data-choice="' + info.answer + '"]');
      await p.waitForSelector('#qNext', { timeout: 5000 }); asked++;
      await p.click('#qNext'); await p.waitForTimeout(120);
    }
    await p.waitForTimeout(400);
    for (let i = 0; i < 6 && await p.$('#overlay'); i++) { await p.evaluate(() => closeModal(true)); await p.waitForTimeout(200); }
    const r = await p.evaluate(() => ({ done: isDone(ALL[0].id), score: (prog().completed[ALL[0].id] || {}).score, total: (prog().completed[ALL[0].id] || {}).total, cards: Object.keys(prog().srs).length, xp: prog().xp || 0, streak: curStreak() }));
    chk(asked >= 3 && r.done && r.score === r.total, '퀴즈 ' + asked + '문제를 화면에서 풀어 통과(' + r.score + '/' + r.total + ')');
    chk(r.cards >= 3 && r.xp > 0 && r.streak >= 1, '복습 카드 ' + r.cards + '장 · XP ' + r.xp + ' · 연속 ' + r.streak + '일');
    // 맞춤 연습 한 판을 화면에서
    await p.evaluate(() => { closeModal(true); go('play'); }); await p.waitForTimeout(300);
    const hasCoach = !!(await p.$('[data-play="coach"]'));
    if (hasCoach && r.cards >= 4) {
      await p.click('[data-play="coach"]'); await p.waitForTimeout(300);
      for (let i = 0; i < 4 && await p.$('#overlay'); i++) { await p.evaluate(() => closeModal(true)); await p.waitForTimeout(150); }
      let n = 0;
      for (let guard = 0; guard < 30; guard++) {
        const it = await p.evaluate(() => { const st = S.coach; if (!st || st.i >= st.q.length) return null; const x = st.q[st.i]; return { type: x.type, okIdx: x.ch ? x.ch.findIndex(o => o.ok) : -1, need: x.need || null, tiles: x.tiles || null }; });
        if (!it) break;
        if (it.type === 'build') { const used = new Set(); for (const t of it.need) { const idx = it.tiles.findIndex((x, j) => x === t && !used.has(j)); used.add(idx); await p.click('[data-tile="' + idx + '"]'); } await p.click('#coCheck'); }
        else await p.click('[data-co="' + it.okIdx + '"]');
        await p.waitForSelector('#coNext', { timeout: 5000 }); n++; await p.click('#coNext'); await p.waitForTimeout(80);
      }
      chk(n >= 4 && /연습 끝/.test(await p.innerText('#main')), '맞춤 연습 ' + n + '문제를 화면에서 풀고 끝 요약');
    } else chk(r.cards < 4 || hasCoach, '맞춤 연습 타일(카드 ' + r.cards + '장)');
    // 새로고침 뒤 기록 유지
    await p.reload(); const back = await p.waitForFunction(() => typeof CUR !== 'undefined' && CUR && DATA && S.view === 'home', null, { timeout: 15000 }).then(() => true, () => false);
    chk(back, '새로고침 뒤에도 앱이 열림(저장된 기록을 읽다가 멈추지 않음)');
    const r2 = await p.evaluate(() => ({ done: isDone(ALL[0].id), cards: Object.keys(prog().srs).length, xp: prog().xp || 0, hlr: Object.values(prog().srs).filter(c => c.hr !== undefined).length }));
    chk(r2.done && r2.cards === r.cards && r2.xp >= r.xp, '새로고침해도 기록이 그대로(레슨 통과·카드 ' + r2.cards + '장·XP ' + r2.xp + ')');
    // 오프라인: 서비스 워커가 자리 잡은 뒤 인터넷을 끊고 다시 열기
    const sw = await p.evaluate(async () => { if (!('serviceWorker' in navigator)) return 'none'; try { const reg = await Promise.race([navigator.serviceWorker.ready, new Promise(r => setTimeout(() => r(null), 8000))]); return reg && reg.active ? 'active' : 'no'; } catch (e) { return 'err'; } });
    await p.waitForTimeout(2500);
    await ctx.setOffline(true);
    let offOk = false; try { await p.reload({ timeout: 20000 }); offOk = await p.waitForFunction(() => typeof CUR !== 'undefined' && CUR && DATA && S.view === 'home', null, { timeout: 20000 }).then(() => true, () => false); } catch (e) { offOk = false; }
    chk(sw === 'active' && offOk, '인터넷을 끊고 다시 열어도 앱이 열림(서비스 워커: ' + sw + ')');
    if (offOk) { await p.evaluate(() => go('review')); await p.waitForTimeout(300); chk(await p.evaluate(() => document.getElementById('main').innerText.length > 20), '오프라인에서 복습 탭도 열림'); }
    await ctx.setOffline(false);
    chk(!errors.length && !conErr.length, '오류 없음' + (errors.length ? ' — 페이지 오류: ' + errors.slice(0, 3).join(' | ') : '') + (conErr.length ? ' — 콘솔 오류: ' + conErr.slice(0, 3).join(' | ') : ''));
    await ctx.close();
  }
  await browser.close();
  console.log(bad ? 'RESULT: ' + bad + '건 실패' : 'RESULT: ALL PASS'); process.exit(bad ? 1 : 0);
})().catch(e => { console.log('CRASH', e); process.exit(2); });
