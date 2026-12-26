# L3 - Open/close structure lens: daily-bar patterns for a +3-5% target danta

Panel member: L3 (open-auction, overnight, gap, range/close-location, contraction/expansion, calendar).
Status: blind proposal written from priors, market-structure reasoning and published evidence.
No data was touched and no backtest was run. Every number in "expected statistics" is a prior, not a measurement.

---------------------------------------------------------------------------------------------------

## 0. The three things this lens says before any rule

1. A fixed profit target does not create edge. For a driftless price, "sell at +4% or at the close"
   has zero expectancy before costs (optional stopping), and about -0.35% to -0.45% after costs.
   The edge has to come from a conditional drift between a specific entry print and a specific exit
   print. The target only helps when intraday highs tend to fade by the close (then a resting sell
   harvests the spike: it is a liquidity-providing order sold to momentum chasers).
   Break-even hit rate for "target T, otherwise average loss Lbar, round-trip cost c":
   p* = (Lbar + c) / (T + Lbar). Example T = 4%, Lbar = 1.5%, c = 0.4% -> p* = 34.5%.
   Example T = 4%, Lbar = 3.3%, c = 0.4% -> p* = 50.7%.

2. The best-documented open/close regularity in Korea is NEGATIVE correlation between the overnight
   return and the following daytime return: gap-ups fade, gap-downs recover; individuals trade
   against the gap, institutions/foreigners trade with it and overreact at the open. Therefore the
   lens points to BUYING GAP-DOWNS AT THE OPENING AUCTION and to NEVER buying a gap-up or a
   strong-prior-day name at the open. (Evidence E1, E2, E5 below.)

3. A market-on-open buy cannot condition on the gap, but a LIMIT buy placed in the opening auction
   below the reference price can: it fills only when the stock opens at or below the limit, at the
   auction price. This makes gap conditioning executable with resting orders and exactly testable
   on daily bars (fill at the Open iff Open <= limit). The price of this is low capital use,
   because most resting orders do not fill (see H1, "capital use").

---------------------------------------------------------------------------------------------------

## 1. Evidence (what was checked; what it shows; how sure)

Full texts were NOT readable from this session (koreascience.kr, ideas.repec.org, journals.sjp.ac.lk
were unreachable), so every academic item below is ABSTRACT-LEVEL ONLY: direction of effect is
sourced, magnitudes are not.

