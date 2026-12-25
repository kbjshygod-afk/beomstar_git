# L1 - Short-term mean reversion in liquid Korean stocks (fixed +3..5% target)

Panel member lens: oversold bounces, capitulation, market panic, gap-down opens, resting limit buys.
Written blind (no other panel files, nothing under docs/redesign-2026-12/ was read). No data was
touched: everything below is prior reasoning plus published evidence. Web evidence was read through
search-result abstracts only (arxiv.org and s-space.snu.ac.kr were not reachable from this session),
so every numeric claim from a paper is marked "abstract-level, unverified".

---------------------------------------------------------------------------------------------------

## 0. Bottom line

1. A fixed +3..5% target fits mean reversion better than it fits breakouts: a bounce is expected to
   be small and fast, so capping the winner costs little. But the target creates no edge by itself.
   With daily volatility of 3%, a random entry touches +4% within 5 days about 55% of the time
   (driftless approximation, table in section 2). A 55% win rate is therefore the null hypothesis,
   not evidence. Every hypothesis below must beat a matched placebo, not zero.
2. The plausible net edge of dip buying in liquid Korean stocks is thin: my prior is +0.2..0.8% per
   trade after costs where the mechanism is real, and negative where it is not. Round-trip cost is
   0.33..0.55%, so one extra tail event of -15% per 100 trades erases 0.15% per trade. Tail control
   matters more than hit rate.
3. The evidence is mixed, and I say so: short-term reversal is documented in Korea, but (a) older
   studies find it concentrated in illiquid names and erased by spreads, (b) Korean individuals are
   already contrarian dip buyers and their net buys underperform, (c) internationally, high-turnover
   losers tend to continue rather than reverse at the 1-month horizon, (d) reversal is stronger
   among medium-term losers than among winners, so a trend filter probably lowers gross edge while
   it cuts the left tail.
4. The one place where this lens has a Korea-specific, mechanical counterparty AND an unambiguous
   daily-bar test is the opening auction after a sharp multi-day decline: forced liquidation
   (반대매매) orders are sent to the opening call auction at market/lower-limit prices, and a small
   account can buy the single auction price with no spread. The open is the only intraday price
   whose time order is known in a daily bar. That is my first hypothesis.
5. My honest prior that any single rule here passes the sealed holdout is low (0.03..0.12). The
   main reason is not the rules but the benchmark: 2024-07..2026-12 contains a KOSPI move from about
   2,800 to 9,115 and back to 5,250. A dip-buying book that is 20..60% invested cannot keep up with
   that index leg unless the edge per trade is far above my prior. "Nothing passes" is a live
   outcome for this lens.

Ranking (prior probability of passing all sealed-holdout criteria):

| id | name | entry | prior |
|----|------|-------|-------|
| H1 | Forced-seller open: gap-down open after a multi-day pullback in an uptrend stock | limit buy, opening auction only | 0.12 |
| H2 | Uptrend pullback, RSI(2) oversold | market-on-open next day | 0.10 |
| H3 | Market panic basket | market-on-open next day | 0.08 |
| H4 | Intraday flush: resting day limit 1 ATR below the reference price | day limit buy | 0.06 |
| H5 | Selling climax after an extended decline (capitulation day with absorption) | market-on-open next day | 0.03 |

---------------------------------------------------------------------------------------------------

## 1. Evidence (separated from speculation)

All items are abstract-level (search summaries). Numbers are unverified against full texts.

### 1.1 Supports the lens
- E1. Weekly contrarian on KOSPI 200: a working paper reports about 1.3% per week (t about 9.5)
  for a weekly contrarian portfolio on KOSPI 200 stocks, much weaker on the S&P 500.
  Long-short, gross, older sample. https://arxiv.org/pdf/1107.5122
- E2. Negative overnight-to-daytime relation in Korea: Ham, Ryu, Webb, Yu (Finance Research
  Letters 2023) find a negative relation between overnight and daytime returns; when overnight news
  is bad the relation is negative and nonlinear; individuals trade against the overnight return,
  institutions and foreigners trade with it.
  https://ideas.repec.org/a/eee/finlet/v54y2023ics1544612323001526.html
- E3. Late-day reversal: KAIST thesis, KOSPI 2011-2020 high-frequency data: no first-30-minute
  momentum, but reversal in the last 30-60 minutes, stronger in small and illiquid names.
  https://koasas.kaist.ac.kr/handle/10203/294938
- E4. Forced liquidation timing: margin-loan (신용융자) positions that fall below the 140%
  collateral ratio and are not topped up are sold, usually on the morning of D+2; unsettled (미수)
  positions on D+3; orders go into the pre-open call auction at market/lower-limit price, and the
  quantity is computed at a discount to the previous close, so more shares than the shortfall are
  sold. https://www.tossbank.com/articles/liquidation ,
  https://kbthink.com/stock/stock-forced-liquidation.html
