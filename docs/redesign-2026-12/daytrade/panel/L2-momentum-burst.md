# L2 - Short-term momentum / continuation lens ("momentum burst")

Panel member L2. Blind round: written without reading any other member's file or any older proposal.
Nothing here was fitted to data. The only computation is a zero-edge Monte Carlo (section 2) that
uses no market data. Network note: arxiv.org and algolab.co.kr were not reachable from this session,
so two sources are quoted from search-result snippets only and are marked UNVERIFIED.

## 0. Bottom line of this lens

1. The published Korean evidence is against the naive form of this lens. Buying the open after a
   strong close (limit-up, +15% day, traded-value explosion) pays an overnight premium that Korean
   studies describe as temporary overpricing, in stocks where the "lottery/MAX" effect says the
   following weeks are poor, and where retail buying is contrarian-wrong at short horizons.
2. A fixed +3..5% target truncates exactly the right tail (the +15..30% follow-through days) that
   makes momentum pay, while the left tail (gap-downs through a close-based stop) stays. So a
   momentum rule with a small fixed target only works as a HIGH-HIT-RATE design: use the surge to
   select the stock (demand has been demonstrated, liquidity is there, daily range is wide enough
   to reach +4% quickly) and use a PULLBACK to set the price (do not pay the gap).
3. Therefore four of my five hypotheses are "momentum selects, pullback prices". The fifth is the
   signature day-after-limit-up play, included as a cheap control that I expect to fail.
4. Honest priors: the chance that any single rule below passes the whole sealed-holdout gate is
   low (my numbers: 0.12, 0.10, 0.08, 0.05, 0.02). The chance of a merely positive net expectancy
   per trade is higher (roughly 0.35 / 0.30 / 0.25 / 0.20 / 0.08), but the gate also demands beating
   an index that rose strongly in the holdout, drawdown no worse than -25%, and survival after
   removing the five best stocks.

## 1. Evidence (separated from speculation)