| ID | Source | What it shows | Confidence |
|----|--------|---------------|------------|
| E1 | Ham, Ryu, Webb, Yu (2023, Finance Research Letters), "How do investors react to overnight returns? Evidence from Korea" https://ideas.repec.org/a/eee/finlet/v54y2023ics1544612323001526.html | Negative relation between overnight and following daytime returns in Korea. Individuals respond negatively to overnight returns; domestic and foreign institutions positive-feedback. | abstract only |
| E2 | Kwon, Eom, Jang, Hahn (2015, Asia-Pacific J. of Financial Studies), "Who Overreacts to Overnight News?" https://zendy.io/title/10.1111/ajfs.12090 | Korean market overreacts at the open and underreacts at the close after large overnight (US) moves; foreigners drive the open overreaction, individuals the intraday reversal. | abstract only |
| E3 | "Overnight versus Intraday Momentum and Investor Heterogeneity: Evidence from the Korean Equity Market" (2014-2017 sample) https://journals.sjp.ac.lk/index.php/afr/article/view/7881 | Tug of war in Korea: retail attention trading acts on the overnight leg, institutional arbitrage on the intraday leg; retail effect weakens in pessimistic / down markets. | abstract only |
| E4 | Berkman, Koch, Tuttle, Zhang (2012, JFQA), "Paying Attention: Overnight Returns and the Hidden Cost of Buying at the Open" https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/paying-attention-overnight-returns-and-the-hidden-cost-of-buying-at-the-open/F9AAD159B512C651F09D5D52011D88E0 | US: high-attention stocks have elevated overnight returns and daytime reversal; the open is overpriced for retail buyers. A Korean KOSDAQ counterpart exists by title only (Choi and Hahn 2016, DOI 10.22510/kjofm.2016.33.4.005). | US solid; KOSDAQ paper UNVERIFIED |
| E5 | Cheon (2020) https://koreascience.kr/article/JAKO202013150643330.page | Korean stocks with the highest average overnight returns are overpriced (negative subsequent risk-adjusted returns): overnight strength is buying pressure, not information. | abstract only |
| E6 | Korean MAX / lottery papers: https://emerald.com/insight/content/doi/10.1108/JDQS-09-2023-0031 ; Byun, Jeon, Kim (2023) https://ideas.repec.org/a/taf/applec/v55y2023i3p319-331.html ; https://koasas.kaist.ac.kr/handle/10203/304298 | Stocks with extreme positive daily returns underperform afterwards; effect concentrated in retail-heavy, high-volume names. Argues against holding recent big gainers for days. | abstract only |
| E7 | Yun and Cho (SNU, 1995-2005) https://s-space.snu.ac.kr/handle/10371/32298?mode=full ; Sim and Kim (JDQS, 1999-2021) https://emerald.com/insight/content/doi/10.1108/JDQS-02-2021-0005/full/html | Short-term reversal exists in Korea and is stronger in high-turnover / illiquid stocks, BUT contrarian profits disappear once effective spreads are charged. | abstract only; the cost warning is the important part |
| E8 | Large one-day moves, KOSPI distribution-sector stocks 1993-2022: https://koreascience.or.kr/article/JAKO202308156805283.do ; https://koreascience.or.kr/article/JAKO202314639674470.do | Positive cumulative returns after >=10% one-day falls (reversal); after large rises on HIGH volume the drift is insignificant. One sector only. | abstract only, narrow sample |
| E9 | Nagel (2012, RFS), "Evaporating Liquidity" https://www.nber.org/papers/w17653 | Reversal (liquidity-provision) returns rise sharply with market volatility. Implies a bull-market-only filter would remove the best periods for fade strategies. | US solid; not Korea |
| E10 | KOSDAQ turn-of-month (2022, Seonmul yeongu) https://doaj.org/article/5c55b306a4fe48ba8da0909e1e20fc49 ; older KOSPI/KOSDAQ TOM study https://koreascience.kr/article/JAKO201507964683903.pdf | TOM effect significant on KOSDAQ, linked to foreign net buying; less stable than KOSPI. Index-level, a fraction of a percent per day. | abstract only |
| E11 | Forced liquidation practice: Kiwoom help https://download.kiwoom.com/flash_help_new/0369.htm ; Hankyung dictionary https://kbthink.com/dictionary/view.html?dictId=KED-00000903 | Unpaid "misu" and under-collateralised credit positions (about 140% maintenance) are sold by the broker in the OPENING AUCTION with market orders, one to two sessions after the shortfall. A price-insensitive seller at the open after sharp drops. | practice documented; size not quantified |
| E12 | Securities transaction tax 2026: https://asiae.co.kr/en/article/2025120109040485489 ; https://globaltaxnews.ey.com/news/2026-0126 | From 2026-01-01: KOSDAQ 0.20%, KOSPI 0.05% + 0.15% rural tax = 0.20%. 2025 was 0.15% all-in. | verified |
| E13 | Tick sizes (2023-01-25 reform) https://news.mtn.co.kr/news-detail/2022110114103274390 | <2,000: 1; <5,000: 5; <20,000: 10; <50,000: 50; <200,000: 100; <500,000: 500; else 1,000 KRW. | news-level |
| E14 | Short-term-overheat notices (KIND) https://kind.krx.co.kr/external/2025/03/07/000958/20250307002325/99427.htm ; market-warning summary https://kbthink.com/stock/market-warning.html ; rule change report https://www.hankyung.com/article/2025122438051 | Overheat: close >= 130% of 40-day average, 2-day turnover >= 600% and volatility >= 150% of 40-day averages -> 30-minute call auctions for 3 days (a 2026 KOSDAQ notice shows 10 days). Investment-warning: +60% in 5 days / +100% in 15 days (criteria reportedly being changed to index-relative in 2026). | thresholds partly UNVERIFIED for 2026 |
| E15 | Volatility interruption https://news.bizwatch.co.kr/article/market/2025/02/27/0031 | Dynamic VI +-3% (KOSPI200) / +-6% (others), static VI 10%; 2-minute call auction on KRX. | news-level |
| E16 | Market structure change: NXT alternative venue (pre-market 08:00-08:50 since 2025-03) and KRX after-market 16:00-20:00 since 2026-09-14 https://www.dailian.co.kr/news/view/1689413 | Price discovery before the KRX open and after the KRX close now exists for many stocks. A structural break INSIDE the sealed holdout for every open/close effect. | verified as events; effect on gaps unknown |
| E17 | Price-limit history https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T5.jsp ; magnet effect, Du, Liu, Rhee https://hermes-ir.lib.hit-u.ac.jp/hermes/ir/re/13490/wp2005-17a.pdf | +-30% since 2015-06-15; prices accelerate toward the limit. | verified / old sample |

Not found (searched, nothing usable): a post-2015 Korean study of next-day returns after limit-up
closes; any net-of-cost DAILY reversal or gap study for KOSPI/KOSDAQ; any Korean study of
range-contraction patterns (NR7, inside day). Those parts of the proposal are speculation and are
labelled as such.

UNVERIFIED from memory (the lead should check before costing 2015-2022): the all-in sell tax was
about 0.30% until 2019-05, 0.25% from 2019-06, 0.23% in 2021-2022, 0.20% in 2023, 0.18% in 2024,
0.15% in 2025, 0.20% in 2026. A flat 0.20% understates training-period costs by 0.05-0.10% per trade,
which is material for H1.

---------------------------------------------------------------------------------------------------

