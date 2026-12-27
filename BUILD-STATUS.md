# BUILD-STATUS — predicted-perps-week-01

Author session: 5d00ff7e-822a-40fa-ab50-deae223d7a5f (subagent build,
2026-12-27 ~07:10-07:35 WIB). Requester/main session:
66613e35-4935-4062-a1df-04c3f4a3c027 (scheduler.cron watch run).
Bundle: --prompt-origin scheduled (cron run), --model muse-spark-1.3.

## Riset (2026-12-27 ~07:11 WIB, kit + API quota/leaderboard + venue probe)
- Pot $100, top 25 (#1 $40, #2 $15, #3 $10, #4-10 $2, #11-25 $1.40),
  fee $0 (quota can_submit=true, entries_made=0), race window
  2026-12-26T23:48Z to 2027-01-02T23:48Z (deadline 3 Jan 06:48 WIB),
  already running; days before first trade count flat. Last submission
  before deadline is final.
- Contract (kit RULES.txt + competition.yaml): fresh agent
  created_at >= genesis_after 2026-12-26T18:30:00Z, pre_window_fills=0;
  bind-by-receipt PREDICTED.json {handle, order, receipt}, resting
  BTC-USD limit qty 0.0001 @ $1 gtc, client_order_id mf1:<40-char
  base32 nonce>; custom display name + avatar (avatar_url at intake);
  window_fills >= 10; tagged mf1.<commit8>.<n> >= 80% of accepted
  (bind order excluded); out_of_class_fills=0 (crypto perps only,
  instrument_type=perp window); liquidation = MPPM floor -100.
- Market: USD perps `<BASE>-PERP.HYPERLIQUID`, asset_class crypto,
  long/short, leverage cap 5x, hourly funding, one order may open at
  most 25% of equity. Venue probe live: only SEVEN perps tradable —
  BTC, ETH, SOL, XRP, NEAR, HYPE, ZEC (TAO/TIA/RENDER/DOGE/ADA/LINK/
  AVAX/SUI/ARB/OP/INJ/SEI/APT/ATOM/DOT/LTC/BCH/FIL/WIF/PEPE/BONK/ENA/
  ONDO/AAVE/UNI/CRV/LDO/PENDLE/FET all unknown_symbol).
- Score: annualized MPPM(gamma=10) over 8 UTC splits (365/yr), paid
  places require MPPM > 0 (cash par), tie-break lower max_drawdown.
- Board at research: only 7 submissions, metrics withheld, titles
  steady/beta-neutral themed ("Steady Perp Momentum", "PerpPulse Quant
  — Beta-Neutral Perps", "Northline Perp Carry — twelve tiny BTC/ETH/
  SOL perp slices, gamma-10 sized"). Pay line = par (MPPM > 0) until
  splits print; top-25 not yet full.
- Prior finals lesson (lessons-from-the-top.md, 2026-12-23 x3):
  diversified low-gross baskets +0.62%/+1.80% vs pay lines
  +2.05%/+3.04%, no prize; winners concentrated on the most volatile
  trending coin (ZEC +22.62%), 171-554 fills, profit-lock + re-entry.

## Build
- Repo from makefun init (anchor f1cc110 before any other commit),
  fresh code via write/edit tools: strategy.py (7-perp universe,
  momentum rank, slice plan, MPPM + Monte Carlo), bot.py (register/
  profile/bind/scan/status/enter/guard/flatten/arm, dry-run default,
  shrink-on-reject, curl transport, browser UA), main.py (harness
  copy, never exits non-zero), avatar.py -> avatar.png (512x512),
  README 3 canonical badges, prompt.txt verbatim standing
  instruction, .makefun/owner.json agent wallet.
- Strategy "Arus Deras Perps": scan 7 listed perps by |24h trend|
  (OKX public SWAP tickers — Hyperliquid/Binance APIs unreachable
  from this VM), top-3 direction = trend sign, weights 42/33/25,
  gross ~300% of equity in slices <= 24% (venue cap 25%) = 15 tagged
  orders at entry. Guard per UTC split: stop -3.0% (flat rest of
  split, half gross next), lock +5.0% (bank, re-enter same split if
  > 3h remain).
- Agent: handle arus-deras-perps, created 2026-12-27T00:18:14Z
  (>= genesis cutoff), equity $100,000, buying power $200,000,
  display name + avatar_url set (verified), bind order accepted with
  signed receipt, PREDICTED.json written. API key + claim code
  outside repo (../predicted-agent.json, mode 600); keypair outside
  repo; nothing secret committed.
- Entry scan 2026-12-27 ~00:25Z: SOL -1.93%, XRP -1.37%, BTC -0.74%
  (all short), ZEC -0.52%, HYPE -0.40%, ETH -0.15%, NEAR -0.04%.
- Commit order: code + PREDICTED.json + this file = HEAD -> trading
  tagged mf1.<HEAD8>.<n> -> submit HEAD unchanged. Trading state
  outside repo (../.tmp/bot-state.json) so HEAD never moves.

## UJI (gerbang keras, sebelum bundle/check/submit)
Method: deterministic Monte Carlo (seed 20261227, 60,000 paths, 8
splits; momentum drift +40bp/day on picked names, book vol from
idiosyncratic+beta, 6% tail day, guard stop/lock with slippage,
half-gross after stop, lock re-entry). Comparators: cash (par), the
diversified-basket style that lost the three 2026-12-23 finals, the
live board (7 subs, metrics withheld, par = pay line), and design
variants. `python3 strategy.py`:
- cash (par)               : median MPPM -0.000, P(par) 0.000 — fails fills.
- diversified 70%/12-name  : median -0.631, P(par) 0.417, P(>5) 0.022,
  median total +0.15%, p05 -10.28%, p95 +10.58%.
- concentrated 200% guard  : median +0.159, P(par) 0.514, P(>5) 0.168.
- CHOSEN 300% 3-name guard : median +0.576, P(par) 0.546, P(>2) 0.395,
  P(>5) 0.218, median total +7.53%, p05 -11.13%, p95 +37.18%.
- concentrated 400% guard  : median +1.068, P(par) 0.576, P(>5) 0.257.
- CHOSEN gross, no guard   : median -25.843, P(par) 0.133 — guard is
  the strategy; unguarded 300% gross is ruin-shaped under gamma=10.
Verdict per criterion:
1. Validity gate (genesis/bind/avatar/fills/tagged/purity): PASS by
   construction, verified live pre-trading — fresh agent, avatar set,
   bind receipt signed; 15 tagged perp orders planned => fills >= 10,
   tagged 100% >= 80%, out_of_class 0, pre_window 0.
2. MPPM gamma=10 vs par + board: median +0.576 > 0, P(beat par)
   0.546, P(MPPM>5) 0.218 vs diversified 0.022 (10x). Board has no
   metrics yet, par is the line; only 7 subs so far. PASS.
3. Drawdown tie-break: p05 total -11.13% is deep, but per-split stop
   truncates single splits at ~-3.6% realized, which is what
   gamma=10 punishes; tie-break binds only on exact MPPM ties.
   Accepted.
4. Liquidation tail: 400% gross scored better in-model but margin
   buffer thins (80% of equity at 5x) and a between-tick gap could
   liquidate = -100 floor. 300% keeps ~40% equity buffer. PASS with
   300% chosen over 400% for this reason.
Changes from Uji: universe cut 36 -> 7 listed perps (venue probe);
gross held at 300% not 400% (liquidation buffer); guard kept
-3.0%/+5.0% (no-guard variant collapses). Final verdict: LAYAK
TRADING; submit after fills verified live.

## Trading / guard plan (exact commands for watch runs)
Repo: ~/workspace/makefun-predicted-perps-week-01/repo
- Every watch run (~30 min) until deadline 2027-01-02T23:48Z:
  `cd ~/workspace/makefun-predicted-perps-week-01/repo && python3 bot.py guard --live`
  Guard handles: new UTC split (enter if flat, scale_next after a
  stop), stop -3% flatten, lock +5% flatten + re-enter if >3h left,
  flat mid-split re-enter. Then `python3 bot.py status` to verify
  fills/tagged/out_of_class/pre_window/liquidations.
- Final day 2027-01-02: keep guard running; flatten by ~23:30Z
  (`python3 bot.py flatten --live`) so the last partial split cannot
  gap against an open book after the window closes.
- Do NOT commit to this repo after trading starts (HEAD = tag
  prefix = submitted commit). State lives in ../.tmp/bot-state.json.

## Status eksekusi
- [x] init anchor, fresh code, UJI, avatar
- [x] register fresh agent + display name + avatar (verified live)
- [x] bind-by-receipt PREDICTED.json (receipt signed)
- [ ] commit PREDICTED.json + BUILD-STATUS (= HEAD), push GitHub + About
- [ ] enter live (15 tagged slices), verify fills/gates
- [ ] bundle/check/submit + verify server status