| # | Finding | Source | Status | What it implies here |
|---|---------|--------|--------|----------------------|
| E1 | High-MAX (largest recent daily return) Korean stocks earn low subsequent returns; market dominated by individuals; effect stronger in high-volatility periods | Cheon & Lee 2018, Pacific-Basin Finance Journal: https://econpapers.repec.org/RePEc:eee:pacfin:v:51:y:2018:i:c:p:32-46 | abstract-level, peer reviewed | Do not hold surge stocks for weeks; avoid the smallest retail names |
| E2 | Lottery-stock overpricing is concentrated in HIGH trading-volume stocks and in high-sentiment periods | Cheon 2023: https://koreascience.or.kr/article/JAKO202320554450358.page?lang=ko | abstract-level | "Surge + volume explosion" is the most overpriced corner, not the safest |
| E3 | Stocks with high average overnight returns are temporarily overvalued (buying pressure at the open); persistence of the overnight pattern >= 6 months | Cheon 2020: https://koreascience.kr/article/JAKO202013150643330.page | abstract-level | A market-on-open buy after a strong close buys the overpriced print |
| E4 | Overnight and daytime returns are negatively related in Korea; individuals trade against overnight returns, institutions and foreigners with them | Ham, Ryu, Webb, Yu 2023, Finance Research Letters: https://ideas.repec.org/a/eee/finlet/v54y2023ics1544612323001526.html | abstract-level | Gap-ups tend to fade intraday; a limit at or below the prior close is the safer entry |
| E5 | One-month winners-minus-losers is not profitable in KOSPI or KOSDAQ, 1987-2021, in actively traded stocks | SNU thesis: https://s-space.snu.ac.kr/handle/10371/187547 | thesis | 1-4 week relative strength alone has roughly zero edge; it can only be a selector |
| E6 | Term structure of Korean momentum is driven by a return reversal over about two months; Korea historically had no momentum (Chui, Titman, Wei) | https://emerald.com/insight/content/doi/10.1108/JDQS-02-2021-0005/full/html ; https://pureportal.strath.ac.uk/en/publications/momentum-and-foreign-investors-evidence-from-the-korean-stock-mar/ | peer reviewed, abstract-level | Same as E5 |
| E7 | Near the 52-week high, Korean individuals overreact and a short-term reversal follows | Korean Journal of Financial Studies 2023 (via https://m.earticle.net/Article/A438627) | abstract-level | New-high breakouts get chased and dip back: buy the retest, not the breakout print |
| E8 | 52-week-high based momentum did better than plain JT momentum in Korea (holding-delay matters) | JKDAS 2021 via https://scholar.kyobobook.co.kr/article/detail/4010028467563 ; conflicting null in a KAIST thesis https://dspace.kaist.ac.kr/handle/10203/265711 | mixed | Weak support for new-high selection at multi-week horizons only |
| E9 | After large daily price rises in KOSPI stocks, cumulative returns 5 and 20 days later are significantly negative; high event-day volume reads as overreaction. A second Korean study finds drift after rises | https://koreascience.or.kr/article/JAKO202308156805283.do ; https://www.accesson.kr/jds/assets/pdf/50978/journal-21-3-93.pdf | conflicting | No reliable continuation after big up days |
| E10 | Korea shows a LOW-volume return premium (opposite of the US high-volume premium); a 2025 preprint argues a high-volume premium reappears when volume is measured by trading value and split by investor type | Chae & Kang 2019 as cited in https://arxiv.org/abs/2512.14134 | UNVERIFIED (preprint, page not reachable) | A value explosion is not a buy signal by itself; institutional-type names may differ (motivates H4) |
| E11 | Upper-limit hits are attention events: next-day attention buying by individuals creates a transitory price shock (about 1.3%) that mean-reverts within about 10 days (Shanghai) | Seasholes & Wu 2007, J. Empirical Finance: https://ideas.repec.org/a/eee/empfin/v14y2007i5p590-610.html ; figures from https://www.cxoadvisory.com/animal-spirits/your-attention-please-you-are-about-to-lose-money/ | paper peer reviewed; numbers second-hand | The day-after-limit premium belongs to whoever bought ON the limit day, not to the next-open buyer |
| E12 | Price limits delay price discovery and move volatility to the next day (Kim & Rhee 1997); magnet effect near limits on KRX | https://www.arxiv.org/pdf/1805.04728 ; https://koreascience.kr/article/JAKO202014862061210.pub?lang=ko | peer reviewed / working paper | Continuation after a limit-up accrues in the overnight gap, which cannot be bought |
| E13 | Practitioner backtest: stocks locked at the upper limit (top-300 by value, 33,090 cases) open on average +3.86% higher next day; an overnight strategy shows CAGR 76.6% with limit-locked stocks and -22.5% without them | https://algolab.co.kr/blog/kr-daytrade-backtest-limit-up-close-illusion-2026 | UNVERIFIED blog, snippet only | The classic daily-bar illusion: the profit sits in stocks that could not be bought at the close |
| E14 | Short-term-overheat designation rule: close >= 130% of prior 40-day mean close, 2-day mean turnover >= 600% of 40-day mean, 2-day mean volatility >= 150% of 40-day mean; designated stocks trade by 30-minute single-price auctions for 3 days | KRX notices, e.g. https://kind.krx.co.kr/external/2024/08/19/000388/20240819001001/99427.htm | exchange document | The data has no flags, so a proxy must exclude these days (targets would "fill" on tiny auction prints) |
| E15 | Daily price limit is 30% of the base price in both markets since 2015-06-15 | https://global.krx.co.kr/contents/GLB/06/0602/0602020202/GLB0602020202T2.jsp | exchange document | Limit-up detection |

Speculation (mine, not evidence): that a first pullback on dried-up volume after a first surge from a
base, in a liquid mid/large cap, has a higher-than-random chance of a quick +4% bounce. No Korean
study I found tests that pattern at a 1-5 day horizon. It is a practitioner belief ("nullim-mok").

## 2. Arithmetic every rule must beat

Costs assumed per round trip: commission 0.015% x 2 = 0.03%, sell tax 0.20%, slippage 0.10% per
market-order side, 0 on a limit fill at the limit price (the conservative fill rule already embeds
adverse selection). So a target exit after a market-on-open entry costs about 0.33%, a market exit
about 0.43%; with limit entry about 0.23% / 0.33%. I use 0.35% (win) and 0.45% (loss) below.
Tax history from memory, UNVERIFIED, the lead should check: 0.30% to 2019-05, 0.25% to 2020, 0.23%
2021-22, 0.20% 2023, 0.18% 2024, 0.15% 2025, 0.20% 2026. A flat 0.20% flatters the train period, so
run a 0.30% stress.

Break-even target-hit rate p* = (L + 0.45) / (T - 0.35 + L + 0.45), L = average gross loss of the
trades that do not reach the target:

| Target T | L=1.5% | L=2% | L=3% | L=4% | L=5% | L=6% |
|---|---|---|---|---|---|---|
| +3% | 42.4% | 48.0% | 56.6% | 62.7% | 67.3% | 70.9% |
| +4% | 34.8% | 40.2% | 48.6% | 54.9% | 59.9% | 63.9% |
| +5% | 29.5% | 34.5% | 42.6% | 48.9% | 54.0% | 58.1% |

Zero-edge baseline (driftless fat-tailed random walk, 30% of variance overnight, entry at the open,
close-based -6% stop sold at next open, time exit at the close of the last session; 200,000 paths):

| Daily sigma | Target | Sessions held (max) | Hit rate with NO edge | Avg gross result of non-hits | Gross mean |
|---|---|---|---|---|---|
| 2.5% | +4% | 5 | 40.6% | -2.8% | ~0 |
| 4.0% | +3% | 3 | 57.4% | -4.4% | ~0 |
| 4.0% | +4% | 3 | 47.4% | -3.8% | ~0 |
| 4.0% | +4% | 5 | 56.7% | -5.5% | ~0 |
| 4.0% | +5% | 3 | 38.7% | -3.2% | ~0 |
| 5.5% | +4% | 2 | 50.2% | -4.3% | ~0 |
| 5.5% | +4% | 3 | 57.8% | -5.9% | ~0 |
| 5.5% | +5% | 3 | 50.3% | -5.3% | ~0 |

Reading: (a) a 55-60% win rate is what a coin flip produces in volatile stocks, so the win rate is
not evidence; (b) with no edge the net expectancy is about -0.4% per trade; (c) each extra
percentage point of hit rate is worth about (T + L)/100, roughly 0.08% per trade, so a net +0.5%
per trade needs a hit rate about 11-12 points above the same-stock random-entry baseline;
(d) portfolio return is about trades/year x net edge x position weight: with 10 slots of 10% and
+0.5% net per trade, 25%/year needs about 500 filled trades a year. KOSPI roughly went from about
2,800 (2024-06 end, from memory) to about 5,250 in the holdout, about +29%/year, so against KOSPI the
"beat the index" gate needs both edge and a high rate of capital use. A strategy that is in cash
60% of the time will fail that gate even with a real edge. This is the main reason my pass
probabilities are low.

Mandatory placebo for every hypothesis: same universe, same days-in-market filter, same exit
rules, entry on random eligible stock-days matched on 20-day realized volatility decile. The
hypothesis counts only if its net expectancy beats the placebo by more than 2 standard errors.

## 3. Definitions shared by all hypotheses

Data preparation (no look-ahead: everything uses bars up to and including the signal day):
- ref_t = Close_t - Changes_t (exchange reference price). Daily return r_t = Changes_t / ref_t.
  Corporate-action factor f_t = ref_t / Close_{t-1}; a corporate-action day is |f_t - 1| > 0.002.
  Adjusted O/H/L/C = raw prices times the product of later f (backward adjustment), recomputed
  point-in-time. All multi-day comparisons (highs, moving averages, k-day returns) use adjusted
  prices; all order prices use raw prices of the latest bar.
- Halted bar: Open = High = Low = 0. Halted bars are skipped in rolling windows ("session" means a
  traded session of that stock). A stock with any halted bar in the last 20 calendar sessions is
  ineligible.
- Limit-up close: r_t >= 0.29 and Close_t = High_t. Locked limit-up: additionally Open = Low = Close.
  Locked limit-down: r_t <= -0.29 and Open = High = Low = Close.
- ADV20_t = mean Amount over the 20 sessions ending at t. ADV20_{t-1} excludes day t.
- SMA_n = simple mean of adjusted closes. Close strength CS_t = (C - L)/(H - L), set to 1 if H = L.
- Tick rounding: buy limits round DOWN to the tick, sell targets round UP. Use the tick table of the
  date (the table changed on 2023-01-25 and differed by market before that). At 2,000-5,000 KRW a
  tick is up to 0.25%, so this is not negligible.

Eligibility on day t (all must hold):
1. Market is KOSPI or KOSDAQ. Common share: code ends in "0"; name does not end with "우", "우B",
   "우C", "(전환)"; name does not contain "스팩", "리츠", "인프라".
2. At least 120 traded sessions since listing.
3. Close_t >= 2,000 KRW.
4. Marcap_t >= the hypothesis floor.
5. No corporate-action day in the last 5 sessions (and any open setup is cancelled by one).
6. Warning proxy false: adjC_t/adjC_{t-5} < 1.45 and adjC_t/adjC_{t-15} < 1.75 (set below what I
   recall as the investment-warning thresholds of +60% in 5 days and +100% in 15 days; thresholds
   UNVERIFIED and under revision by KRX in 2026).
7. Overheat proxy false on t and on each of the previous 3 sessions. Overheat proxy on day d
   (from E14): adjC_d >= 1.30 x mean(adjC over the 40 sessions before d) AND mean turnover of
   (d-1, d) >= 6 x mean turnover of the 40 sessions before AND mean volatility of (d-1, d) >= 1.5 x
   mean volatility of the 40 sessions before; turnover = Volume/Stocks, volatility = (H - L)/((H + L)/2).

Market filter (default for every hypothesis): new entries for a stock are allowed on signal day S
only if the index of the stock's own market (KOSPI or KOSDAQ) has Close_S > SMA20_S. Open positions
are never force-closed by the filter; resting buy orders are not renewed while it is off.

Order mechanics (all executable by a batch before 08:30, a batch at 09:01-09:05, a batch at 15:20):
- "MOO-cap x%": limit buy at Close_S x (1 + x) placed in the opening auction, cancelled at the 09:05
  batch if unfilled. Backtest: filled iff Open <= cap, at Open + slippage; no fill if the bar is
  halted or if Open is at the upper limit price (opening-auction allocation at the limit is not
  realistic for a batch order).
- "Day limit at L": limit buy resting all day. Backtest: filled iff Low <= L, at min(Open, L).
- Target sell: limit sell at ceil_tick(fill x (1 + T)). For a position opened at today's open it is
  placed by the 09:05 batch; for older positions it is placed before 08:30 so it takes part in the
  opening auction (fills at the Open if Open >= target).
- Position opened by an intraday limit fill: no sell order can rest that day. At the 15:20 batch,
  if the last price >= target, sell at market in the closing auction (backtest: counts as a target
  exit only if Close >= target, booked at the target price, not at the close). Otherwise carry.
- Time exit: on the last allowed session the target order is sent as a conditional limit order
  ("jogeonbu-jijeongga": limit at the target that converts to a market order in the closing auction).
  Backtest: target if High >= target, else Close minus slippage.
- Close-based stop: evaluated after the close; if hit, the next morning's order is a market-on-open
  sell instead of the target order. If that bar is halted or locked limit-down, retry every session.
- Sizing: 10 slots; position value = account equity at the previous close / 10; shares = floor.
  Position value also capped at 0.5% of ADV20. Open positions + resting buy orders <= 10 slots.
  At most 3 new entries (or new resting orders) per day. One position per stock. After a stop exit,
  no new entry in that stock for 5 sessions. No averaging down, no adding.
- Grid discipline: evaluate the fixed centre plus one-factor-at-a-time neighbours (1 + 2 x number of
  free parameters, so at most 9 configurations per hypothesis), not the full factorial.

## 4. Hypotheses, ranked by prior

### H1 LEADER-DIP: two-day dip in a 20-day relative-strength leader (prior 0.12)

Universe: eligible stocks whose ADV20 ranks in the top 300 of both markets combined on day S;
Marcap floor 300bn KRW. (Fallback data: the top-200/top-150 members with the same conditions.)

Signal on day S (all true):
1. R20 = adjC_S/adjC_{S-20} - 1 >= +20%, and R20 is in the top 15% of the universe that day.
2. adjC_S > SMA20_S and SMA20_S > SMA20_{S-5}.
3. The highest adjusted High of the last 60 sessions occurred within the last 5 sessions (S-4..S).
4. Dip: adjC_S/adjC_{S-2} - 1 <= -5%, and r_S < 0.
5. r_S > -15% and S is not a limit-down close (a crash day is news, not a dip).
6. Amount_S < the largest Amount of sessions S-10..S-1 (the down day is not the heaviest day).
7. Eligibility and market filter true on S.

Entry: S+1, MOO-cap 3% (limit buy at Close_S x 1.03 in the opening auction, cancelled at 09:05).
Exit: target +4%. Stop: Close <= fill x 0.93, sell at next open. Time: closing auction of entry
day + 3 (four sessions at most).
Ranking when signals exceed free slots or the 3-per-day cap: larger ADV20 first, then larger R20.

Mechanism: the stock is selected on strength (demand shown over 4 weeks, at a new 60-day high days
ago), but the price is set by Korea's best-documented short-horizon effect, the reversal (E5, E6,
E7). The other side is short-term retail holders who bought the run late and cut after two down
days, and day traders taking profit; the buyers of the bounce are the same dip-buying individuals
(E4) plus institutions that were chasing. It should persist because it supplies liquidity to forced
or impatient sellers in names that are too volatile for large funds to buffer; the cost is that the
payoff disappears when the leader is topping.