- E5. Reversal returns are a liquidity-provision premium that rises with market volatility
  (Nagel 2012, "Evaporating Liquidity", US data). https://www.nber.org/papers/w17653
- E6. Large price shocks without information reverse, shocks with information drift
  (Savor 2012, JFE, US data, shock = abnormal daily return beyond +-10%).
  https://ideas.repec.org/a/eee/jfinec/v106y2012i3p635-659.html

### 1.2 Cuts against the lens
- C1. Korean reversal is strongest in high-turnover and illiquid stocks, and the abnormal profit
  disappears once effective spreads are charged (SNU study, KRX 1995-2005).
  https://s-space.snu.ac.kr/handle/10371/32298?mode=full
- C2. Korean individuals are already the contrarian dip buyers and their net buys lag the market
  (KCMI report, Oct 2026, as summarized in the press; earlier KCMI work on about 200,000 accounts:
  bought stocks rose 25.8% in the 40 days before purchase and the rise slowed afterwards).
  The dip-buy trade is crowded by the weakest hands in this market.
  https://www.kcmi.re.kr/report/report_view?report_no=2254 ,
  https://economist.co.kr/article/view/ecn202108290001
- C3. Short-term momentum: in the US and 22 other markets, last month's losers with HIGH turnover
  keep losing, and only LOW-turnover losers reverse (Medhat and Schmeling, RFS 2022). Reversal
  profits were subsumed by costs. This directly questions heavy-volume capitulation buying.
  https://econpapers.repec.org/RePEc:oup:rfinst:v:35:y:2022:i:3:p:1480-1526.
- C4. Reversal is strongest in the medium-term LOSER quintile (Zhu and Yung, JPM 2016, US).
  A "price above the 200-day average" filter therefore removes the part of the cross-section where
  gross reversal is largest. I keep the filter for tail control, and test it as a grid switch.
  https://emerald.com/insight/content/doi/10.1108/JDQS-02-2021-0005/full/html (Korean momentum and
  two-month reversal context); Zhu-Yung DOI 10.3905/jpm.2016.42.4.096
- C5. Practitioner RSI(2) results in the US are still positive but small after costs (one 10-year
  S&P 500 test: about 1.7% a year versus 13.5% buy and hold). Blogs, not peer reviewed.
  https://backtrex.com/en/backtests/connors-rsi-2-sp-500

### 1.3 Market-structure facts that change the test
- S1. Sell tax: 0.20% of sale value on both KOSPI and KOSDAQ from 2026-01-01 (0.15% in 2025).
  From memory, not re-verified here: 0.30% until mid-2019, 0.25% to 2020, 0.23% in 2021-22, 0.20%
  in 2023, 0.18% in 2024. Use flat 0.20% as the main run (forward-relevant) and the historical
  schedule as a sensitivity run. https://www.taxtimes.co.kr/news/article.html?no=272624
- S2. Nextrade (alternative venue, since 2025-03) runs a continuous pre-market 08:00-08:50 and an
  after-market; it reached about 20% of traded value. KRX-only "Amount" understates liquidity after
  2025-03 and part of the overnight news is now traded before the KRX opening auction, which can
  weaken H1. Use RANK-based liquidity filters, not KRW thresholds.
  https://www.fnnews.com/news/202601301357567641
- S3. Policy risk for H1: press reports say the 140% collateral-ratio duty was waived for three
  months from 2026-11-09 and that some brokers defer forced sales on request. If true, the H1
  counterparty is temporarily weaker at the end of the holdout and in early 2027.
  https://www.mt.co.kr/article/2026110614220822255
- S4. Tick sizes (from memory, the search did not return the full table; verify against the KRX
  rule): since 2023-01-25: below 2,000 KRW 1; 2,000-5,000: 5; 5,000-20,000: 10; 20,000-50,000:
  50; 50,000-200,000: 100; 200,000-500,000: 500; above 500,000: 1,000. Before that date ticks were
  up to five times larger in the 1,000s, 10,000s and 100,000s price bands. One tick can be 0.5% of
  price in the old regime. https://news.bizwatch.co.kr/article/market/2022/11/01/0005

### 1.4 Speculation (mine, not evidence)
- That forced-liquidation flow is large enough, in the top-300 liquid names, to leave an
  exploitable open-to-close or open-to-3-day bounce after costs.
- That a pre-drop trend filter and a "no single-day shock" rule separate liquidity-driven declines
  from news-driven ones well enough without news data.
- All expected statistics in this file.

---------------------------------------------------------------------------------------------------