## 2. Common definitions (used by every hypothesis)

All quantities for signal day t use bars up to and including t only.

Per stock-day, raw fields O, H, L, C, V, Amt, Chg, Mcap, Shares.

- halted(t): O = 0 or H = 0 or L = 0 or V = 0.
- ref(t) = C(t) - Chg(t). The exchange reference price of day t. It is published before the open,
  so using ref(t) on day t is not look-ahead. On ordinary days ref(t) = C(t-1).
- ca(t) (corporate-action day): |ref(t) / C(last non-halted day before t) - 1| > 0.0005.
- Adjusted close AC: back-adjust C by the cumulative product of ref(t)/C(t-1) on ca days. Use AC
  for anything that spans more than one day (moving averages, multi-day returns, highs).
- r(t) = C(t)/ref(t) - 1 (day return). gap(t) = O(t)/ref(t) - 1. rng(t) = H(t)/L(t) - 1.
- CLV(t) = (C - L)/(H - L); 0.5 if H = L.
- ADR20(t) = mean of rng over the last 20 non-halted days ending at t.
- reach60(t; T) = share of the last 60 non-halted days ending at t with H/O - 1 >= T.
- medAmt20(t) = median Amt over the last 20 non-halted days ending at t.
- ret_n(t) = AC(t)/AC(t-n) - 1.
- limit-up close: C = H and r >= +29.5% (+14.5% before 2015-06-15). limit-down close: C = L and
  r <= -29.5%. Locked all day: O = H = L = C at the limit.
- tick(p): E13 table. floor_tick / ceil_tick round a price down / up to a valid tick. (Before
  2023-01-25 ticks were coarser; using the current table for all dates is an error of at most one
  old tick. The one-tick-through robustness run covers it.)

### 2.1 Base universe U(t; T) - and why a +3-5% target is reachable in it

A stock is in U(t; T) when ALL hold:

1. Market is KOSPI or KOSDAQ; common share (6-digit code ends in "0"); Name does not contain
   "스팩" or "리츠".
2. At least 120 trading days of history (drops new listings, whose first-day band has been
   60-400% of the offer price since 2023-06).
3. C(t) >= 2,000 KRW (one tick is then at most 0.25% of price).
4. medAmt20(t) >= 5 billion KRW and Amt(t) >= 3 billion KRW.
5. Mcap(t) >= 100 billion KRW.
6. No halted day in the last 20 trading days; no ca day in [t-4, t].
7. Designation proxies (flags are not in the data): exclude if ret_5(t) >= +45%, or
   ret_15(t) >= +75%, or [C(t) >= 1.30 x mean(AC, 40 days) AND mean(V/Shares, last 2 days) >=
   5 x mean(V/Shares, 40 days)], or limit-up close on t.
   Live trading additionally drops anything the KIS quote flags as administrative issue,
   investment warning/risk, short-term overheat or liquidation trading. Live is therefore stricter
   than the backtest; the gap is in the safe direction.
8. REACHABILITY: ADR20(t) >= 5.0% AND reach60(t; T) >= 20%.

Why 8 guarantees reachability: reach60 is the stock's own realised frequency, over the last 60
sessions, of trading at least T above its opening price inside one day. Requiring 20% means the
target was touched from the open on at least 12 of the last 60 days, unconditionally; the entry
conditions below (gap-down, capitulation) raise that further. ADR20 >= 5% is the redundancy check
on the more recent month. Both are trailing, so no look-ahead. The filter is deliberately absolute
(not "top N"), so in quiet years the universe shrinks instead of admitting stocks that cannot reach
the target. Expected size on the full KRX file: roughly 100-200 names in quiet years (2017, 2019),
300-500 in 2020-2021 and 2025-2026. Trade counts below are quoted for about 300 names.

Fallback data (top-200 / top-150 members only): same rules minus item 5. Expect 30-90 names, almost
all KOSDAQ-150; trade counts scale down by about 4x. Do not lower ADR20 below 5% to compensate; if
anything must give, use T = 3% with reach60(3%) >= 20%.

### 2.2 Portfolio, sizing, costs (common)

- Equity E = cash + positions at the last close. Slot s = 10% of E. At most 10 open positions.
  Sum of open positions + resting buy orders never exceeds E (cash account, 100% margin, no misu).
- Order size cap: 1% of medAmt20(t).
- One position per stock. No re-entry in a stock for 2 trading days after a losing exit.
- Drawdown governor (fixed, not tuned): when E is 10% below its high-water mark, slot = 5%;
  when 18% below, no new entries for 20 trading days.
- Exit when the planned exit bar is halted: sell at the first later non-halted open. If the stock
  never trades again in the file, book -100%.
- Closing sale when the stock is locked limit-down at the close (C = L at the limit): assume no
  fill; sell at the next open that is not locked.
