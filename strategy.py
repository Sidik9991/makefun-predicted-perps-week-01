#!/usr/bin/env python3
"""Arus Deras Perps — concentrated momentum strategy for predicted-perps-week-01.

Lesson carried from three 2026-12-23 predicted.gg finals (crypto-race-01/02,
stocks-race-01): diversified low-gross baskets always finished far below the
top-25 pay line (+0.62%/+1.80% vs a +2.05%/+3.04% line); every winner ran
concentrated size on the most volatile trending instrument, banked profit
with a lock, then re-entered so banked profit kept playing. This entry is
built for exactly that shape, adapted to perpetuals (long or short, venue
leverage cap 5x, one order may open at most 25% of equity):

- Scan a fixed universe of USD perpetuals, score each by absolute 24h move
  (trend strength) with a volatility tilt, take the top 3, direction = sign
  of the trend. No basket, no hedge sleeve.
- Gross target ~300% of equity, weights 42/33/25, built from slices of at
  most 24% of equity per order (venue cap 25%), so entry alone prints
  >= 12 tagged fills (gate: >= 10).
- Per-UTC-split guard: flatten at -3.0% split return (stop) or +5.0%
  (profit lock); after a lock, re-enter the same split if > 3h remain so
  the banked split keeps compounding; after a stop, stay flat until the
  next split, then re-enter at half gross. Gamma=10 MPPM punishes a deep
  negative split far more than it rewards a symmetric gain, so truncating
  the left tail per split is worth more than extra gross.

Running this file prints the deterministic Monte Carlo used for the Uji
gate in BUILD-STATUS.md (concentrated+guard vs diversified basket vs cash
over the eight UTC splits, 365/yr annualisation, gamma=10).
"""
from __future__ import annotations

import math
import random
import statistics

# Scan universe = the perpetuals predicted.gg actually lists (verified
# live 2026-12-27 against /v1/instruments: only these seven USD perps are
# tradable; TAO/TIA/RENDER etc. return unknown_symbol). Symbols are still
# re-verified tradable at entry time; anything missing is skipped.
UNIVERSE = ["BTC", "ETH", "SOL", "XRP", "NEAR", "HYPE", "ZEC"]

TOP_N = 3
WEIGHTS = [0.42, 0.33, 0.25]     # share of gross per ranked name
GROSS = 3.00                     # target gross / equity
SLICE = 0.24                     # max notional per order / equity (cap 25%)
STOP_SPLIT = -0.030              # flatten split at -3.0%
LOCK_SPLIT = 0.050               # bank split at +5.0%, then re-enter
REENTRY_MIN_HOURS = 3.0          # re-enter after a lock only if >3h left


def perp_symbol(base: str) -> str:
    return f"{base}-PERP.HYPERLIQUID"


def momentum_score(change_24h: float, vol_hint: float = 0.0) -> float:
    """Trend strength: absolute move, mildly tilted to restless names."""
    return abs(change_24h) * (1.0 + min(vol_hint, 0.10))


def rank_universe(rows: list[dict]) -> list[dict]:
    """rows: {base, change_24h, vol_hint?} -> top TOP_N with direction."""
    scored = []
    for r in rows:
        chg = float(r.get("change_24h") or 0.0)
        if chg == 0.0:
            continue
        scored.append({**r, "change_24h": chg,
                       "score": momentum_score(chg, float(r.get("vol_hint") or 0.0)),
                       "side": "buy" if chg > 0 else "sell"})
    scored.sort(key=lambda r: r["score"], reverse=True)
    return scored[:TOP_N]


def slice_plan(equity: float, picks: list[dict],
               gross: float = GROSS) -> list[tuple[str, str, float]]:
    """(symbol, side, notional) slices, each <= SLICE*equity."""
    plan: list[tuple[str, str, float]] = []
    for pick, w in zip(picks, WEIGHTS):
        target = gross * w * equity
        while target > 1.0:
            chunk = min(target, SLICE * equity)
            plan.append((perp_symbol(pick["base"]), pick["side"], chunk))
            target -= chunk
    return plan


