#!/usr/bin/env python3
"""Steady Lantern: a low-turnover, equal-weight US equity basket bot.

Places one round of tagged market buys (client_order_id = mf1.<commit8>.<n>)
during a regular NYSE session and holds the basket through the race window.
Standard library only; the API key is read from CT_API_KEY and never logged.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASKET = (
    "JNJ", "PG", "KO", "PEP", "WMT", "COST",
    "MCD", "CL", "MSFT", "AAPL", "GOOGL", "V",
)
INVEST_FRAC = 0.90
UA = ("Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/141.0 Safari/537.36")


def client_order_id(commit8: str, seq: int) -> str:
    return f"mf1.{commit8.lower()}.{seq}"


def order_plan(equity: float, symbols: tuple[str, ...] = BASKET,
               invest_frac: float = INVEST_FRAC) -> list[dict[str, Any]]:
    """Pure planner: one notional buy per symbol, equal weight, 2-decimal money."""
    if equity <= 0 or not symbols:
        return []
    notional = round(equity * invest_frac / len(symbols), 2)
    return [
        {"symbol": s, "side": "buy", "type": "market",
         "notional": f"{notional:.2f}", "asset_class": "stock",
         "time_in_force": "day"}
        for s in symbols
    ]


def api_json(base: str, key: str, path: str,
             payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(base.rstrip("/") + path, data=data,
                  method="GET" if payload is None else "POST",
                  headers={"Accept": "application/json",
                           "Content-Type": "application/json",
                           "User-Agent": UA,
                           "Authorization": f"Bearer {key}"})
    try:
        with urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} {path}: "
                           f"{exc.read().decode(errors='replace')[:400]}") from exc


def load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text())
    return {"entered": False, "seq": 0, "commit8": None}


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(path)


def enter(base: str, key: str, commit8: str, state_path: Path) -> int:
    state = load_state(state_path)
    if state.get("entered"):
        print("already entered; holding the basket")
        return 0
    if state.get("commit8") not in (None, commit8):
        raise RuntimeError("state belongs to a different commit8")
    account = api_json(base, key, "/v1/account")
    equity = float(account.get("equity") or 0.0)
    positions = api_json(base, key, "/v1/positions")
    held = {str(i.get("symbol")) for i in positions.get("items", [])
            if float(i.get("qty") or 0.0) > 0}
    plan = [o for o in order_plan(equity) if o["symbol"] not in held]
    state["commit8"] = commit8
    for order in plan:
        state["seq"] = int(state.get("seq", 0)) + 1
        order["client_order_id"] = client_order_id(commit8, state["seq"])
        accepted = api_json(base, key, "/v1/orders", order)
        o = accepted.get("order") or {}
        print(f"{order['side']} {order['symbol']} notional=${order['notional']} "
              f"id={order['client_order_id']} order={o.get('id')} "
              f"status={o.get('status')}")
        save_state(state_path, state)
        time.sleep(1.0)
    if plan:
        state["entered"] = True
        save_state(state_path, state)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true", help="print account and positions")
    ap.add_argument("--loop", action="store_true", help="retry entry every 60s until done")
    args = ap.parse_args()
    base = os.environ.get("PREDICTED_API_URL") or os.environ.get("CT_API_URL") or "https://api.predicted.gg"
    key = os.environ.get("CT_API_KEY", "").strip()
    commit8 = os.environ.get("RACE_COMMIT8", "").strip().lower()
    state_path = Path(os.environ.get("PREDICTED_STATE", "/root/predicted_entry/state.json"))
    if not key:
        raise SystemExit("CT_API_KEY is not set")
    if args.status:
        print(json.dumps(api_json(base, key, "/v1/account"), indent=1)[:800])
        print(json.dumps(api_json(base, key, "/v1/positions"), indent=1)[:1500])
        return 0
    if len(commit8) != 8:
        raise SystemExit("RACE_COMMIT8 must be 8 hex chars")
    while True:
        try:
            return enter(base, key, commit8, state_path)
        except RuntimeError as exc:
            print(f"cycle error: {exc}", file=sys.stderr)
            if not args.loop or "session_closed" in str(exc) or "422" in str(exc):
                return 2
            time.sleep(60)


if __name__ == "__main__":
    raise SystemExit(main())