- Costs: commission 0.015% per side, sell tax by the historical schedule (or 0.30% flat in training
  as the conservative choice), slippage 0.10% on every auction market order (opening or closing),
  0 on a limit fill at the target, 0.20% on any market order sent at 09:02. Round trip is about
  0.33-0.45%.
- Benchmark note for the lead: the natural universe of this lens is mostly KOSDAQ. Fix which index
  "its index" is BEFORE running anything (suggested: trade-count-weighted blend of KOSPI and KOSDAQ,
  weights from the training period). In the holdout KOSPI roughly doubled and KOSDAQ fell; the
  choice decides the pass/fail more than any parameter here.

### 2.3 Grid discipline (applies to every hypothesis)

Each grid below has at most 4 parameters x 3 values. Do NOT run the 81-cell factorial. Run the
base cell plus one-at-a-time moves (9 cells). Promote a hypothesis only if the base cell and at
least 6 of its 8 neighbours are positive after costs in training; pick the finalist by plateau,
never by the best cell.

---------------------------------------------------------------------------------------------------

## 3. Hypotheses (ranked by prior confidence)

### H1 - Gap-down open fade (opening-auction limit buy, same-day target or closing auction)
Prior that it passes the sealed holdout: 0.16 in mode P, about 0.05 in mode R (see "capital use").

Mechanism. A liquid, volatile, retail-heavy stock opens 2-6% below the reference price. Who sells
the open: (a) brokers executing forced liquidation of misu/credit positions with market orders in
the opening auction (E11), (b) foreign/institutional positive-feedback orders reacting to overnight
news (E1, E2), (c) panicked holders using the auction because it is the first exit after the close.
All three are price-insensitive and concentrated in one print. Who buys later in the day:
individuals trading against the gap (E1). We stand in front of that flow at the one print where
supply is forced, and sell to it through a resting limit. It should persist because the sellers are
constrained (margin rules, mandates), not mistaken; it is capacity-limited, which a retail account
does not feel.
The known way it loses: the gap is real stock-specific bad news (rights issue, fraud, earnings).
Those gaps are larger and continue. Hence the band (lower bound G_max) and the exclusion of prior
crash days.

Rule.
- Signal day t (after the close): candidates = U(t; T) with T = 4%, excluding r(t) <= -20% and
  limit-down closes on t.
- Rank: z3 = ret_3(t) / ADR20(t), ascending (most sold-off relative to own volatility first). Ties:
  higher medAmt20 first.
- Limit price for day t+1: g = clip(k x ADR20(t), 2%, 6%) with k = 0.5;
  Lim = floor_tick(ref(t+1) x (1 - g)).
- Mode R (strictly resting): 08:40 place limit buys at Lim for the top K = 6 candidates, size s.
  08:57 guard: cancel an order whose indicated opening price is below ref x (1 - G_max),
  G_max = 12%. 09:02 cancel everything unfilled.
- Mode P (FLAGGED: needs one quote poll at 08:57, no monitoring): poll the indicated opening price
  of all candidates; place limit buys at Lim only for the top K = 6 (by rank) whose indicated gap is
  inside [-G_max, -g]; 09:02 cancel unfilled.
- Backtest fill (both modes): a trade exists iff not halted and
  ref x (1 - G_max) <= O(t+1) <= Lim. Fill price O(t+1) x (1 + 0.10%). Mode R: only the top K by
  rank had orders, so only those can fill. Mode P: take the top K by rank among all stocks that
  satisfy the fill condition. Robustness: require O(t+1) <= Lim - 1 tick (orders exactly at the
  auction price are allocated, not guaranteed).
  NOTE this is an OPEN-ONLY order. Do not apply the generic "fills if Low <= limit" rule here.
- Exit, same day: at 09:02 place a "conditional limit" sell (조건부지정가: limit during the session,
  converts to a market order in the closing auction) at P_T = ceil_tick(fill x (1 + T)).
  Backtest: if H(t+1) >= P_T -> sold at P_T (robustness: H >= P_T + 1 tick). Otherwise sold at
  C(t+1) x (1 - 0.10%). No stop: the closing auction is the stop. Maximum holding time: one session.
- Market filter: none (E9: fade returns are largest in stressed markets; the exposure cap below is
  the protection instead).
- Exposure cap: K = 6 x 10% = 60% of equity at most in this strategy on any day.

Fixed now: T = 4%; k = 0.5 with clip [2%, 6%]; G_max = 12%; K = 6; s = 10%; rank z3; state filter
none; exit at the same-day close; no market filter.

Grid (one-at-a-time):
- k in {0.35, 0.5, 0.7}
- T in {3%, 4%, 5%}
- prior-state filter in {none; washout: ret_3(t) <= -8%; uptrend: AC(t) > 60-day mean of AC}
- time exit in {same-day closing auction; next-day closing auction with the target resting on both
  days and no stop}