Fixed now: R20 >= 20%; dip <= -5%; target +4%; max 4 sessions; stop -7% close; MOO-cap 3%.
Grid (4 free parameters): R20 {15%, 20%, 30%}; dip {-4%, -5%, -7%}; target {3%, 4%, 5%};
max sessions {3, 4, 6}.
Falsifier (train 2015-07..2021-12, net of costs): expectancy per trade <= +0.3%, or hit rate less
than 6 points above the volatility-matched placebo, or profit comes only from 2020-21 (negative in
more than 2 of the other 5 calendar years), or negative after dropping the 5 best stocks. Also
falsified if the unconditioned version (conditions 1-3 removed, any stock with a 2-day -5% dip) is
just as good: then momentum adds nothing and this belongs to the mean-reversion lens.
Expected rough statistics: hit rate 56-62% (zero-edge baseline about 52%), non-hit average -3.5 to
-4.5%, net expectancy +0.2 to +0.6% per trade if it works, 1.5-3 sessions held, 150-300 trades/year
on a 300-stock universe, concentrated in rising markets.
Daily-bar pitfalls: the top-15% rank and ADV rank must be computed on day S only from data up to S;
the gap cap makes the fill depend on the Open, which is known only after the order, so it must be
simulated as an order condition, never as a filter; the 09:05 placement of the target means a spike
above the target in the first minutes is still a fill at or above target (harmless) but a spike and
collapse inside 09:00-09:05 is counted as a target hit by the daily High while the real order was
not resting yet: test the "strictly above by one tick" variant and a variant that ignores highs equal
to the Open; a leader that dips into a halt or a designation; corporate actions inside the 60-day
window (use adjusted series).