## 2. How a fixed target and a time exit interact with the left tail

Driftless reference (probability that the price touches +T within N days, daily sigma s,
P = 2*(1 - Phi(T / (s*sqrt(N)))); intraday highs make real numbers a little higher):

| daily sigma | T3/N1 | T4/N3 | T4/N5 | T5/N5 | T4/N8 |
|-------------|-------|-------|-------|-------|-------|
| 2% | 0.13 | 0.25 | 0.37 | 0.26 | 0.48 |
| 3% | 0.32 | 0.44 | 0.55 | 0.46 | 0.64 |
| 4% | 0.45 | 0.56 | 0.65 | 0.58 | 0.72 |
| 5% | 0.55 | 0.64 | 0.72 | 0.65 | 0.78 |

Break-even hit rate with 0.45% round-trip cost, as a function of the average gross result of the
trades that do NOT reach the target:

| avg non-target result | T=3% | T=4% | T=5% |
|-----------------------|------|------|------|
| -2% | 49.0% | 40.8% | 35.0% |
| -3% | 57.5% | 49.3% | 43.1% |
| -4% | 63.6% | 55.6% | 49.4% |
| -5% | 68.1% | 60.6% | 54.5% |

Consequences I design around:
- The payoff is "many capped wins, a few uncapped losses". The strategy lives or dies on the
  average of the non-target trades, which is set by the tail, not by the hit rate.
- Volatility must match the target. Below 2% ATR the target is rarely reached and the time exit
  dominates; above 7% ATR a +4% move is noise and the tail is too large. Hence a fixed ATR% band
  of 2..7% in the universe.
- A tight price stop is the wrong tool: on a daily-close stop the sale happens at the next open,
  after the worst of the move, at the moment the expected bounce is highest; and it cannot protect
  against gaps, limit-down locks or halts. I use (a) a short time exit as the main stop, (b) a wide
  close-based disaster stop at -8%, (c) small equal positions (10% of equity) and a cap on new
  entries per day, (d) filters that remove the news-driven part of the tail.
- T = 4% is fixed as the centre for every hypothesis. T = 3% needs a 57% hit rate at an average
  miss of -3%; T = 5% lowers the required hit rate but lengthens the hold into the period where the
  reversal effect has decayed. The grid is always {3, 4, 5}.
- The unrecoverable tail in this market is not the stop distance, it is the trading halt
  (embezzlement, audit opinion, delisting review; it has hit KOSDAQ 150 members). Position size
  must assume that one 10% slot can be frozen for months and marked down by half: -5% of equity.

---------------------------------------------------------------------------------------------------

## 3. Common definitions (used by all five hypotheses)

### 3.1 Price series (no look-ahead, corporate-action safe)
- `ref[t]` = exchange reference price of day t = `Close[t] - Changes[t]` (if `Changes` is stored as
  a rate, `ref[t] = Close[t] / (1 + rate)`).
- `r[t] = Close[t] / ref[t] - 1` (daily return, correct on ex-rights and split days).
- `A[t] = A[t-1] * (1 + r[t])` = adjusted close. All multi-day indicators use `A`. Because every
  indicator is a ratio, this needs no future information.
- Halted day: Open = High = Low = 0. The day is not a bar: skip it in indicators, no fills on it.
- `CA[t]` (corporate-action day) = `ref[t]` differs from the previous traded `Close` by more than
  half a tick.
- `TR%[t] = (max(High[t], ref[t]) - min(Low[t], ref[t])) / ref[t]`;
  `ATR%[t]` = simple mean of `TR%` over t-19..t (20 bars).
- `RSI2[t]` = Wilder RSI with period 2 on `A`, at least 50 bars of warm-up.
- `SMAn[t]` = simple mean of `A` over n bars.
- `DD5[t] = A[t] / max(A[t-5..t-1]) - 1` (drawdown from the highest close of the previous 5 bars).
- `DV20[t]` = median of `Amount` over 20 bars.
- `gap[t+1] = Open[t+1] / ref[t+1] - 1`.
- Index return `ri_m[t]` for m in {KOSPI, KOSDAQ}; `Ri2_m[t]` = 2-day index return.

### 3.2 Universe U[t] (evaluated with data up to the close of day t)
1. KOSPI or KOSDAQ common stock. Exclude preferred shares (code not ending in 0, or name ending in
   우, 우B, 우C, (전환)), SPACs (name contains 스팩), REITs and infrastructure funds (name contains
   리츠 or 인프라).
2. At least 250 bars of history.
3. Size and liquidity by RANK (robust to the Nextrade volume shift): market-cap rank within the
   top 700 of all eligible stocks, and among those, `DV20` rank within the top 300.
   Fallback data set: point-in-time KOSPI top-200 plus KOSDAQ top-150 members.
