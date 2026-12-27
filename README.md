# Arus Deras Perps — top-3 trending perpetuals at ~300% gross in ≤24% slices, -3%/+5% per-split stop/lock guard with profit-lock re-entry, MPPM γ=10

[![make.fun bounty](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/c/predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/Sidik9991/makefun-predicted-perps-week-01/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/Sidik9991/makefun-predicted-perps-week-01/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Entry for the [make.fun](https://make.fun/c/predicted-perps-week-01) bounty
"Race a live crypto perps bot on predicted.gg for a week": a fresh
predicted.gg agent trades USD perpetuals (`<BASE>-PERP.HYPERLIQUID`,
long or short) across the seven-day race window
(2026-12-26T23:48Z to 2027-01-02T23:48Z), scored by annualized
MPPM(gamma=10) over eight UTC splits, top 25 share $100, paid places must
beat cash par (MPPM > 0).

## Strategy

- **Concentration, not a basket**: three 2026-12-23 predicted.gg finals
  showed diversified low-gross baskets finishing far below the pay line
  while concentrated books on the most volatile trending instrument took
  the paid places. This bot scans the seven listed perpetuals, ranks by absolute 24h
  trend, and holds only the top 3 (direction = trend sign, weights
  42/33/25 of gross).
- **Gross ~300% of equity**, built from slices of at most 24% of equity
  per order (venue cap 25%), so entry alone prints 15 tagged fills
  (gate: >= 10). Venue leverage cap is 5x; 300% gross keeps a wide
  margin buffer against the liquidation floor.
- **Per-split guard**: flatten at -3.0% UTC-split return (stop; half
  gross next split) or +5.0% (profit lock; re-enter the same split when
  > 3h remain so banked profit keeps playing). Gamma=10 punishes a deep
  negative split far more than it rewards a symmetric gain, so the guard
  truncates the left tail split by split. Deterministic Monte Carlo in
  `strategy.py`; verdict in `BUILD-STATUS.md`.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to `/output`,
  never exits non-zero.
- `strategy.py` — universe, momentum ranking, slice plan, MPPM(gamma=10)
  model, deterministic Monte Carlo.
- `bot.py` — predicted.gg runner: `register`, `profile`, `bind`, `scan`,
  `status`, `enter`, `guard`, `flatten`, `arm` (dry-run unless `--live`).
  Every race order is tagged `mf1.<commit8>.<n>`; secrets stay outside
  the repo.
- `avatar.py` / `avatar.png` — custom profile picture (stdlib-generated).
- `PREDICTED.json` — bind-by-receipt linking this entry to the fresh
  predicted.gg agent.

License: MIT.