Capital use (decisive, stated plainly). In mode R a resting order fills on roughly 6-10% of
stock-days, so 6 orders give about 0.4-0.6 fills a day, about 100-150 trades a year, average
exposure under 5% of equity. Even with a real edge of +0.3% net per trade that is +0.3% to +2% a
year: it cannot beat an index. Mode P directs the same 6 slots to stocks that are actually opening
in the band (about 15-25 qualify on an average day in a 300-name universe, a handful on quiet days),
giving about 800-1,200 trades a year. Mode P is therefore the real proposal; mode R is the
fallback that proves the effect on exactly executable fills. The backtest is equally exact for
both; the live risk in mode P is the difference between the 08:57 indication and the 09:00 print,
which is harmless when the open comes in above Lim (no fill) and harmful only when it collapses
through the band floor in the last three minutes.

Expected statistics (priors): target hit 30-38%; positive trades 52-56%; average result of
non-target exits -0.8% to -1.5%; gross mean +0.5% to +0.9%; net mean +0.1% to +0.5% per trade;
holding 6.5 hours; trades clustered (about 40% of trades on 10% of days); worst plausible day
-5% of equity (6 positions, -8% each).

Falsifiers (training 2015-07..2021-12, base cell):
- net mean per trade <= 0, or day-clustered t-statistic < 2;
- gross open-to-close mean of in-band fills does not exceed the universe's unconditional
  open-to-close mean by at least 0.3 percentage points (no fade effect to harvest);
- more than half of total profit comes from the best 5% of trading days;
- negative net result in 3 or more of the 7 calendar years;
- result turns negative under the one-tick-through rule or the strict O <= Lim - 1 tick rule;
- mode P positive but mode R per-trade mean is not positive (then the "edge" is a selection
  artefact of the poll, not the gap).

Daily-bar pitfalls: (1) look-ahead through selection: in mode P the stock set depends on O(t+1),
legitimate only if the 08:57 poll exists; never rank on anything from day t+1 other than the open.
(2) High after entry is valid for the target because entry is the first print of the day; this is
the one design in this document with no intra-bar ordering problem. (3) Limit-down opens: a buy
limit DOES fill at a limit-down open (buyers are the scarce side) and the position cannot be sold;
G_max is what excludes them, so report the guard-off run to show the tail (2023-04 multi-day
limit-down chain stocks). (4) ca days: use ref(t+1), never C(t). (5) Short-term-overheat stocks
trade in 30-minute call auctions; an intraday target fill is then much less likely than the High
suggests; the proxy in U removes most, not all. (6) Opening-auction size: a 5-10 million KRW order
can be several percent of the auction in a 5 billion KRW/day stock; the 0.10% slippage is a guess to
be checked against live fills. (7) Structural break: NXT pre-market since 2025-03 moves part of the
gap formation to 08:00-08:50; the KRX open may already be partly "faded" in the holdout.
(8) Orders must be routed to KRX explicitly (not smart-routed) to take part in the auctions.

---------------------------------------------------------------------------------------------------

### H2 - Capitulation bar, next-day dip limit, target within 3 sessions
Prior that it passes the sealed holdout: 0.15.

Mechanism. Signal: a wide-range down day that closes in the bottom quarter of its range in a
liquid volatile stock. Sellers at and after such a close are stop-loss sellers, forced-liquidation
accounts one or two sessions later at the open (E11) and funds cutting risk. The buyer of the next
dip is paid for supplying immediacy (short-term reversal, E7, E8; larger when volatility is high,
E9). Entering with a limit BELOW the reference price, instead of at the open, avoids paying the
attention premium at the open (E4) and collects the forced selling. The warning in E7 (spreads eat
reversal profits) is addressed by trading only names with a tick <= 0.25%, by entering and taking
profit with limit orders (no spread paid on those two legs) and by using auctions for the rest.

Rule.
- Signal day t: stock in U(t; T), T = 4%, and
  (a) r(t) <= -a x ADR20(t-1), a = 1.0 (a fall at least as large as its average daily range);
  (b) CLV(t) <= 0.25;
  (c) r(t) > -20%, not a limit-down close, t is not a ca day.
- Rank when signals exceed free slots: r(t)/ADR20(t-1) ascending (deepest relative fall first).
  At most 5 new orders per day.
- Entry day t+1: before the open, day limit buy at
  Lim = floor_tick(ref(t+1) x (1 - d)), d = clip(0.5 x ADR20(t), 2%, 6%). It takes part in the
  opening auction and rests all day. Pre-open guard as in H1 (cancel if indicated open is below
  ref x 0.88; backtest: no trade if O(t+1) < ref x 0.88).
  Backtest fill: if L(t+1) <= Lim, filled at min(O(t+1), Lim), plus 0.10% only when filled at the
  open. Robustness: require L(t+1) <= Lim - 1 tick.