4. Raw `Close[t]` >= 2,000 KRW.
5. 2.0% <= `ATR%[t]` <= 7.0%.
6. No halted day in the last 20 bars; no close-to-close move of 29% or more (either sign) in the
   last 10 bars; no `CA` day in the last 5 bars.
7. Calendar: the signal day and the entry day may not be the year-end ex-dividend date (the
   trading day before the last trading day of the calendar year) or the last trading day. The
   cash-dividend drop is not in the reference price and looks like a free gap-down.
   No entry on a `CA` day (the new reference price is published before the open, so skipping it is
   not look-ahead).

### 3.3 Orders, fills, exits
- Tick rounding with a date-dependent tick table: buy limits round DOWN, sell targets round UP.
- Entry fills: as the lead's conventions. Market-on-open: fill at Open plus slippage, no fill on a
  halted day or an upper-limit lock.
- Target: `TP = roundup_tick(fill * (1 + T))`, a resting day limit sell, re-submitted before every
  open. Fill if High >= TP (robustness: High >= TP + 1 tick); fill at Open if Open >= TP.
- Entry-day target:
  - entry at the opening auction (H1, H2, H3, H5): the whole day's range comes after the entry, so
    High >= TP counts. The sell order can only be placed after the fill is confirmed (09:01-09:05),
    so a spike in the first minutes may be missed. Mandatory sensitivity run: on the entry day the
    target counts only if Close >= TP.
  - entry by intraday limit (H4): the lead's convention, Close >= TP only.
- Time exit: entry day is holding day 1. On holding day N the target order is entered as
  조건부지정가 (limit that converts to a market order in the closing auction). Backtest: if not hit
  on day N, sell at Close[N] minus slippage. If day N is halted or locked at the lower limit all
  day, sell at the first later open that is neither.
- Disaster stop: if `Close[d] <= fill * (1 - 0.08)` on a holding day d < N, sell at the next open
  (market-on-open). The stop is evaluated at the close only, so on any day the target (intraday)
  is checked first; there is no stop-versus-target ambiguity. A sale is impossible on a halted day
  or a full-day lower-limit lock: carry to the next tradable open.
- A stock that is delisted while held is closed at the last price actually traded (including the
  liquidation-trading period), or at zero if none.
- No intraday stop anywhere in the base rules.

### 3.4 Portfolio
- 10 slots, each 10% of current equity at entry. One position per stock. No averaging down, no
  second entry while a position is open. No re-entry in the same stock for 3 bars after an exit.
- At most 3 new positions per day (H1: as many as its orders fill, at most 6; H3: 5). Orders never
  exceed free cash at 100% margin (no 미수).
- Idle cash earns nothing in the test.

### 3.5 Costs I would charge
Commission 0.015% per side; sell tax 0.20%; slippage 0.10% per side on auction market orders
(open or close), 0 on limit fills at the limit price. Round trip 0.33% (limit in, target out) to
0.53% (market in, market out). Sensitivity: double the slippage.

### 3.6 Controls the lead should run next to every hypothesis (not candidates)
- Placebo A: same exit, entry on a random stock-day of the same month in the same ATR% tercile.
  The hypothesis must beat the placebo's mean net trade by at least 0.3 percentage points.
- Placebo B (for H1, H4): the same setup entered market-on-open without the price condition.
- Diagnostic baseline: each day buy at the next open the 10 stocks in U with the lowest 5-day
  return minus their market index return, same T/N exit. It answers whether any unconditional
  reversal survives costs in this universe after 2015. If it does not, conditional versions that
  "work" deserve more suspicion.
- Year 2020 removed, and separately the five best stocks removed, and the entry-day target
  sensitivity from 3.3.

---------------------------------------------------------------------------------------------------

## 4. H1 - Forced-seller open (prior 0.12)

### Rule
- Universe: U[t].
- Setup at the close of day t (all must hold):
  1. `A[t] > SMA200[t]` (the stock was strong enough to attract leveraged buyers; tail control).
  2. `DD5[t] <= -k * ATR%[t-5]`, k = 3 (ATR measured before the decline, so the drop does not
     inflate its own yardstick).
  3. No single day in t-4..t with `r <= -k * ATR%[t-5]` (the decline is spread over at least two
     days: a one-day collapse is treated as news and left to H5).
- Entry order for day t+1: limit buy at `L = rounddown_tick(ref[t+1] * (1 - g))`, g = 2%, entered
  in the opening auction (08:30-09:00). Any unfilled quantity is cancelled by the 09:01 batch.
  Backtest fill: only if `0 < Open[t+1] <= L`, at `Open[t+1]` (charge one tick of slippage in a
  sensitivity run). No intraday fill is ever assumed.
