# F1 - Korean market facts for a realistic cost and fill model

Prepared 2026-12-25 by the facts researcher (blind round; no other panel files read).

## How to read the confidence labels

- **VERIFIED** = I read the primary source text myself in this session. Only the KIS official
  GitHub repository (koreainvestment/open-trading-api, commit f098dc7, 2026-11-30) could be read
  directly: the session network policy blocked direct page fetches of krx.co.kr, law.go.kr,
  koreainvestment.com, taxtimes.co.kr and hanwhawm.com.
- **LIKELY** = from a web-search result. Where the search engine quoted a primary page
  (law.go.kr, regulation.krx.co.kr, fsc.go.kr, KIS fee page) I say "primary page via search";
  otherwise it is press / broker guide / blog.
- **MEMORY** = my own recollection, not confirmed in this session. Treat as a hypothesis.

No number below was invented. Where I give my own judgment (slippage), it is labelled JUDGMENT.

---

## 1. Securities transaction tax on sales (STT + rural special tax)

Tax is charged on the SELL amount only, win or lose. KOSPI = STT + 0.15% rural special tax;
KOSDAQ = STT only (no rural tax). The all-in rate has been identical in both markets every year.

| Trade date (execution) | KOSPI STT | KOSPI rural | KOSPI total | KOSDAQ total | Confidence |
|---|---|---|---|---|---|
| 2015-01 .. 2019-05-29 | 0.15% | 0.15% | 0.30% | 0.30% | LIKELY (press + PwC, 2019) |
| 2019-05-30 .. 2020-12 | 0.10% | 0.15% | 0.25% | 0.25% | LIKELY (PwC Samil commentary Jun 2019; press) |
| 2021 .. 2022 | 0.08% | 0.15% | 0.23% | 0.23% | LIKELY (press: KOSDAQ 0.23% in 2021; KOSPI split from memory) |
| 2023 | 0.05% | 0.15% | 0.20% | 0.20% | LIKELY (press) |
| 2024 | 0.03% | 0.15% | 0.18% | 0.18% | LIKELY (press) |
| 2025 (from sells executed 2024-12-27, i.e. settling 2025) | 0% | 0.15% | 0.15% | 0.15% | LIKELY (broker notices) |
| 2026 (from 2026-01-01) | 0.05% | 0.15% | 0.20% | 0.20% | LIKELY (law.go.kr Enforcement Decree art. 5 via search: KOSPI 5/10,000, KOSDAQ 20/10,000, KONEX 10/10,000) |
| 2027 | no change found | | 0.20% assumed | 0.20% assumed | UNRESOLVED |

- The 2019 cut applied to trades executed from 2019-05-30 (settled from 2019-06-03).
- The 2026 increase reverses the cuts that had been tied to the financial investment income tax,
  which was abolished. The earlier plan (KOSPI STT 0, KOSDAQ 0.15% permanently) was withdrawn.
- 2027: none of my searches (tax press, PwC flash on the Aug-2026 tax revision bill, blogs) showed a
  scheduled change of the STT rate for 2027. I could not read the MOEF bill text. Use 0.20%.
