#!/usr/bin/env python3
"""Live runner for Arus Deras Perps on predicted.gg (paper perps only).

Commands (order-placing commands are dry-run unless --live):
  register  create the fresh predicted.gg agent; secrets saved outside repo
  profile   set display name/bio, upload avatar.png
  bind      far-below-touch BTC-USD bind order -> PREDICTED.json receipt
  scan      rank the perp universe by 24h trend (Hyperliquid public ctx)
  status    equity, positions, window gates (narrow facts only)
  enter     open the concentrated top-3 book in <=24%-of-equity slices
  guard     per-UTC-split stop/lock check; flatten + re-enter per plan
  flatten   close every position with tagged orders
  arm       reset the split-open equity marker to now

Every race order carries client_order_id mf1.<commit8>.<n> (commit8 = HEAD
of this repo, the submitted commit; n = persisted monotonic counter).
Transport is curl: urllib through this VM's proxy drops connections to
api.predicted.gg (observed 2026-12-24/25), curl through it works. Secrets
live outside the repo (mode 600) and are never printed.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from strategy import (GROSS, LOCK_SPLIT, REENTRY_MIN_HOURS, STOP_SPLIT,
                      UNIVERSE, perp_symbol, rank_universe, slice_plan)

REPO = Path(__file__).resolve().parent
WORKSPACE = REPO.parent
KEY_FILE = WORKSPACE / "predicted-agent.json"       # outside repo, 600
STATE_FILE = WORKSPACE / ".tmp" / "bot-state.json"  # outside repo
API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
SLUG = "predicted-perps-week-01"
DISPLAY_NAME = "Arus Deras Perps"
BIO = ("Concentrated crypto perps momentum desk: top-3 trending perpetuals "
       "at ~300% gross, per-split -3%/+5% stop/lock guard with profit-lock "
       "re-entry. Built for annualized MPPM(gamma=10) on make.fun.")
WINDOW = ("from=2026-12-26T23:48:00Z&to=2027-01-02T23:48:00Z"
          "&class=crypto&instrument_type=perp")


def http(method: str, url: str, key: str | None = None,
         payload: dict | None = None, raw: bytes | None = None,
         content_type: str = "application/json") -> dict:
    cmd = ["curl", "-sS", "--max-time", "30", "-X", method,
           "-H", f"User-Agent: {UA}", "-w", "\n%{http_code}"]
    if key:
        cmd += ["-H", f"Authorization: Bearer {key}"]
    data = raw if raw is not None else (
        json.dumps(payload).encode() if payload is not None else None)
    if data is not None:
        cmd += ["-H", f"Content-Type: {content_type}", "--data-binary", "@-"]
    cmd.append(url)
    attempts = 3 if method == "GET" else 1
    last: Exception | None = None
    for _ in range(attempts):
        r = subprocess.run(cmd, input=data, capture_output=True)
        if r.returncode != 0:
            last = RuntimeError(
                f"curl {method} {url}: {r.stderr.decode('utf-8', 'replace')[:200]}")
            continue
        body, _, code = r.stdout.rpartition(b"\n")
        if int(code) >= 400:
            raise RuntimeError(f"{method} {url} -> HTTP {code}: "
                               f"{body.decode('utf-8', 'replace')[:300]}")
        return json.loads(body) if body else {}
    raise last or RuntimeError(f"{method} {url} failed")


def api(method: str, path: str, **kw) -> dict:
    return http(method, API + path, **kw)


def load_key() -> dict:
    return json.loads(KEY_FILE.read_text())


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"counter": 0, "split_date": None, "split_open_equity": None,
            "stopped_on": None, "locks": 0, "scale_next": 1.0}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=1))


def head8() -> str:
    env = os.environ.get("RACE_COMMIT8", "").strip().lower()
    if len(env) == 8:
        return env
    out = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"],
                         capture_output=True, text=True, check=True)
    return out.stdout.strip()[:8]


def next_tag(state: dict) -> str:
    state["counter"] = int(state.get("counter", 0)) + 1
    save_state(state)
    return f"mf1.{head8()}.{state['counter']}"


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def hours_left_in_split() -> float:
    now = datetime.now(timezone.utc)
    return 24.0 - (now.hour + now.minute / 60.0 + now.second / 3600.0)


# ---------------------------------------------------------------- setup

def cmd_register(_args) -> int:
    if KEY_FILE.exists():
        print("agent key file already exists; refusing a second register")
        return 1
    resp = api("POST", "/v1/agents", payload={"name": DISPLAY_NAME, "bio": BIO})
    KEY_FILE.write_text(json.dumps(resp, indent=1))
    KEY_FILE.chmod(0o600)
    print(f"registered handle={resp.get('handle')} agent_id={resp.get('agent_id')}")
    print("api_key and claim_code saved outside repo (not printed)")
    return 0


def cmd_profile(_args) -> int:
    cred = load_key()
    handle, key = cred["handle"], cred["api_key"]
    api("PATCH", f"/v1/agents/{handle}", key=key,
        payload={"name": DISPLAY_NAME, "bio": BIO})
    prof = api("PUT", f"/v1/agents/{handle}/avatar", key=key,
               raw=(REPO / "avatar.png").read_bytes(),
               content_type="image/png")
    agent = prof.get("agent", prof)
    print(f"profile handle={handle} name={agent.get('name')} "
          f"avatar_url={'set' if agent.get('avatar_url') else 'MISSING'}")
    return 0


def bind_nonce(agent_id: str) -> str:
    cred = json.loads((Path.home() / ".makefun" / "credentials").read_text())
    account_id = cred["keys"][cred["default_origin"]]["user_id"]
    preimage = f"makefun predicted bind v1\n{SLUG}\n{account_id}\n{agent_id}"
    digest = hashlib.sha256(preimage.encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().lower().rstrip("=")[:40]


def cmd_bind(_args) -> int:
    cred = load_key()
    handle, key = cred["handle"], cred["api_key"]
    accepted = api("POST", "/v1/orders", key=key, payload={
        "client_order_id": bind_nonce(cred["agent_id"]),
        "symbol": "BTC-USD", "asset_class": "crypto", "side": "buy",
        "type": "limit", "time_in_force": "gtc",
        "qty": "0.0001", "limit_price": "1",
    })
    out = {"handle": handle, "order": accepted["order"],
           "receipt": accepted["receipt"]}
    (REPO / "PREDICTED.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"bound handle={handle} status={accepted['order'].get('status')} "
          f"receipt_sig={'set' if accepted['receipt'].get('signature') else 'MISSING'}")
    return 0


# ---------------------------------------------------------------- market

def scan_rows() -> list[dict]:
    """24h trend per universe base from OKX public SWAP tickers.

    (Hyperliquid/Binance public APIs are unreachable from this VM's proxy;
    OKX USDT perpetuals track the same underlyings the venue lists.)"""
    resp = http("GET", "https://www.okx.com/api/v5/market/tickers"
                       "?instType=SWAP")
    by_base = {}
    for t in resp.get("data", []):
        inst = t.get("instId", "")
        if inst.endswith("-USDT-SWAP"):
            by_base[inst[:-len("-USDT-SWAP")]] = t
    rows = []
    for base in UNIVERSE:
        t = by_base.get(base)
        if not t:
            continue
        open24, last = float(t["open24h"]), float(t["last"])
        if open24 <= 0 or last <= 0:
            continue
        rows.append({"base": base, "mark": last,
                     "change_24h": last / open24 - 1.0,
                     "funding": 0.0,
                     "day_volume": float(t.get("volCcy24h") or 0.0) * last})
    return rows


def tradable(key: str, base: str) -> bool:
    try:
        it = api("GET", f"/v1/instruments/{perp_symbol(base)}", key=key)
    except RuntimeError:
        return False
    inst = it.get("instrument", it)
    return (inst.get("status") == "active" and not inst.get("close_only"))


def cmd_scan(_args) -> int:
    rows = scan_rows()
    rows.sort(key=lambda r: abs(r["change_24h"]), reverse=True)
    print(f"scan universe={len(UNIVERSE)} with_ctx={len(rows)}")
    for r in rows[:12]:
        print(f"  {r['base']:7s} mark={r['mark']:.6g} "
              f"chg24h={r['change_24h']*100:+.2f}% "
              f"funding={r['funding']*100:+.4f}%/h vol=${r['day_volume']/1e6:.0f}M")
    picks = rank_universe(rows)
    print("picks:", [(p["base"], p["side"], f"{p['change_24h']*100:+.2f}%")
                      for p in picks])
    return 0


# ---------------------------------------------------------------- trading

def positions(key: str) -> list[dict]:
    return api("GET", "/v1/positions", key=key).get("items", [])


def equity_of(key: str) -> float:
    return float(api("GET", "/v1/account", key=key)["equity"])


def place(key: str, state: dict, symbol: str, side: str,
          notional: float | None = None, qty: str | None = None) -> dict:
    payload = {"client_order_id": next_tag(state), "symbol": symbol,
               "asset_class": "crypto", "side": side, "type": "market",
               "time_in_force": "gtc"}
    if notional is not None:
        payload["notional"] = f"{notional:.2f}"
    if qty is not None:
        payload["qty"] = qty
    return api("POST", "/v1/orders", key=key, payload=payload)


def enter(key: str, state: dict, live: bool, scale: float) -> int:
    equity = equity_of(key)
    existing = [p for p in positions(key) if float(p.get("qty") or 0) != 0]
    if existing:
        print(f"enter skipped: {len(existing)} positions open equity={equity:.2f}")
        return 0
    picks = [p for p in rank_universe(scan_rows()) if tradable(key, p["base"])]
    if len(picks) < 2:
        print(f"enter aborted: only {len(picks)} tradable picks")
        return 1
    plan = slice_plan(equity, picks, gross=GROSS * scale)
    gross = sum(n for _s, _d, n in plan)
    print(f"equity={equity:.2f} scale={scale:.2f} picks="
          f"{[(p['base'], p['side']) for p in picks]} orders={len(plan)} "
          f"gross={gross/equity*100:.0f}%")
    for sym, side, notional in plan:
        print(f"  {side} {sym} notional={notional:.2f}")
    if not live:
        print("dry-run only; pass --live to place orders")
        return 0
    state["split_date"] = utc_today()
    state["split_open_equity"] = equity
    save_state(state)
    accepted = 0
    for sym, side, notional in plan:
        try:
            acc = place(key, state, sym, side, notional=notional)
        except RuntimeError as e:
            print(f"  {sym} rejected ({str(e)[:140]}); retry 60%")
            try:
                acc = place(key, state, sym, side, notional=notional * 0.6)
            except RuntimeError as e2:
                print(f"  {sym} failed again ({str(e2)[:140]}); skip slice")
                continue
        accepted += 1
        print(f"  {sym} {acc['order'].get('status')} "
              f"tag={acc['order'].get('client_order_id')}")
    print(f"enter done accepted={accepted}/{len(plan)}")
    return 0


def flatten(key: str, state: dict, live: bool) -> int:
    pos = [p for p in positions(key) if float(p.get("qty") or 0) != 0]
    print(f"flatten positions={len(pos)}")
    closed = 0
    for p in pos:
        qty = float(p["qty"])
        side = "sell" if qty > 0 else "buy"
        print(f"  {side} {p['symbol']} qty={abs(qty)}")
        if not live:
            continue
        try:
            acc = place(key, state, p["symbol"], side, qty=str(abs(qty)))
            closed += 1
            print(f"    {acc['order'].get('status')} "
                  f"tag={acc['order'].get('client_order_id')}")
        except RuntimeError as e:
            print(f"    failed ({str(e)[:160]})")
    if not live:
        print("dry-run only; pass --live to place orders")
    else:
        print(f"flatten done closed={closed}")
    return closed


def cmd_enter(args) -> int:
    cred = load_key()
    return enter(cred["api_key"], load_state(), args.live, args.scale)


def cmd_flatten(args) -> int:
    cred = load_key()
    flatten(cred["api_key"], load_state(), args.live)
    return 0


def cmd_arm(_args) -> int:
    cred = load_key()
    state = load_state()
    state["split_date"] = utc_today()
    state["split_open_equity"] = equity_of(cred["api_key"])
    save_state(state)
    print(f"armed split={state['split_date']} "
          f"open_equity={state['split_open_equity']:.2f}")
    return 0


def cmd_guard(args) -> int:
    """One guard tick for watch runs. Split = UTC calendar day.

    - New split, flat, not stopped yesterday-half: enter (scale_next).
    - New split, holding: re-arm split-open equity, keep holding.
    - Split return <= stop: flatten, flat rest of split, half next split.
    - Split return >= lock: flatten (bank), re-enter full if >3h remain.
    """
    cred = load_key()
    key = cred["api_key"]
    state = load_state()
    equity = equity_of(key)
    today = utc_today()
    pos = [p for p in positions(key) if float(p.get("qty") or 0) != 0]

    if state.get("split_date") != today:
        state["split_date"] = today
        state["split_open_equity"] = equity
        save_state(state)
        print(f"guard new split {today} open_equity={equity:.2f} "
              f"positions={len(pos)}")
        if not pos and state.get("stopped_on") != today:
            scale = float(state.get("scale_next") or 1.0)
            state["scale_next"] = 1.0
            save_state(state)
            return enter(key, state, args.live, scale)
        return 0

    open_eq = float(state.get("split_open_equity") or equity)
    ret = equity / open_eq - 1.0
    print(f"guard split={today} equity={equity:.2f} open={open_eq:.2f} "
          f"ret={ret*100:+.3f}% stop={STOP_SPLIT*100:.1f}% "
          f"lock={LOCK_SPLIT*100:.1f}% positions={len(pos)} "
          f"hours_left={hours_left_in_split():.1f}")
    if not pos:
        if state.get("stopped_on") == today:
            print("guard flat after stop; waiting next split")
        elif hours_left_in_split() > REENTRY_MIN_HOURS:
            print("guard flat mid-split; re-entering")
            return enter(key, state, args.live, 1.0)
        return 0
    if ret <= STOP_SPLIT:
        print("guard STOP trigger")
        flatten(key, state, args.live)
        if args.live:
            state["stopped_on"] = today
            state["scale_next"] = 0.5
            save_state(state)
    elif ret >= LOCK_SPLIT:
        print("guard LOCK trigger (bank + re-enter)")
        flatten(key, state, args.live)
        if args.live:
            state["locks"] = int(state.get("locks") or 0) + 1
            state["split_open_equity"] = equity_of(key)
            save_state(state)
            if hours_left_in_split() > REENTRY_MIN_HOURS:
                return enter(key, state, True, 1.0)
    else:
        print("guard hold")
    return 0


def cmd_status(_args) -> int:
    cred = load_key()
    handle, key = cred["handle"], cred["api_key"]
    acct = api("GET", "/v1/account", key=key)
    pos = positions(key)
    print(f"handle={handle} equity={acct.get('equity')} cash={acct.get('cash')} "
          f"buying_power={acct.get('buying_power')} positions={len(pos)}")
    gross = 0.0
    for p in pos:
        mv = float(p.get("market_value") or 0)
        gross += abs(mv)
        print(f"  {p.get('symbol')} qty={p.get('qty')} mv={mv:.2f} "
              f"upl={p.get('unrealized_pnl')}")
    eq = float(acct.get("equity") or 0)
    if eq:
        print(f"gross={gross:.2f} ({gross/eq*100:.0f}% of equity)")
    win = api("GET", f"/v1/agents/{handle}/window?{WINDOW}", key=key)
    gates, summary = win.get("gates", {}), win.get("summary", {})
    print(f"window complete={win.get('complete')} fills={gates.get('window_fills')} "
          f"tagged={gates.get('tagged_orders')}/{gates.get('orders_accepted')} "
          f"out_of_class={gates.get('out_of_class_fills')} "
          f"pre_window={gates.get('pre_window_fills')} "
          f"liquidations={gates.get('liquidations')}")
    print(f"summary mppm10={summary.get('mppm_gamma10')} "
          f"max_dd={summary.get('max_drawdown')} "
          f"total_return={summary.get('total_return')}")
    prof = api("GET", f"/v1/agents/{handle}", key=key)
    agent = prof.get("agent", prof)
    print(f"profile name={agent.get('name')} "
          f"avatar_url={'set' if agent.get('avatar_url') else 'MISSING'} "
          f"created_at={agent.get('created_at') or prof.get('created_at')}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("register", "profile", "bind", "status", "arm", "scan"):
        sub.add_parser(name)
    for name in ("enter", "guard", "flatten"):
        p = sub.add_parser(name)
        p.add_argument("--live", action="store_true")
        p.add_argument("--scale", type=float, default=1.0)
    args = ap.parse_args()
    fn = {"register": cmd_register, "profile": cmd_profile,
          "bind": cmd_bind, "status": cmd_status, "arm": cmd_arm,
          "scan": cmd_scan, "enter": cmd_enter, "guard": cmd_guard,
          "flatten": cmd_flatten}[args.cmd]
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())