- Ranking when candidates exceed free slots: most negative `DD5[t] / ATR%[t-5]` first. Orders are
  placed for at most min(free slots, 6) names, each sized as one full slot, so every order can
  fill without exceeding free cash.
- Exit: target T = 4%; time exit at the close of holding day N = 3; disaster stop 8% on the close.
- Market filter: none. A market-wide gap-down is part of the mechanism, not a reason to stand
  aside. Exposure is limited by the slot and order caps.

### Mechanism
After a 3-ATR pullback in a stock that had been rising, three kinds of price-insensitive sellers
meet at the next opening auction: forced liquidation of margin and unsettled positions (sent to the
pre-open auction at market or lower-limit price, with over-sized quantity: E4), retail stop-outs
entered overnight, and sellers reacting to the overnight US session. The buyer at the open takes
overnight and news risk off them and is paid by the intraday and 1-3 day rebound (E2: bad overnight
return, positive daytime response; individuals buy against it later in the day). It should persist
because the sellers are mechanical and because the leverage that feeds them is structural in
Korean retail trading. A small account has a real advantage here: it receives the single auction
price with no spread and no market impact.

### Fixed now
k = 3; g = 2%; T = 4%; N = 3; stop 8% (close basis); SMA200 filter on; ATR band 2..7%; 10 slots.

### Grid (4 free parameters, 3 values each)
k in {2, 3, 4}; g in {1%, 2%, 3%}; T in {3%, 4%, 5%}; N in {1, 3, 5}.
Switches to report but not optimise: SMA200 filter off; skip fills at a lower-limit open.

### Falsifiers
- Train-period mean net trade is not at least 0.3 points above Placebo B (same setup, market-on-open
  with no gap condition) and above Placebo A. Then the gap adds nothing and H1 is just H2.
- The raw open-to-close return of the fills (before any target logic), net of 0.35%, is <= 0.
- More than half of train profit comes from 2020-03..2020-06, or the result turns negative with
  the entry-day target restricted to Close >= TP.
- Mean net trade falls monotonically as g increases from 1% to 3% (a real forced-seller effect
  should be larger, not smaller, for deeper gaps).

### Expected rough statistics (if the mechanism is real)
Setups 600..1,200 stock-days a year in a 300-stock universe, strongly clustered; fills 15..20% of
orders; 80..150 trades a year (several times more in 2020 and 2026-type volatility); target hit
45..50%; average hold about 1.8 days; mean net trade +0.4..0.9%; average capital in use 10..25%.

### Daily-bar pitfalls
- The fill is clean (opening price), but the ranking is ex-ante: do not rank by the realised gap.
  A live variant that reads the indicative auction price at 08:57 to choose names is allowed only
  as a flagged variant, because the indicative price can move in the last seconds.
- Entry-day target: the sell order exists only from about 09:01. Run the Close >= TP sensitivity.
- A lower-limit open fills the buy order (sellers queue there) and is usually a disaster: report
  results with and without those fills.
- `ref[t+1]` on a corporate-action day is not the previous close: skip the entry.
- The year-end ex-dividend date produces fake gap-downs: excluded by the calendar rule. Quarterly
  dividend payers still leak a small fake gap at quarter ends.
- After 2025-03 part of the overnight move trades on Nextrade before 09:00, and from 2026-11 the
  collateral rule was reportedly relaxed (S2, S3): expect weaker results late in the holdout.
- A cancelled-at-09:01 order can still fill in the first seconds of continuous trading at L when
  the open was above L. Ignore in the test, log it live.

---------------------------------------------------------------------------------------------------

## 5. H2 - Uptrend pullback, RSI(2) oversold, market-on-open (prior 0.10)

### Rule
- Universe: U[t].
- Setup at the close of day t: `A[t] > SMA200[t]`; `RSI2[t] <= 10`; `DD5[t] <= -2 * ATR%[t-5]`
  (the pullback is deep enough for a +4% bounce to be plausible); `r[t] > -3 * ATR%[t-5]`
  (no single-day shock on the signal day).
- Entry: market order in the opening auction of day t+1.
- Ranking: most negative `DD5[t] / ATR%[t-5]` first; at most 3 new positions per day.
- Exit: T = 4%; time exit at the close of holding day N = 5; disaster stop 8% on the close.
- Market filter: none in the base rule (see grid).

### Mechanism
The seller is a short-horizon holder leaving a still-rising stock (profit taking, stop-outs,
index or fund rebalancing flows); the buyer supplies immediacy for a few days. This is the classic
short-term reversal premium (E1, E5), restricted to stocks whose medium-term trend makes a
permanent impairment less likely. It is the highest-capacity rule of the five (the only one that
keeps most slots busy), and the thinnest per trade: the entry gives away the overnight bounce, and
the crowd on the same side is the Korean retail dip buyer (C2).