def mppm_gamma10(split_returns: list[float]) -> float:
    """Annualised MPPM(gamma=10), 365 periods/yr, cash par rf = 0."""
    gamma = 10.0
    terms = []
    for r in split_returns:
        if 1.0 + r <= 0:
            return -100.0
        terms.append((1.0 + r) ** (1.0 - gamma))
    return (365.0 / (1.0 - gamma)) * math.log(sum(terms) / len(terms))


def _simulate(rng: random.Random, gross: float, names: int,
              guard: bool, splits: int = 8) -> list[float]:
    """One race: correlated perp trend days. The picked names carry a
    momentum drift (trend persistence) with fat-tailed daily moves; the
    guard truncates each split at stop/lock and re-enters after a lock
    with the remainder of the split (modelled as a second half-split)."""
    out = []
    scale = 1.0
    for _ in range(splits):
        # daily move of the concentrated book, per unit gross
        drift = 0.004                      # momentum persistence, per day
        vol = 0.035 / math.sqrt(names) + 0.018   # idiosyncratic + beta
        shock = rng.gauss(0.0, 1.0)
        if rng.random() < 0.06:            # liquidation-week tail day
            shock -= rng.uniform(1.5, 3.0)
        r = gross * scale * (drift + vol * shock)
        if guard:
            if r <= STOP_SPLIT:
                r = STOP_SPLIT - rng.uniform(0.0, 0.006)  # slippage
                scale = 0.5                # half gross next split
                out.append(r)
                continue
            if r >= LOCK_SPLIT:
                # bank the lock, re-enter for the rest of the split
                r = LOCK_SPLIT + 0.45 * gross * scale * (
                    drift + vol * rng.gauss(0.0, 1.0))
                r = max(r, LOCK_SPLIT - 0.01)
            scale = 1.0
        out.append(max(r, -0.60))
    return out


def monte_carlo(paths: int = 60000, seed: int = 20261227) -> dict:
    rng = random.Random(seed)
    variants = {
        "cash (par)": lambda: [0.0] * 8,
        "diversified 70% gross, 12 names, no guard":
            lambda: _simulate(rng, 0.70, 12, False),
        "concentrated 200% gross, 3 names, guard":
            lambda: _simulate(rng, 2.00, 3, True),
        "CHOSEN 300% gross, 3 names, guard":
            lambda: _simulate(rng, GROSS, TOP_N, True),
        "concentrated 400% gross, 3 names, guard":
            lambda: _simulate(rng, 4.00, 3, True),
        "CHOSEN gross, no guard":
            lambda: _simulate(rng, GROSS, TOP_N, False),
    }
    report = {}
    for name, gen in variants.items():
        scores, totals = [], []
        for _ in range(paths):
            splits = gen()
            scores.append(mppm_gamma10(splits))
            totals.append(math.prod(1.0 + r for r in splits) - 1.0)
        scores.sort()
        totals.sort()
        report[name] = {
            "median_mppm": statistics.median(scores),
            "p_beat_par": sum(s > 0 for s in scores) / paths,
            "p_mppm_gt2": sum(s > 2 for s in scores) / paths,
            "p_mppm_gt5": sum(s > 5 for s in scores) / paths,
            "median_total": statistics.median(totals),
            "p05_total": totals[int(0.05 * paths)],
            "p95_total": totals[int(0.95 * paths)],
        }
    return report


if __name__ == "__main__":
    for name, s in monte_carlo().items():
        print(f"{name:48s} medianMPPM={s['median_mppm']:+.3f} "
              f"P(par)={s['p_beat_par']:.3f} P(>2)={s['p_mppm_gt2']:.3f} "
              f"P(>5)={s['p_mppm_gt5']:.3f} medTot={s['median_total']*100:+.2f}% "
              f"p05={s['p05_total']*100:+.2f}% p95={s['p95_total']*100:+.2f}%")