- Exact day boundaries at year turn follow the settlement-date convention (a sell executed on the
  last two trading days of a year is taxed at next year's rate). For a backtest this is second order.

Sources: https://www.law.go.kr/법령/증권거래세법 ; https://taxtimes.co.kr/news/article.html?no=272624 ;
https://www.pwc.com/kr/ko/publications/samil-commentary/samilcommentary_jun2019_kr.pdf ;
https://m.ekn.kr/view.php?key=20250430024492816 ; https://ds-sec.co.kr/bbs/board.php?bo_table=sub06_10&wr_id=751&page=1 ;
https://www.mt.co.kr/economy/2025/12/01/2025120108471236062

## 2. Brokerage commission

- KIS official fee table (primary page via search, table dated 2025-10-27): domestic stocks
  (KOSPI/KOSDAQ/KONEX) via HTS / web / mobile for a BanKIS (online-opened) account:
  **0.0140527% per side on KRX, 0.0130527% on NXT**. ARS 0.2471487%. LIKELY.
- A branch-opened account pays about ten times more online (0.147% reported; 0.491% offline). The
  owner must confirm the account is a BanKIS / online-managed account. LIKELY (press Oct 2026 + KIS notice).
- Exchange/depository pass-through ("yugwan-gigwan jebiyong") is about 0.0036396% per side and is
  what "lifetime free" event accounts still pay. LIKELY (blogs, Samsung event text).
- Range across large brokers: about 0.0036% (event / lifetime-discount accounts) to about 0.015%
  (standard online rate, e.g. Kiwoom 0.015% - MEMORY) for online accounts; 0.1%-0.5% for branch or
  phone orders. LIKELY/MEMORY.
- KIS Open API: no separate usage fee; API orders are charged the same commission as HTS orders.
  LIKELY (a blog quoting the KIS Open API service guide; the official sentence itself not read).

Sources: https://securities.koreainvestment.com/main/customer/guide/_static/TF04ae010000.jsp ;
https://newspim.com/news/view/20261014000916 ; https://algolab.co.kr/blog/broker-api-fees-cost-guide-2026

## 3. Capital gains tax (one paragraph)

A small retail investor pays NO capital gains tax on listed Korean shares sold on the exchange; only
the transaction tax applies. Capital gains tax applies only to a "large shareholder": at the end of
the previous business year, holdings in one stock of KRW 5 billion or more, or a stake of 1% (KOSPI)
/ 2% (KOSDAQ) / 4% (KONEX); rates 20% (25% above KRW 300 million of taxable gain) plus 10% local
surtax. The government proposed lowering the threshold to KRW 1 billion in July 2025 and withdrew
it on 2025-09-15 (threshold stays at KRW 5 billion); press in Aug 2026 reports no new push. The
financial investment income tax ("geumtuse") that would have taxed all gains above KRW 50 million
was abolished (law passed December 2024, MEMORY for the date) and is the stated reason for the 2026
transaction-tax increase. US stocks for a Korean resident: yearly net realized gain on foreign
shares minus a KRW 2.5 million deduction is taxed at 22% (20% + 2% local), self-reported in May of
the following year; no transaction tax. LIKELY (press quoting MOEF; stake thresholds and rates from
a secondary summary).

Sources: https://www.hankyung.com/article/202509153348i ; https://biz.sbs.co.kr/amp/article/20000259536 ;
https://www.seoul.co.kr/news/newsView.php?id=20260525500093 ; https://www.findsemusa.com/hub/guide/overseas-stock-capital-gains

## 4. Tick size

Current table, same for KOSPI, KOSDAQ and KONEX since **2023-01-25** (last change):

| Price (KRW) | Tick | Tick as % of price |
|---|---|---|
| < 2,000 | 1 | 0.05% at 2,000; 0.10% at 1,000; 0.20% at 500; 1% at 100 |
| 2,000 - 4,995 | 5 | 0.10% - 0.25% |
| 5,000 - 19,990 | 10 | 0.05% - 0.20% |
| 20,000 - 49,950 | 50 | 0.10% - 0.25% |
| 50,000 - 199,900 | 100 | 0.05% - 0.20% |
| 200,000 - 499,500 | 500 | 0.10% - 0.25% |
| >= 500,000 | 1,000 | <= 0.20% |

LIKELY (easylaw.go.kr government guide and a broker guide via search; press on the 2023 reform).

Before 2023-01-25 (MEMORY, consistent with press describing "7 bands" and the three changed bands):
KOSPI <1,000: 1; 1,000-5,000: 5; 5,000-10,000: 10; 10,000-50,000: 50; 50,000-100,000: 100;
100,000-500,000: 500; >=500,000: 1,000. KOSDAQ identical up to 50,000 and 100 for everything above.
So before 2023 one tick could be up to 0.5% of price (at 1,000, 10,000 and 100,000).

Consequences: (a) the minimum possible bid-ask spread is one tick = 5 to 25 bp today; (b) a target
of entry x 1.03 must be rounded UP to a valid tick of the TARGET's price band; (c) the upper/lower
limit prices are base price x 1.3 / 0.7 truncated to the tick.

Sources: https://www.easylaw.go.kr/CSA/template/hwp/csm/1701/2-1-2-12/parsed/content.view.html ;
https://www.fnnews.com/news/202301261458119058 ; https://news.mtn.co.kr/news-detail/2022110114103274390

## 5. Daily price limits and trading at the limit

- +-30% of the base price (normally the previous regular-session close) since 2015-06-15, +-15%
  before. Limit prices are truncated to the tick. No limit in liquidation trading (see 10) and for
  ELW / rights. LIKELY (KRX regulation page via search; date from the task brief).
- A stock at the upper limit can still trade: buy orders queue at the limit price and are filled
  only when someone sells at that price. A market buy is treated as an order at the upper limit
  price and joins that queue. In continuous trading the queue is price-time priority, so a late
  order sits behind everything already resting. If the OPENING (or closing) auction price is the
  limit price, the "simultaneous quote" rule applies: time priority is dropped and fills are
  allocated by size rounds with customer orders before proprietary ones. LIKELY for the principle
  (easylaw government guide via search); the round sizes (100 / 500 / 1,000 / 2,000 shares, then
  half, then the rest) are MEMORY.
- Practical answer: yes, a market buy CAN be filled at the upper limit, but only for the quantity
  sellers offer; on a locked limit-up day most of the queue is not filled. The lead's convention
  (no fill when open = high = low = close = upper limit) is right. The mirror case must be added:
  a market SELL cannot be filled on a locked limit-DOWN day, so a "sell at next open" stop exit can
  be stuck for one or more days.
- KIS reserves cash for an order without a price (market order) at the UPPER LIMIT price and
  settles at the fill price. VERIFIED (order_cash docstring). So market-on-open buys can deploy
  only about 1/1.30 = 77% of free cash; a limit buy reserves at its limit price.

## 6. Volatility interruption (VI)

- When triggered, continuous trading in that stock is replaced by a 2-minute single-price call
  auction (with a random end of up to 30 seconds), then continuous trading resumes. No limit on the
  number of triggers per day; no new VI during a call auction. LIKELY (KRX regulation page via search).
- Dynamic VI: reference = last trade price; trigger when the potential execution price deviates by
  3% (KOSPI200 constituents) or 6% (other KOSPI stocks and all KOSDAQ stocks) in continuous
  trading; 2% / 4% in the closing call auction; 1% for derivative underlyings at the close on
  expiry days. LIKELY (numbers appear on the KRX regulation page via search; the row/column layout
  is from MEMORY and matches broker guides).
- Static VI: reference = the opening price (the base price before the open), afterwards the latest
  call-auction price; trigger at +-10% for all stocks. Applies to the opening and closing
  auctions too: if the indicative open is 10% or more away from the base price, the opening
  auction is extended by 2 minutes. LIKELY.
- 2026 context: VI counts are at a record. First half of 2026: 29,357 triggers on KOSPI and 52,008
  on KOSDAQ. LIKELY (press quoting KRX).
- Meaning for a resting limit SELL at +3-5%: a VI never blocks it. The order stays in the book
  during the 2-minute auction and fills at the auction price if that price is at or above the
  limit (price improvement is possible). For KOSDAQ / non-KOSPI200 names a +3-5% target is below
  the 6% dynamic threshold, so the path to the target is normally continuous. The static trigger
  (+10% from the opening price) lies above a +3-5% target measured from an entry at the open.
- Meaning for stops: a close-based stop executed at the next open is unaffected except that a
  gap of 10% or more delays the open by about 2 minutes; the fill is the opening price. An
  intraday stop-LIMIT order can be jumped by a VI auction and left unfilled.

Sources: https://regulation.krx.co.kr/contents/RGL/03/03010409/RGL03010409.jsp ;
https://data.krx.co.kr/contents/MDC/STAT/issue/MDCSTAT224.jsp ; https://kbthink.com/investment/101/vi.html ;
https://biz.sbs.co.kr/amp/article/20000320692

## 7. Sessions, after-hours and Nextrade (NXT)

KRX (KOSPI / KOSDAQ):
- Opening call auction: orders 08:30-09:00, single price at 09:00, random end up to 30 s. LIKELY.
- Continuous 09:00-15:20; closing call auction 15:20-15:30 (random end). LIKELY.
- Pre-open at previous close 08:30-08:40 and post-close at the close 15:40-16:00. MEMORY.
- Until 2026-09-11: after-hours single-price session 16:00-18:00 (10-minute auctions).
  **Since 2026-09-14: abolished and replaced by a KRX after-market 16:00-20:00 with continuous
  trading, limit orders only, same +-30% band from the previous close, VI applies, ETF/ETN
  excluded; unfilled regular-session orders are cancelled and do NOT carry over.** LIKELY (press
  on the KRX announcement and on the first day).
- The official CLOSE stays the regular-session close (15:30); it is the base for the next day's
  price limits and for indices. KRX issued a notice about this four days after the launch. LIKELY.
- KRX pre-market: postponed to the end of 2027. LIKELY.

Nextrade (NXT), Korea's first alternative trading system:
- Launched 2025-03-04. Pre-market 08:00-08:50, main market 09:00:30-15:20, after-market
  15:30-20:00 (some broker pages show 15:40); it pauses during the KRX auctions. LIKELY (FSC
  release via search; broker guides).
- Stocks: 795 at launch, cut several times because of legal volume caps (ATS volume may not exceed
  15% of KRX market volume over 6 months, 30% per stock): 700 in 2026 Q1, about 650 by April 2026;
  the list is reset quarterly and names are removed mid-quarter. Only liquid KOSPI/KOSDAQ names;
  stocks under investment warning/risk or administrative issue are excluded (the exclusion rule is
  MEMORY). Share of total traded VALUE was about 28% in April 2026 (35.9% of KRX value at end
  August 2025). LIKELY (press, FSC).
- Routing: the broker's smart order router (SOR) picks the venue under its best-execution policy
  unless the client names one. KIS order field EXCG_ID_DVSN_CD takes KRX / NXT / SOR (VERIFIED).
  **Between 08:30 and 08:50 an SOR order is sent to the NXT pre-market, not to the KRX opening
  auction; to take part in the KRX opening auction the order must name KRX.** LIKELY (several
  broker guides). The same applies to the KRX closing auction.
- Fees on NXT are 20-40% lower than KRX; KIS charges 0.0130527% on NXT. Tax is the same. LIKELY.

Does the KRX daily file include NXT trades? Not confirmed by any official text I could reach.
What I can say: KIS market codes separate J = KRX, NX = NXT, UN = combined (VERIFIED), public NXT
data tools state that NXT volume is exclusive of KRX volume, and the KRX close is defined on KRX
alone. So the KRX file's OHLC / Volume / Amount are almost certainly KRX-only (LIKELY, inference).
Whether Volume/Amount/High/Low after 2026-09-14 include the KRX after-market is UNRESOLVED.
Consequences are in section 12.

Sources: https://www.infostockdaily.co.kr/news/articleView.html?idxno=216399 ;
https://www.etoday.co.kr/news/view/2626961 ; https://www.fsc.go.kr/no010101/85231 ;
https://open.shinhansec.com/mobilealpha/html/CS/NXTPolicyGuide_v2.html ;
https://securities.miraeasset.com/mw/event_ats/main.html ; https://v.daum.net/v/20260420164507268 ;
https://github.com/beaten-by-the-market/nxt-data-api

## 8. KIS Open API domestic orders

Endpoint /uapi/domestic-stock/v1/trading/order-cash; TR_ID TTTC0012U buy / TTTC0011U sell (paper:
VTTC...). VERIFIED.

ORD_DVSN codes:
- 00 limit, 01 market, 02 conditional limit, 03 best limit (opposite side best), 04 priority limit
  (own side best), 05 pre-open after-hours, 06 post-close after-hours, 07 after-hours single price.
  VERIFIED (official sample docstring).
- 11-16 IOC/FOK variants of limit / market / best limit, 21 mid-price, 22 stop-limit, 23-24
  mid-price IOC/FOK: MEMORY of the developer portal; the portal page was not reachable. What IS
  verified: the order body has a field CNDT_PRIC "condition price, used for a stop-limit quote
  order", and fill reports carry "stop-limit condition price / effect time", so a native
  stop-limit order type exists.
- Stop orders: KRX and NXT both introduced the mid-price and stop-limit quote types with the
  multi-venue launch on 2025-03-04 (LIKELY, FSC). It is a stop-LIMIT, not a stop-market: after
  the trigger a limit order is placed, which can be left unfilled in a gap. Whether it works in
  auctions, and whether the paper-trading server supports it, is UNRESOLVED.
- Conditional limit (02): a limit order in continuous trading that turns into a market order in
  the closing auction if unfilled. This is the "target sell that is flushed at the close" order.
  Standard KRX definition, MEMORY; KRX only, not accepted during 15:20-15:30.
- Time in force: orders are DAY orders. There is no good-till-cancel. A target sell must be
  re-entered every day. The reservation order API (order-resv) accepts orders from 15:40 to 07:30
  of the next business day (not 23:40-00:10), codes 00 / 01 / 02 / 05 only, and a "period
  reservation" repeats the unfilled quantity every business day up to 30 calendar days; results are
  not pushed, they must be polled before the open. VERIFIED.
- A sell cannot rest before the buy has filled: sells are checked against the sellable quantity
  (a dedicated inquire-psbl-sell API exists, and the reservation docs list "insufficient sellable
  quantity" as a rejection reason - VERIFIED). Shares bought today are sellable today once filled.
  Therefore the target sell needs a second batch step after the opening fill. Likewise one lot of
  shares can back only ONE resting sell order, so a target limit and a stop-limit cannot both rest
  on the same shares (no native OCO / bracket). LIKELY (inference from the sellable-quantity rule).
- Market orders are rejected for stocks whose opening price is being formed (new listings etc.).
  VERIFIED (reservation docs).
- Rate limits: about 20 REST calls per second on a live account, about 2 per second on the paper
  server; error EGW00201 when exceeded. The official sample throttles at 0.05 s live / 0.5 s
  paper (VERIFIED in the repo); the "20/s" figure itself is from blogs / community (LIKELY).
- Minimum order 1 share, integer quantities. KIS's own terms (April 2026) say fractional trading
  is offered for US stocks only, not domestic. LIKELY.

Source: https://github.com/koreainvestment/open-trading-api (examples_user/domestic_stock/domestic_stock_functions.py,
MCP/Kis Trading MCP/configs/domestic_stock.json) ; https://file.koreainvestment.com/updata/namo/주식모으기서비스이용약관_전문.pdf

## 9. Settlement and reuse of proceeds

- Settlement is T+2. Sale proceeds can be used for new buys on the same day before settlement
  ("reuse amount" / provisional settlement). Cash can be withdrawn only after T+2. LIKELY (Kiwoom
  and KIS guides via search).
- "Misu" (unsettled purchase): if a buy exceeds what will actually settle and the shortfall is not
  paid by the settlement date, the account becomes a frozen account: from the next day, for 30
  calendar days, 100% cash margin is required, applied per customer across all brokers. LIKELY
  (KIS guide). A system that never buys more than cash + same-day proceeds never triggers this.
  Setting the account to 100% margin removes the risk. KIS raised its minimum margin rate for
  margin buying from 20% to 40% on 2026-10-07. LIKELY (press).
- A same-day round trip is allowed (shares bought today can be sold today).

Sources: https://securities.koreainvestment.com/main/customer/tradetransfer/_static/TF04da060000.jsp ;
https://download.kiwoom.com/hero4_help_new/1001.htm

## 10. Restrictions a daily-bar backtest cannot see

| Measure | What happens | How often | Effect on fills |
|---|---|---|---|
| Investment caution (tuja-juui) | 1-day label | 2,598 in 2025 | none |
| Investment warning (tuja-gyeonggo) | no credit buying, not usable as collateral; 100% cash margin (press reports this requirement was dropped in 2026, another report says the change is on hold); if the price rises a further 40% in 2 trading days, a 1-day trading halt | 395 in 2025 (241 in 2024); 83 in April 2026 alone | a cash account can still trade; halts appear as O/H/L = 0 days; removed from NXT |
| Investment risk (tuja-wiheom) | as above, at least 10 days; 1-day halt on designation and on further rises (MEMORY) | 33 in 2025 (10 in 2024); first half of 2026 about 20x the year before | halts; exits blocked |
| Short-term overheat | **3 trading days of 30-minute single-price auctions** (extended once by 3 days if the price is still 20% higher). Trigger: close 30% above the 40-day average close, turnover 600% and volatility 150% of the 40-day averages. KOSDAQ filings from April 2026 show a variant "any one of three conditions, 10 trading days" | 141 in 2023 up to August (KOSPI 48, KOSDAQ 93); 30 in the first half of 2025 | 13 price points per day; orders fill only at auction prints; the daily high is an auction price so "high >= target" still means a real print, but queue position at that price is not guaranteed |
| Low-liquidity single-price list | selected yearly (14 stocks pre-selected for 2027, press Dec 2026); 10-minute auctions (MEMORY) | tens of stocks | same as above; avoid by liquidity filter |
| Administrative issue (gwalli jongmok) | no credit, often halted at designation and around audit opinions; delisting review halts can last months or years | not counted here | capital locked; data shows a run of zero O/H/L then a gap |
| Liquidation trading before delisting | 7 trading days, **no price limit**, 30-minute auctions; first-day closes of -90% are typical | a few dozen per year (MEMORY) | a held position can lose most of its value with no stop possible |
| Trading halts (disclosure, capital reduction, split, merger) | one day to several weeks | frequent | exit impossible; reopening gap |
| New listings | wide first-day band (60%-400% of the IPO price since June 2023, MEMORY); market orders rejected while the opening price is formed (VERIFIED) | - | exclude the first N days |

These designations are exactly the names a momentum scan picks (sharp rise + turnover spike), so the
overlap with a danta universe is much larger than the raw counts suggest. All are LIKELY (press
quoting KRX market-oversight statistics, KRX KIND filings via search) unless marked.

Sources: https://www.heraldk.com/article/2026032618093339744 ; https://www.asiae.co.kr/en/article/2026032711042816795 ;
https://kind.krx.co.kr/external/2025/03/07/000958/20250307002325/99427.htm ;
https://kind.krx.co.kr/external/2026/04/28/001075/20260428003037/70730.htm ;
https://www.fnnews.com/news/202308221813546945 ; https://www.newsis.com/view/NISX20260424_0003604523 ;
https://biz.sbs.co.kr/amp/article/20000306518 ; https://news.tf.co.kr/read/economy/2317427.htm ;
https://news.mtn.co.kr/article/2026120816202876184

## 11. Spreads and slippage

I found NO current published estimate of spreads by index membership or of opening-auction impact.
What exists:
- Hard floor from the tick table: one tick = 5-25 bp of price today (up to 50 bp before 2023).
  Liquid large caps normally quote one tick wide, so the half-spread paid by a marketable order is
  about 2.5-12.5 bp. (Arithmetic from section 4.)
- A 2017 Korean Journal of Financial Studies paper reports average closing quoted spreads of 0.57%
  (KOSPI) and 0.48% (KOSDAQ) for its sample, under the old wider ticks and including illiquid
  names. LIKELY (abstract text via search; sample details not read).
- KCMI (2024) on low-priced ETPs: cutting the tick from 5 to 1 won reduced the average minimum
  spread from 1.4% to 0.28%: for cheap securities the tick IS the spread. LIKELY.
- KCMI (2021): in the year after the COVID crash retail investors earned about KRW 13.0 trillion of
  trading profit and paid KRW 13.7 trillion in costs (9.8 tax + 3.9 commission). Explicit costs
  alone ate retail trading profit. LIKELY (press on the report).
- An opening auction is a single price for everyone, so there is no spread to cross, but the order
  moves the price in thin names and the signal crowd buys the same open.

JUDGMENT (not a published number), per market-order side:
KOSPI200 / KOSDAQ150 members 0.10% base, 0.25% stress; other names with 20-day median traded value
above KRW 5 billion 0.25% base, 0.50% stress; below that, do not trade. Resting limit orders: no
slippage, but require a trade-through.

Sources: https://www.e-kjfs.org/upload/pdf/kjfs-2017-46-3-523.pdf ;
https://www.kcmi.re.kr/publications/pub_detail_view?syear=2024&zcd=002001016&zno=1799&cno=6382 ;
https://biz.newdaily.co.kr/site/data/html/2021/02/26/2021022600078.html

## 12. Other reasons a naive daily-bar backtest of a +3-5% target is too optimistic

1. **Entry-day target fills.** The sell cannot be entered until the buy has filled (section 8).
   With a market-on-open buy the target order goes in at 09:01-09:05 at the earliest; a spike in
   the first minutes is missed but the daily high still shows it. Base case: on the entry day
   count the target only if it is still reachable after the placement time, which daily bars
   cannot show, so use "close >= target" on the entry day for ALL entry types in the stress case.
2. **Touch is not a fill.** A daily high can be a single small print. Require high >= target + 1
   tick (base) and + 2 ticks (stress).
3. **Round the target to the tick** (up), and the stop/limit-buy prices to valid ticks.
4. **Cash at the upper limit.** Market buys reserve 130% of the previous close (VERIFIED), so the
   book cannot be fully invested with market-on-open orders. Use marketable limit orders
   (for example previous close + x%) and model "no fill if open > limit".
5. **Locked limit-down / halts on exit.** Add: a sell at the open does not fill when
   open = high = low = close = lower limit, or on a halted day; carry the position to the next
   tradable day at its open. Liquidation trading has no limit at all.
6. **NXT structural break (from 2025-03-04).** KRX-only Volume/Amount understate liquidity for
   650-800 liquid names by roughly a fifth to a third, and when a name is dropped from NXT its KRX
   volume jumps back: a false "volume surge" signal. The NXT pre-market (from 08:00) and
   after-market (to 20:00), and since 2026-09-14 the KRX after-market, move prices before the KRX
   open, so the 15:30 close is staler than it used to be and opening gaps are informed. Any
   volume-ratio rule must be tested for this break (compare 2025-03+ with before).
7. **SOR routing.** Orders sent between 08:30 and 08:50 without naming KRX go to NXT's thin
   pre-market, a different price from the KRX open used in the backtest. Always set
   EXCG_ID_DVSN_CD = KRX for auction orders.
8. **Tax history.** Costs were 0.30% (to May 2019) and 0.25% (to 2020), not today's 0.20%.
   A design period of 2015-2021 tested at 0.20% flatters history; tested at actual rates it
   understates today's edge by at most 0.10 point per trade. Report both.
9. **Wider ticks before 2023** (up to 0.5% of price): slippage and target rounding were worse in
   the design and validation periods than today.
10. **Adverse selection of limit buys.** A limit buy fills whenever the price falls through it,
    i.e. more often on the days that keep falling. The lead's convention handles the fill but
    the average fill is worse than the average signal.
11. **Signal crowding at the open.** Retail scanners fire on the same daily-close signals; the
    opening price of signal names is bid up. The backtest already uses the real open, but
    participation matters: cap the order at 1% of 20-day median traded value (JUDGMENT) and at a
    small share of the opening auction, whose size is not in the data.
12. **Day orders only, cron execution.** Each missed batch (token expiry, API error EGW00201,
    holiday calendar, days with a delayed open such as the first trading day of the year and the
    CSAT exam day - MEMORY) means a target sell that was not resting. Model an operational miss rate or accept it as
    unquantified.
13. **Unadjusted prices.** Use the Changes field on corporate-action days; never compare
    unadjusted high with a target across an ex-rights date. Cash dividends are not adjusted in the
    base price, so ex-dividend drops (late December) look like losses/stop hits.
14. **2026 regime.** Realized volatility about twice the 10-year average and record VI counts mean
    +3-5% is inside one day's noise: hit rates measured in calm years do not transfer, and
    close-based stops gap further.
15. **The sell tax is paid on losers too**, and on the full sell amount.

---

## Cost model recommendation

| Item | Base case | Stress case |
|---|---|---|
| Commission per side | 0.015% (KIS BanKIS KRX 0.0140527%, rounded up) | 0.015% (if the account turns out to be branch-managed: 0.147%) |
| Sell tax | actual by year: 0.30% to 2019-05-29, 0.25% to 2020, 0.23% 2021-22, 0.20% 2023, 0.18% 2024, 0.15% 2025, 0.20% 2026+; also report a flat 0.20% run | flat 0.30% for all years |
| Slippage, market-on-open buy and any market / auction sell, per side | 0.10% index members (KOSPI200 / KOSDAQ150); 0.25% other names with 20-day median traded value >= KRW 5bn; smaller names excluded | 0.25% index members; 0.50% others |
| Limit sell at target | fill at the target only if high >= target + 1 tick; fill at the open if open > target; no slippage | high >= target + 2 ticks; on the entry day only if close >= target |
| Limit buy | lead's convention (low <= L, fill at min(open, L)); no slippage | require low <= L - 1 tick |
| Unfillable days | no buy on locked limit-up or halt; no sell on locked limit-down or halt (carry to next tradable open) | same, plus skip entries in names flagged by a proxy for short-term overheat (close > 1.3 x 40-day average close with turnover spike) |
| Order size | <= 1% of 20-day median traded value | <= 0.5% |
| Cash | market buy reserves 1.30 x previous close; proceeds reusable same day | same |

Round trip, index member, target exit: base 0.03 + 0.20 + 0.10 = 0.33%; with a market exit 0.43%.
Stress with a market exit: 0.03 + 0.30 + 0.25 + 0.25 = 0.83%; non-members 1.33%.
Stress with a target exit (no sell slippage): 0.03 + 0.30 + 0.25 = 0.58%; non-members 0.83%.
A +3% target therefore nets about +2.67% in the base case and about +2.42% in the stress case per
winning trade (index members); every loser is about 0.43 (base) to 0.83 (stress) point worse than
its raw price loss.

## Unresolved

1. Whether the lead's KRX daily file is KRX-only (expected) and whether, after 2026-09-14, its
   High/Low/Volume/Amount include the KRX after-market. Check one liquid stock for a date after
   2026-09-14 against KIS daily bars with market code J versus UN.
2. Full ORD_DVSN table beyond 00-07 (IOC/FOK, mid-price, stop-limit code) and whether code 07
   survives the abolition of the after-hours single-price session: needs the KIS developer portal.
3. STT in 2027: no change found, MOEF bill text not read.
4. Whether the 100% margin rule for investment-warning stocks was actually dropped in 2026
   (conflicting press). Irrelevant for a cash-only account.
5. Current KOSDAQ short-term-overheat criteria (April 2026 filings differ from 2025 ones).
6. The owner's KIS account type (BanKIS online versus branch-managed) decides 0.014% versus 0.147%.
7. No published estimate of opening-auction impact or spreads by index membership was found; the
   slippage figures are judgment.
8. Hosts that must be allowed in the session network settings to verify the primary pages directly:
   regulation.krx.co.kr, data.krx.co.kr, www.law.go.kr, securities.koreainvestment.com,
   apiportal.koreainvestment.com, www.taxtimes.co.kr, www.hanwhawm.com.