### Fixed now
RSI2 threshold 10; depth 2 ATR; T = 4%; N = 5; stop 8%; SMA200 filter on; no index filter.

### Grid
RSI2 threshold in {5, 10, 20}; T in {3%, 4%, 5%}; N in {3, 5, 8};
trend/market filter in {stock above SMA200 only; no trend filter at all; stock above SMA200 and its
own market index above the index SMA200}.

### Falsifiers
- Train mean net trade <= +0.15%, or not at least 0.3 points above Placebo A.
- The "no trend filter" arm beats the filtered arm on mean trade AND on maximum drawdown (then the
  filter is pure cost, consistent with C4, and the rule should be restated without it).
- Mean net trade does not improve from RSI2 <= 20 to <= 5 (no dose-response).
- Profit after removing the five best stocks <= 0.

### Expected rough statistics
Raw signals about 700 a year; after slot and per-day caps 250..400 trades a year; target hit
50..55% (about what a placebo gets); average hold about 3 days; mean net trade +0.1..0.5%;
capital in use 40..70%; worst episodes are multi-week market cascades where every slot loses
together (2020-03, 2024-08, 2026 second half).

### Daily-bar pitfalls
- A market-on-open buy cannot be made conditional on the gap; on bad-news gap-downs the fill is
  still at the open. Do not add "skip if gap below x" to the test: it is not executable.
- No fill on an upper-limit-locked open; halted next day: order void.
- Slot competition: the result depends on the ranking rule; report the all-signals (unconstrained)
  mean trade next to the portfolio result so that a lucky ranking is visible.
- With a 5-day hold the close-based stop triggers after the damage; expect the stop to lower the
  mean trade. It is there for the drawdown limit, not for expectancy.

---------------------------------------------------------------------------------------------------

## 6. H3 - Market panic basket (prior 0.08)

### Rule
- Trigger at the close of day t: `Ri2_KOSPI[t] <= -4% * s` or `Ri2_KOSDAQ[t] <= -5% * s`, s = 1.0.
- Candidates: stocks in U[t-2] (universe fixed before the panic window, so the ATR band and the
  rank filters are not distorted by the panic) with `A[t-2] > SMA200[t-2]` (uptrend BEFORE the
  panic), 2-day stock return `A[t]/A[t-2] - 1` not above its own market index's 2-day return (it
  fell at least as much as its index), `r[t] > -20%`, not locked at the lower limit at the close.
- Ranking: most negative `(A[t]/A[t-2] - 1) / ATR%[t-5]` first. Buy the top K = 5.
- Entry: market order in the opening auction of day t+1.
- Exit: T = 4%; time exit at the close of holding day N = 5; disaster stop 8% on the close.
- Exposure: at most 5 new positions per trigger day, 10 slots in total; consecutive trigger days
  may add baskets only while slots are free.

### Mechanism
On panic days liquidity supply is withdrawn exactly when forced and fearful selling peaks, so the
price of immediacy rises and reversal returns are highest (E5). Sellers are margin-called retail
accounts, funds meeting redemptions, and foreign program selling of baskets regardless of
single-stock value. Stocks that were in an uptrend two days earlier and fell with the market were
sold for portfolio reasons, not for their own news (E6 logic). The +4% target suits the state:
rebound days after panics are large.

### Fixed now
Thresholds -4% (KOSPI) and -5% (KOSDAQ) over 2 days; K = 5; T = 4%; N = 5; stop 8%.

### Grid
s in {0.75, 1.0, 1.25}; K in {3, 5, 8}; T in {3%, 4%, 5%}; N in {3, 5, 8}.

### Falsifiers
- Fewer than 60 train trades (not testable; then report "insufficient evidence", not "pass").
- Train mean net trade <= +0.5% (a clustered, high-risk rule must pay more than H2).
- Result negative with 2020 removed, or more than half of profit from one episode.
- Same stocks bought at the same opens WITHOUT the pre-panic trend filter do equally well or
  better (then the selection adds nothing and the rule is only market beta after a drop).

### Expected rough statistics
Trigger days 6..12 a year on average, near zero in calm years and dozens in 2020 and 2026;
40..60 trades a year; target hit 55..60%; average hold about 2.5 days; mean net trade +0.5..1.5%
if real; capital in use below 10% on average. Worst case: a cascade (two or three trigger days in
a row that keep falling) with 10 positions down about 10% each, about -10% of equity per episode.

### Daily-bar pitfalls
- The outcome is dominated by a handful of dates: trade count overstates independent observations.
  Cluster standard errors by trigger date.