### H2 SURGE-PB: first pullback after a first surge on a traded-value explosion (prior 0.10)

Universe: all eligible KOSPI/KOSDAQ stocks with Marcap >= 200bn KRW on day E and median Amount of
the 20 sessions before E >= 3bn KRW. (Fallback data: index members, same rule.)

Event day E (all true):
1. r_E >= +12%.
2. Amount_E >= 3 x ADV20_{E-1} and Amount_E >= 30bn KRW.
3. adjC_E >= the highest adjusted close of the previous 60 sessions.
4. CS_E >= 0.5.
5. First surge from a base: no session with r >= +12% in E-10..E-1, and adjC_{E-1}/adjC_{E-21} - 1 <= +30%.
6. Eligibility true on E (warning and overheat proxies included).
Define M_E = (ref_E + Close_E)/2 in adjusted terms (the level that keeps half of the event day's gain)
and PK_k = highest adjusted High from E to E+k.

Tracking sessions k = 1..5. The setup is cancelled if on any tracked session: adjusted Close < M_E;
r >= +12% (a second surge); eligibility fails; a halt or corporate action occurs.
Signal day S = the FIRST session E+k (k = 1..5) with all of:
- r_S < 0;
- Amount_S <= 0.6 x Amount_E (volume dries up);
- adjC_S >= M_E;
- adjC_S / PK_k - 1 <= -5% (pulled back at least 5% from the post-surge peak);
- adjC_S <= adjC_E x 1.05;
- market filter true on S.
Only the first qualifying session is used; one attempt per event.

Entry: S+1, day limit buy at Close_S (rounded down). No fill by the close means the setup is dropped.
Exit: target +4%. Stop: Close <= fill x 0.94, sell at next open. Time: closing auction of entry
day + 3. On the entry day the 15:20 rule applies (no resting sell before that).
Ranking: larger Amount_E first (the name with the largest traded value is the theme leader; the
data has no theme labels, so traded-value rank on the surge day is the only honest proxy).

Mechanism: a +12% close at a 60-day high on 3x value from a quiet base is the footprint of new
information plus a large buyer; the first pullback on much lower value says the event-day buyers
are not leaving, only fast money is. The seller is the scalper who bought the surge and is flat by
rule within a day or two; the buyer who lifts the price back is the participant who missed the
event day and waits for a dip. Against: E1, E2 and E9 say surge stocks underperform over the next
weeks, which is why the hold is at most four sessions, the entry never pays above the pullback
close, the smallest names are excluded, and a second surge cancels rather than confirms.

Fixed now: surge >= 12%; value multiple 3x and >= 30bn; pullback >= 5% from peak; dry-up 0.6;
window 5 sessions; entry limit at Close_S; target +4%; stop -6% close; max 4 sessions.
Grid (4 free parameters): surge threshold {8%, 12%, 20%}; pullback depth {-3%, -5%, -8%};
entry {MOO-cap 3%, limit at Close_S, limit at Close_S x 0.98}; target {3%, 4%, 5%}.
Falsifier: net expectancy <= +0.3% per trade in train; or the limit-entry result is positive only
because unfilled trades are ignored while the MOO-cap variant on the same signals is clearly
negative (then the limit is just selecting weak days and the "edge" is an accounting artefact of
adverse selection: compare fill-weighted against all-signal results); or fewer than 60 filled
trades a year in train on the full market (too thin to matter for the index gate); or hit rate
within 6 points of placebo.
Expected rough statistics: fill rate 65-75% of signals; the zero-edge baseline hit rate for daily
sigma of about 5% over four sessions is already roughly 55-60% with non-hits averaging -4.5 to -6%,
so break-even needs about 60-64% and a pass needs 64% or more (the bar is high); 1.5-2.5 sessions;
about 60-120 filled trades a year on a 300-stock universe and 250-500 on the full market.
Daily-bar pitfalls: limit-buy adverse selection (filled on every continued decline, missed on every
gap-and-go); entry day with Low <= limit and High >= target in the same bar must NOT be a win unless
Close >= target; event days that end locked at the limit have H = L so M_E uses ref and close, not
the bar; surge stocks are exactly the ones that get short-term-overheat or investment-warning
designations and one-day halts, and the flags are missing, so the proxies in section 3 are essential
and their effect must be reported (with and without); rights-offering and bonus-issue announcements
often cause the surge and are followed by an ex-date inside the window; survivorship is handled only
if delisted names are kept, and several such surges precede trading suspensions (a position that is
halted must be marked at the resumption open, not dropped).

### H3 PIVOT-RETEST: buy the retest of a 120-day high after a volume breakout (prior 0.08)

Universe: eligible stocks in the top 300 by ADV20; Marcap >= 300bn KRW.

Breakout day B (all true):
1. P = highest adjusted High of sessions B-120..B-1, and that high was set at or before B-10.
2. adjC_{B-1} < P and adjC_B >= P x 1.02.
3. r_B >= +4% and Amount_B >= 2 x ADV20_{B-1}.
4. Eligibility and market filter true on B.

Orders: on each of the sessions B+1..B+5, while the setup is alive, place a day limit buy at
L = P x 1.01 (converted to raw price, rounded down). The setup ends when filled, after B+5, when
eligibility fails, or when the market filter is off on the previous close.
Exit: target +4% from the fill. Stop: Close <= P x 0.95 (raw equivalent), sell at next open.
Time: closing auction of entry day + 4 (five sessions at most).
Ranking of resting orders when slots are short: smallest (last Close / L - 1) first, so that
reserved buying power sits where a fill is most likely; ties by larger Amount_B.

Mechanism: a short-horizon version of the old breakout family that does not buy the breakout
print. E7 says individuals overreact at long-horizon highs and the price dips back within days;
the old high is where breakout traders who missed it and sellers who sold too early leave bids, so
the first retest tends to bounce at least back toward the breakout close, which is about the
size of the target. The other side is the breakout chaser stopped out on the first red day.
Why it may fail: a retest within five days often IS the failed breakout, and the conservative fill
rule buys every gap-down through the pivot at the open.

Fixed now: lookback 120 sessions; base age >= 10 sessions; breakout close >= P x 1.02 with r >= 4%
and 2x value; limit at P x 1.01; window 5 sessions; target +4%; stop close <= P x 0.95; max 5 sessions.
Grid: lookback {60, 120, 250}; limit level {P x 1.03, P x 1.01, P x 0.99}; target {3%, 4%, 5%};
max sessions {3, 5, 8}.
Falsifier: net expectancy <= +0.3% in train; or the trades entered at the open on a gap below L
(report them separately) lose more than the rest earn; or results are not better than buying the
same breakouts at the B+1 open with the same exits (then the retest adds nothing over the family
that already failed); or fewer than 80 fills a year.
Expected rough statistics: about 250-400 breakouts a year on 300 stocks, 35-50% retested within 5
sessions, so 100-180 trades a year; hit rate 52-58%; non-hit average -3 to -4%; 2-3.5 sessions.
Daily-bar pitfalls: P must be fixed as of B-1 and carried in adjusted terms across any corporate
action (cancel the setup instead); resting orders for several stocks tie up cash, so the simulation
must reserve cash for unfilled orders (otherwise capital use is overstated); a fill and a stop-level
close on the same day is common and is a real loss; in the 15% limit era the pattern differs, so
start at 2015-07.

### H4 BIG-TAPE: value shock in an institutional name, enter without paying the gap (prior 0.05)

Universe: point-in-time KOSPI top-200 / KOSDAQ top-150 members (or, on the full file, Marcap >= 1tn
KRW) with ADV20 >= 10bn KRW and normal eligibility.

Signal day S (all true):
1. +4% <= r_S <= +12%.
2. Amount_S >= 3 x ADV20_{S-1}.
3. adjC_S >= highest adjusted close of the previous 60 sessions.
4. CS_S >= 0.7.
5. adjC_{S-1}/adjC_{S-21} - 1 <= +25% (the move is young).
6. Market filter true on S.

Entry: S+1, day limit buy at Close_S (rounded down). Not filled by the close: dropped.
Exit: target +4%. Stop: Close <= fill x 0.95, sell at next open. Time: closing auction of entry
day + 6 (seven sessions at most).
Ranking: larger Amount_S / ADV20_{S-1} first.

Mechanism: in large names a 3x value day with a moderate price gain and a strong close is more
likely an institution or foreigner working a multi-day order after news (earnings, orders,
guidance) than a retail frenzy; E10 (preprint) says the high-volume premium exists in Korea for
that kind of volume, and E4 says individuals lean against it, which is the liquidity the buyer
needs for several days. Entering only at or below the signal close avoids E3. Against: this is
the family that already failed at swing horizon, large caps have small daily ranges so +4% needs
several days, and the pooled Korean evidence on volume shocks is negative (E9, E10).

Fixed now: r in [4%, 12%]; 3x value; 60-session closing high; CS >= 0.7; limit at Close_S;
target +4%; stop -5% close; max 7 sessions.
Grid: value multiple {2x, 3x, 5x}; entry {MOO-cap 2%, limit at Close_S, limit at Close_S x 0.985};
target {3%, 4%, 5%}; max sessions {4, 7, 10}.
Falsifier: net expectancy <= +0.3%; or hit rate under 58% at 7 sessions (zero-edge baseline for
sigma 2.5-3% is about 48-52%); or the MOO-cap variant beats the limit variants by a wide margin
(then the real effect is plain continuation and the hypothesis as stated is wrong, though the
result would be worth a separate pre-registered follow-up); or fewer than 80 trades a year.
Expected rough statistics: 100-200 signals a year, fill rate about 70%; hit rate 55-60%; non-hit
average -2.5 to -3.5%; 3-4 sessions held.
Daily-bar pitfalls: index membership must be point-in-time; earnings-day signals cluster in four
weeks of the year (check that the result is not one season); a seven-session hold crosses
ex-dividend dates in late December (no reference-price adjustment for cash dividends, so the stop
can trigger on the ex-date drop).

### H5 LIMIT-NEXT: day after an upper-limit close, buy only back at the limit price (prior 0.02, control)

Universe: eligible stocks with Marcap >= 100bn KRW, median Amount of the 20 sessions before E >= 2bn
KRW, Amount_E >= 20bn KRW.

Event day E: limit-up close (r_E >= 0.29 and Close = High); no other limit-up close in E-20..E-1;
warning and overheat proxies false on E; market filter true on E.
Entry: E+1, day limit buy at Close_E. (Fills at the Open if the stock opens at or below yesterday's
limit price, otherwise only if it trades back down to it.)
Exit: target +5%. 15:20 rule on the entry day. Stop: Close <= fill x 0.92, sell at next open.
Time: closing auction of E+2 (two sessions at most).
Ranking: larger Amount_E first.

Mechanism claimed by practitioners: delayed price discovery after a truncated day (E12) and
attention buying the next morning (E11). My view: both accrue in the overnight gap (E13), the
next-open buyer is the attention buyer who loses (E11, E3), and what remains for a buyer at
yesterday's close is a stock that has just given back its whole gap, which is as likely a failed
limit-up as a dip. I include it because it is the best-known "danta" play in Korea, it costs
two free parameters to test, and a clean negative result is useful to the owner.

Fixed now: limit-up close, first in 20 sessions; entry limit at Close_E; target +5%; stop -8%
close; max 2 sessions.
Grid (2 free parameters only): entry {MOO-cap 5%, limit at Close_E, limit at Close_E x 0.95};
target {3%, 4%, 5%}.
Falsifier: anything short of net expectancy > +0.5% per trade with a hit rate at least 8 points
above placebo in train. If it fails it is dropped for good; no rescue by added filters.
Expected rough statistics: about 150-300 qualifying events a year on the full market (10-30 on a
300-stock index universe, which is too few), fill rate about 60%; hit rate 45-52%; non-hit average
-6 to -8%; expectancy negative in my prior.
Daily-bar pitfalls: an entry day locked at the upper limit must be a non-fill (and that is where
the average gain is); a limit-up close is often followed by designation as investment-warning or
by single-price trading, and by a one-day halt after a further rise; Low <= limit and High >= target
in one bar is the normal case here and must not be counted as a win unless Close >= target; daily
High prints in these names are often a few seconds long, so the strict one-tick-through variant is
the realistic one.

## 5. What I would NOT do for this lens

1. Market-on-open buy after a limit-up, a +15% day or a value explosion with no gap cap: it buys the
   overnight premium that Korean studies call temporary overpricing (E3, E4, E11).
2. Any backtest that fills a buy at the close of a limit-up day or at the open of a locked day:
   that is where the illusory profit sits (E13); the 15:20 "buy the close on a same-day signal"
   variant is also outside the stated execution model and may only be a flagged side test.
3. Intraday stops, trailing stops, breakout buy-stops or "sell if it falls back below the open":
   daily bars cannot order high and low, and there is no tick monitoring.
4. Small, cheap, retail-only theme followers (Marcap under 100bn, price under 2,000 KRW): strongest
   MAX effect (E1, E2), designations and suspensions that the data cannot see.
5. Theme or news labels reconstructed after the fact: not point-in-time. Traded-value rank on the
   day is the only allowed leader proxy.
6. Holding a surge stock past the time exit to "wait for the target": E1, E6 and E9 say the drift
   after a surge is negative over weeks.
7. Averaging down on a pullback entry, or re-entering the same stock right after a stop.
8. Reading a 55-60% win rate as proof (section 2), or reporting results without the placebo.
9. Rescuing a failed rule with extra indicators (RSI, MACD, candle shapes) or per-regime parameter
   sets; the grid above is the whole search.
10. Entering on proxied short-term-overheat or investment-warning days: single-price auctions make
    daily High/Low unusable for limit fills.
11. Pure 1-4 week relative strength as an entry signal on its own (E5, E6): it is a selector only.
12. Judging on 2020-03..2021-06 alone: the retail boom flatters every long momentum rule; report
    each calendar year and a version with that window removed.

## 6. Requests to the lead for the test itself

- Report event-study numbers first (all signals, equal weight, net expectancy, hit rate, placebo
  gap), then the 10-slot portfolio. A rule can have an edge and still fail the index gate for lack
  of capital use; the owner should see both facts separately.
- Report with and without the warning/overheat proxies, with the one-tick-through target fill, and
  with tax at 0.30%.
- For limit-entry rules, report unfilled signals' subsequent returns (what the limit missed).
- State which index is "its index" before looking: KOSPI and KOSDAQ diverged enormously in the
  holdout, and H2/H5 are mostly KOSDAQ names while H4 is mostly KOSPI.
- Not testable on this data and left out: after-hours single-price session and alternative-venue
  evening session after a limit-up (no data), investor-type flows behind a value explosion (E10).