- Target: P_T = ceil_tick(fill x 1.04).
- Entry day exit handling:
  - filled at the open (O <= Lim): 09:02 batch places a day limit sell at P_T; counts if
    H(t+1) >= P_T.
  - filled intraday (O > Lim): no sell order rests that day. At the 15:20 batch, if the last price
    is >= P_T, sell at market in the closing auction. Backtest (lead's convention): hit only if
    C(t+1) >= P_T; book the sale at P_T (conservative; live would receive the close).
- Following days u = t+2, t+3 (N = 2 sessions after the entry day): before the open, day limit
  sell at P_T; fills at max(O(u), P_T) if H(u) >= P_T. On the last day the order is a conditional
  limit (조건부지정가) so that it becomes a market order in the closing auction: time exit at
  C(t+3) x (1 - 0.10%).
- Stop (close-based, catastrophic only): if C(u) <= fill x (1 - 8%) on any day, market sell at the
  next open. A close-based stop is evaluated after that day's High, so on days after the entry day
  a bar with H >= P_T and C <= stop is a target fill, not a stop (no ordering ambiguity). On the
  entry day with an intraday fill the close-only rule above already applies.
- Market filter: none in the base (E9).

Fixed now: T = 4%; a = 1.0; CLV <= 0.25; d = 0.5 x ADR20 clipped [2%, 6%]; N = 2 sessions after the
entry day; stop -8% on the close; 5 new orders per day; s = 10%; no market filter.

Grid (one-at-a-time):
- a in {0.8, 1.0, 1.3}
- d in {0 (limit at the reference price), 0.25 x ADR20, 0.5 x ADR20}
- T in {3%, 4%, 5%}
- N in {1, 2, 4}

Expected statistics (priors, about 300 names): about 900 signals a year, limit filled on about
35%, about 250-300 trades a year after slot limits; target hit within the window 48-55%; average
non-target exit -3.0% to -3.6%; holding 1.5-2 sessions; gross mean +0.4% to +0.9%, net mean 0% to
+0.5%; average exposure 15-25% of equity.

Falsifiers (training, base cell):
- net mean <= 0 or day-clustered t < 2;
- hit rate below break-even p* computed from the realised average loss;
- signals whose limit was NOT reached have a 3-day forward return (from the t+1 open) more than
  1 percentage point higher than filled ones AND filled ones are not positive: the limit entry is
  pure adverse selection;
- profit concentrated in 2020-03..2020-06 (more than 50% of the training total);
- d = 0 neighbour (near-certain fill) strongly negative while base positive only through a small
  number of trades (< 150 a year).

Daily-bar pitfalls: (1) intraday fill followed by a same-day High above the target must NOT be
booked as a win; only the close test is allowed on the entry day. (2) min(O, Lim) is right for an
auction participant, but Low = Lim exactly does not guarantee a fill (queue); use the one-tick
robustness. (3) Signals cluster on market-crash days; with 5 orders a day and 10 slots the book
fills in two days and then sits through the worst of a multi-day slide. Report results with the
cluster days removed. (4) ca days between entry and exit: recompute P_T and the stop from ref on
the ca day (or simply exit at the open of a ca day). (5) A stock halted after entry (disclosure,
embezzlement) is the uncapped tail; apply the -100% rule when it never reopens. (6) The 15:20
decision uses the 15:20 price, the backtest the close.

---------------------------------------------------------------------------------------------------

### H3 - Strong-close attention carry (closing-auction buy, exit next day)   [FLAGGED EXECUTION]
Prior that it passes the sealed holdout: 0.10.

Flag. The entry is at the close of the signal day, so the signal must be evaluated around 15:18
from a one-off quote snapshot (a fixed clock time, not monitoring) and the order sent into the
closing auction. The backtest can only use the finished daily bar. That is a mild look-ahead
(15:18 values versus final close, range and traded value) and it sits outside the "signals after
the close" baseline. Since 2025-03 (NXT after-market) and 2026-09-14 (KRX after-market) the same
names can be bought after the official close with the full bar known, but at prices that are not
in the data.

Mechanism. A stock that closes strongly on very high traded value is on every retail screen
overnight (top gainers, top traded value). Individuals' first chance to act is the next opening
auction, which they bid up; the open is overpriced and the day session gives it back (E3, E4, E5).
The overnight holder is selling to that attention-driven opening demand. The same literature says
the DAY session after the gap is the losing leg, and the lottery evidence (E6) says holding such
names for days loses. So the profitable print, if any, is the next open, not a later target.

Rule.
- Pre-computed the previous evening: universe U(t-1; T), T = 4%. Market filter: the stock's own
  index (KOSPI or KOSDAQ) closed above its 20-day mean on t-1.
- Snapshot at 15:18 on day t (backtest: final bar of t):
  (a) +8% <= r(t) <= +22% (upper bound keeps away from the limit and from lock-outs);
  (b) CLV(t) >= 0.75;
  (c) Amt(t) >= 3 x medAmt20(t-1) and Amt(t) >= 20 billion KRW;
  (d) not halted, not a ca day, U proxies re-checked with day t included.
- Rank: Amt(t) descending. At most 5 new positions per day, s = 10%.
- Entry: market buy in the closing auction of day t. Backtest: C(t) x (1 + 0.10%); no fill on a
  limit-up close.
- Exit X1 (base, target is binding): before the open of t+1, conditional limit sell at
  P_T = ceil_tick(fill x 1.04). Fills at max(O(t+1), P_T) if H(t+1) >= P_T, otherwise market in the
  closing auction of t+1.
- Exit X2 (alternative): limit sell at P_T in the opening auction; at 09:02 cancel and sell at
  market. Backtest: O(t+1) x (1 - 0.20%), or O(t+1) if O(t+1) >= P_T.
  HONESTY NOTE: X2 is economically a market-on-open sale; the +4% target binds only when the gap
  itself exceeds 4%. It satisfies the letter of the owner's requirement, not its spirit. The lead
  must decide whether X2 is admissible before looking at results.
- No stop (holding is at most one session). Closing-lock rule from 2.2 applies.

Fixed now: r band [+8%, +22%]; CLV >= 0.75; Amt >= 3 x median and >= 20 billion KRW; T = 4%; exit X1;
market filter on.

Grid (one-at-a-time):
- lower bound of r in {+6%, +8%, +12%}
- exit in {X1, X2}
- T in {3%, 4%, 5%}
- market filter in {on, off}

Expected statistics (priors): 400-600 signals a year, about 350 trades. X1: target hit 40-48%,
non-target exits average -2.8% to -3.5%, gross mean about -0.2% to +0.4%, net mean about -0.6% to
0%: my own expectation is that X1 FAILS, because it holds through the reversal leg. X2: positive
trades 55-60%, gross mean +0.6% to +1.2% if the overnight premium in such names is as large as
practitioners claim (unverified), net +0.2% to +0.8%, target reached on 12-20% of trades.

Falsifiers (training): mean overnight return C(t) -> O(t+1) of selected names <= +0.5% gross
(nothing to carry); X1 net mean <= 0 (expected; then H3 survives only as X2, if admitted); profit
concentrated in 2020-2021; result reverses when the signal is recomputed with deliberately degraded
inputs (replace C(t) by the midpoint of C(t) and the day's typical price (H+L+C)/3 in conditions
(a) and (b)), which would show the edge lives in the last ten minutes that the 15:18 snapshot
cannot see.

Daily-bar pitfalls: (1) the look-ahead described in the flag. (2) Closing-auction buys in names
that run into the upper limit do not fill or fill partially. (3) Stocks closing this strongly are
the population that gets short-term-overheat or investment-warning designations the next day
(30-minute call auctions; in the worst case a one-day halt): the U proxies are essential, and the
live flags must be checked at 15:18. (4) E6: any variant that extends the holding period beyond
t+1 is betting against the lottery evidence. (5) Expiry days (second Thursday): closing prints of
index members are distorted by program trades; exclude entries on those closes for KOSPI200 names
or at least report them separately.

---------------------------------------------------------------------------------------------------

### H4 - Ignition day, quiet pullback, limit at the half-way level (expansion -> contraction -> re-expansion)
Prior that it passes the sealed holdout: 0.05.

Mechanism (speculative; no Korean study found). An "ignition" day (large gain, large volume, strong
close) creates attention that persists for days. The following low-range, low-volume days show
that sellers are done; day-traders who chased the ignition day sell the pullback, and the half-way
level of the ignition move is a common reference for buyers. Counter-evidence is real: E6 says
recent extreme gainers underperform, E8 says large rises on high volume have no reliable drift.
This is the weakest idea here; it is included because it is the only executable form of
"contraction followed by expansion" without a stop-buy order, and because it enters on a pullback
with a limit, not on the breakout (the family that already failed).

Rule.
- Ignition day d: r(d) >= +12%; CLV(d) >= 0.6; Amt(d) >= 3 x medAmt20(d-1); stock passed items
  1-6 of U on d-1; not a limit-up close; not a ca day.
- Levels (in adjusted prices): M = C(d) - rho x (C(d) - ref(d)) with rho = 0.5;
  S = ref(d) (the full retracement).
- For each day u = d+2 .. d+W (W = 5), while no position was opened from this ignition:
  place an order for day u only if ALL hold on u-1:
  quiet day: rng(u-1) <= 0.6 x rng(d) and V(u-1) <= 0.5 x V(d);
  intact: every close from d+1 to u-1 is >= S x 1.03 and no day since d has r >= +12% (a new
  ignition restarts the count from that day);
  stock in U(u-1; T) (items 7 and 8 included), T = 4%.
  Order: day limit buy at Lim = floor_tick(min(M, ref(u))). Backtest fill: L(u) <= Lim at
  min(O(u), Lim).
- Rank when orders exceed free slots: Amt(d)/medAmt20(d-1) descending. At most 5 new orders a day.
- Exit: target P_T = ceil_tick(fill x 1.04), entry-day handling exactly as in H2; then day limit
  sells on the next N = 3 sessions, the last one as a conditional limit (closing auction).
  Stop: close < S -> market sell at the next open.

Fixed now: ignition +12%, CLV >= 0.6, volume 3x; rho = 0.5; W = 5; quiet-day thresholds 0.6 and
0.5; T = 4%; N = 3; stop at S.

Grid (one-at-a-time):
- ignition threshold in {+8%, +12%, +18%}
- rho in {0.382, 0.5, 0.618}
- T in {3%, 4%, 5%}
- W in {3, 5, 8}

Expected statistics (priors): about 1,000-1,300 ignition days a year in 300 names, orders on about
half, fills on about 40% of those, about 200-250 trades a year; target hit 45-52%; average
non-target exit -3.5%; holding about 2 sessions; net mean -0.4% to +0.4%.

Falsifiers: net mean <= 0 in training (expected with probability above one half); no difference
between "quiet-day" setups and a control that drops the quiet-day condition (then contraction adds
nothing); performance entirely from 2020-2021.

Daily-bar pitfalls: same intraday-fill rule as H2; levels must be carried in adjusted prices across
ca days; ignition names are designation candidates (proxies in U applied on every u-1); the
ignition day itself must be judged on its own bar only (no peeking at d+1 to decide it "held").

---------------------------------------------------------------------------------------------------

## 4. Calendar effects: diagnostics only, no hypothesis

No calendar rule is proposed. Reason: the documented Korean effects (E10 and the day-of-week
literature) are index-level and worth a few tenths of a percent per event at best; that is below
one round trip (0.33-0.45%) and has nothing to do with a +3-5% single-stock target.

Pre-registered REPORT-ONLY splits for every hypothesis (no parameter may be set from them):
turn-of-month window (last trading day and first three of the month) versus the rest; Monday
entries versus the rest; monthly option-expiry day (second Thursday) entries and exits versus the
rest; days following an index fall of 3% or more versus the rest; before versus after 2025-03-04
(NXT start) inside the holdout.

---------------------------------------------------------------------------------------------------

## 5. What I would NOT do in this lens

1. Gap-and-go (buy gap-ups for same-day continuation). Contradicted by E1-E3; and not executable
   without a stop-buy order or a 09:01 market order whose price is not in the data.
2. Market-on-open buys the morning after a strong day or a breakout. That is buying the overpriced
   print (E4) of the same family that already failed.
3. Any unconditional or "prior-day momentum" open-to-close trade. No evidence-backed prior-day
   signal makes the open cheap; only the gap itself does, and only a limit order can condition on it.
4. Limit-up chasing or anything bought above +22% on the day: not fillable at a lock, magnet effect
   (E17), designation and single-price-auction risk (E14), lottery evidence (E6), and daily bars
   cannot model the queue.
5. Intraday stop-losses, trailing stops, breakout stop-entries, NR7/inside-day breakout entries.
   They need tick monitoring, and the unknown order of High and Low inside a bar makes their
   backtest fiction.
6. Booking a target hit on the entry day of an intraday limit fill from the High.
7. Calendar-only rules (section 4).
8. Stocks under 2,000 KRW, under 5 billion KRW/day, new listings, preferred shares, SPACs.
9. A bull-market-only filter on the fade strategies H1/H2 (E9: it removes their best periods);
   conversely no fade without an exposure cap.
10. Using broker margin (misu) to place more resting orders than cash in order to "fix" low fill
    rates. It is leverage, and it is the mechanism (E11) these rules trade against.
11. Averaging down, extending the time exit, or widening the stop after entry.
12. Treating the +3-5% target as the source of edge, or tuning T to the best backtest cell.
13. Full-factorial grids or adding filters after seeing training results.
14. Costing 2015-2022 at 0.20% tax if the real schedule was higher.

---------------------------------------------------------------------------------------------------

## 6. Summary table

| ID | Entry | Exit | Needs beyond resting orders | Prior pass |
|----|-------|------|------------------------------|-----------|
| H1 | Opening-auction limit buy 2-6% below ref (gap-down only) | +4% conditional limit, else same-day closing auction | Mode P: one quote poll at 08:57 (mode R: none, but capital use too low) | 0.16 (mode R 0.05) |
| H2 | Day limit buy below ref the day after a capitulation bar | +4% limit for up to 3 sessions, -8% close stop, closing-auction time exit | 15:20 check on the entry day | 0.15 |
| H3 | Closing-auction market buy of strong-close, high-value names | next day: +4% conditional limit / close (X1) or open (X2) | 15:18 snapshot; X2 makes the target non-binding | 0.10 |
| H4 | Day limit buy at the 50% level after an ignition day and a quiet day | +4% limit for up to 4 sessions, close stop at ignition base | 15:20 check on the entry day | 0.05 |

Probability that at least one of the four passes all pre-set criteria: about 0.3. "Nothing passes"
is the single most likely outcome and should be reported as such if it happens.