- Many candidates close at or near the lower limit on real panic days; the next open may be locked
  or gapped. Use the lead's lock rule for buys and the symmetric rule for sells.
- Index data and stock data must share the same calendar (index returns on days when some stocks
  are halted are still valid).
- Fixed percentage thresholds fire much more often in the 2026 volatility regime. That is
  intended (E5), but it means the holdout trade count is not comparable with the train count.

---------------------------------------------------------------------------------------------------

## 7. H4 - Intraday flush: resting day limit one ATR below the reference price (prior 0.06)

### Rule
- Universe: U[t].
- Setup at the close of day t: `A[t] > SMA200[t]`; `A[t] < SMA5[t]`; `RSI2[t] <= 25`.
- Entry order for day t+1: day limit buy at `L = rounddown_tick(ref[t+1] * (1 - m * ATR%[t]))`,
  m = 1.0, entered before the open and left resting all day; cancelled at the close if unfilled.
  Backtest fill: if `Low[t+1] <= L`, at `min(Open[t+1], L)`.
- Ranking for order placement (orders may not exceed free slots; at most 5 orders a day):
  lowest `RSI2[t]` first.
- Exit: T = 4% from the fill; on the entry day the target counts only if Close >= TP; time exit at
  the close of holding day N = 3; disaster stop 8% on the close.
- Market filter: none.

### Mechanism
The order supplies liquidity to intraday stop-loss cascades and volatility-interruption scares in
a stock that is already oversold inside an uptrend; the counterparty is a seller who needs to be
out today. E3 (late-day reversal) and E2 (individuals fade intraday weakness) say part of such
moves is given back by the close or within days. The price improvement of one ATR is the fee.

### The known weakness
Adverse selection: the order fills on every day the stock keeps collapsing and does not fill on
the days it bounces immediately (those are the best trades of H2). Under a random walk the
expected close given a touch of L is L, so there is no built-in bonus. Capital use is poor:
cash is reserved by resting orders that fill 15..20% of the time.

### Fixed now
m = 1.0; RSI2 <= 25; T = 4%; N = 3; stop 8%; SMA200 filter on.

### Grid
m in {0.75, 1.0, 1.5}; RSI2 threshold in {10, 25, 100 (no RSI condition)}; T in {3%, 4%, 5%};
N in {1, 3, 5}.

### Falsifiers
- Mean net trade of fills is not at least 0.3 points above Placebo B (same setup, market-on-open).
- The mean close-to-fill return on the entry day (Close/fill - 1) is <= 0: no intraday reversal
  for these fills, so the limit only selects the bad days.
- Total portfolio return below H2 with the same setup (then the limit improves the average trade
  but destroys capital use, and H2 dominates).

### Expected rough statistics
About 1,000 orders a year, 150..200 fills; target hit about 45%; average hold about 2 days;
mean net trade +0.3..0.8% if intraday reversal is real; capital in use 10..20%.

### Daily-bar pitfalls
- Order of high and low inside the entry day is unknown: never count an entry-day high as a
  target hit. Fills at exactly L with Low == L are doubtful (queue position): robustness run with
  Low <= L - 1 tick.
- A gap-down open below L fills at the open: these fills are H1-type trades; report them
  separately from true intraday fills, they will probably carry most of the profit.
- Lower-limit days fill the order and lock the position.
- Short-term-overheat names trade by periodic auction; fills differ. No flag in the data; the
  "no 29% move in 10 bars" rule and the ATR cap remove most of them.

---------------------------------------------------------------------------------------------------

## 8. H5 - Selling climax after an extended decline (prior 0.03)

### Rule
- Universe: U[t-1] (membership and ATR band measured before the climax day).
- Setup on day t (all must hold):
  1. Prior decline: `A[t-1] <= 0.85 * max(A[t-20..t-1])` (already 15% or more below the 20-bar
     high close before the climax).
  2. Climax bar: `r[t] <= -2.5 * ATR%[t-1]` and `r[t] <= -6%`; `TR%[t] >= 2 * ATR%[t-1]`;
     `Amount[t] >= 2.5 * DV20[t-1]`.
  3. Absorption: `(Close[t] - Low[t]) / (High[t] - Low[t]) >= 0.40`, and the close is not at the
     lower limit.
- No trend filter (a climax ends a decline; it is not an uptrend event).
- Entry: market order in the opening auction of day t+1.
- Ranking: highest `Amount[t] / DV20[t-1]` first; at most 3 new positions per day.
- Exit: T = 4%; time exit at the close of holding day N = 3; disaster stop 8% on the close.

### Mechanism
The last holders who can be forced or frightened out sell on one heavy day; a close well off the
low shows that the supply was absorbed inside the day. With the marginal seller gone, a small
bounce needs little buying. This is the textbook capitulation. The contrary evidence is strong:
high-turnover losers tend to keep falling (C3), and a heavy-volume collapse is the daily-bar
signature of real news, which drifts (E6). I include it because it belongs to the lens and can be
tested cheaply, and I expect it to fail.

### Fixed now
Prior decline 15%; climax -2.5 ATR and -6%; volume 2.5x; close location 0.40; T = 4%; N = 3.

### Grid
Volume multiple in {2, 2.5, 4}; close location in {0.25, 0.40, 0.60}; T in {3%, 4%, 5%};
N in {1, 3, 5}.

### Falsifiers
- Train mean net trade <= 0, or fewer than 80 train trades.
- More than 5% of trades lose 15% or more (the tail is not controlled by the absorption filter).
- Mean trade does not rise with the close-location threshold (absorption is not informative).

### Expected rough statistics
30..60 trades a year, mostly in weak markets; target hit about 50% (these are high-volatility
names); average hold about 2 days; mean net trade between -0.5% and +0.5%; fattest tail of the
five.

### Daily-bar pitfalls
- Climax days are often followed by a halt, a disclosure, or a designation the data cannot show.
- `Amount` after 2025-03 misses Nextrade volume: the multiple is biased downward late in the
  sample; because both numerator and denominator are KRX-only the bias is second-order.
- On the climax day itself High - Low can be zero on locked days: guard the division.

---------------------------------------------------------------------------------------------------

## 9. What I would NOT do in this lens

1. No tight or intraday stop on a dip buy. It sells at the point of highest expected bounce,
   cannot be executed without tick monitoring, and is useless against gaps, locks and halts.
   Time exit plus small size is the stop.
2. No averaging down or scale-in. With a capped winner and an uncapped loser, doubling into the
   loser concentrates capital exactly in the tail trades.
3. No dip buying outside the liquid universe (small caps, stocks under 2,000 KRW, recently
   limit-moved or halted names). That is where academic reversal is largest and where it is spread,
   bid-ask bounce and unexecutable prints (C1).
4. No buying a lower-limit close or the day after one. Limit moves continue more often than they
   revert, the position can be locked, and the cause is almost always news.
5. No holding past the time exit to "get back to even". The reversal effect is a few days long;
   after that the position is an unplanned swing trade in a weak stock.
6. No target outside 3..5%, no trailing exit, no partial exits. The owner fixed the target; below
   3% costs take more than a tenth of each win.
7. No fine tuning of RSI length, thresholds per stock or per market, or regime-specific parameter
   sets. Three values per parameter, chosen before seeing data.
8. No "buy at the signal day's close" in the test: the signal is computed after the close.
   A 15:20 provisional-signal variant is a different system and must be flagged and tested with
   15:20 prices, which the data set does not have.
9. No gap-conditional rule combined with a market-on-open order. The gap is unknown when the
   order is sent; only a limit order in the auction makes the condition executable.
10. No entry-day high counted as a target hit for an intraday limit fill.
11. No index trend filter that switches the whole lens off in falling markets for H1 and H3:
    the premium is highest when volatility is high. Limit exposure by slots and per-day caps.
12. No single-day idiosyncratic crash buying without the absorption and prior-decline conditions
    (H5 is the only, low-confidence, exception): news-driven drops drift.
13. No orders above free cash, no 미수, no use of the Nextrade pre-market or after-market for
    entries (thin, single shares have moved large caps to the limit).
14. No reading of the win rate as evidence. Report mean net trade against the placebo, the tail
    frequency (share of trades below -10%), and results with the five best stocks removed.
15. No entries on ex-dividend or corporate-action days.

---------------------------------------------------------------------------------------------------

## 10. Notes for the lead

- H1, H2 and H3 are complementary (different entry states, shared slots). If more than one
  survives validation, the natural finalist is the union with H1 and H3 having slot priority over
  H2, frozen before the holdout.
- Trend filter verdict from priors: it probably LOWERS gross reversal (C4) and reduces the tail.
  I keep it on by default for tail and drawdown reasons and expose it as a switch in H1 and H2.
- Historical sell tax was higher than 0.20% before 2023 and tick sizes were coarser before
  2023-01-25: a flat-cost test flatters 2015-2022 slightly. Run the historical-cost sensitivity.
- Lower-limit locks and halts must block SELLS in the simulator, not only buys.
- Benchmark arithmetic: 10 slots x 10% x (trades per slot per year) x (net edge). With 300 trades a
  year and +0.5% net, that is about +15% a year on equity. This can beat a flat index and cannot
  beat the 2025-26 KOSPI leg. If the sealed criteria are applied to the holdout alone against
  KOSPI, I expect a fail on the "beat the index in each half" test even if the edge is real.
