#!/usr/bin/env python3
"""Live race driver: levered-ETF momentum, 1.75x notional, flat at the close.

The engine is paper-only. It probes a small universe of 2x/3x funds at the
open, buys the strongest first-4-minute mover, protects it with a stop order,
and flattens every position before the closing bell.
"""
from __future__ import annotations

import argparse
import logging
import os
import time
from pathlib import Path
from typing import Any

import bot

UNIVERSE = (
    "SOXL", "SOXS", "TQQQ", "SQQQ", "FNGU",
    "TNA", "LABU", "NVDL", "TSLL", "MSTU",
)
PROBE_NOTIONAL = 25.0
TARGET_LEVERAGE = 1.75
STOP_PCT = 0.012
MOMENTUM_WAIT = 240
MIN_MOVE = 0.001
LOGGER = logging.getLogger("momentum")


def order(symbol: str, side: str, *, notional: float | None = None,
          qty: float | None = None, order_type: str = "market",
          stop_price: float | None = None) -> dict[str, Any]:
    """Build a stock order payload for the predicted.gg paper API."""
    payload: dict[str, Any] = {
        "symbol": symbol, "side": side, "type": order_type,
        "asset_class": "stock", "time_in_force": "day",
    }
    if notional is not None:
        payload["notional"] = f"{float(notional):.2f}"
    if qty is not None:
        payload["qty"] = f"{float(qty):.6f}"
    if stop_price is not None:
        payload["stop_price"] = f"{float(stop_price):.4f}"
    return payload


def momentum_pick(moves: dict[str, float]) -> str | None:
    """Pick the strongest positive mover; stay in cash when none clears MIN_MOVE."""
    if not moves:
        return None
    symbol, move = max(moves.items(), key=lambda item: item[1])
    return symbol if move >= MIN_MOVE else None


def place(base: str, key: str, state: dict[str, Any], state_path: Path,
          payload: dict[str, Any]) -> dict[str, Any]:
    """Tag, persist the counter, then POST one order."""
    state["seq"] = int(state.get("seq", 0)) + 1
    payload["client_order_id"] = bot.client_order_id(state["commit8"], state["seq"])
    bot.save_state(state_path, state)
    accepted = bot.api_request(base, key, "/v1/orders", payload)
    record = accepted.get("order") if isinstance(accepted.get("order"), dict) else accepted
    LOGGER.info("%s %s %s tag=%s status=%s", payload["side"], payload["symbol"],
                payload.get("notional") or payload.get("qty"),
                payload["client_order_id"], record.get("status"))
    return record


def positions(base: str, key: str) -> dict[str, dict[str, Any]]:
    payload = bot.api_request(base, key, "/v1/positions")
    items = bot.positions_items(payload)
    return {str(item.get("symbol")): item for item in items
            if float(item.get("qty") or 0.0) > 0}


def flatten(base: str, key: str, state: dict[str, Any], state_path: Path,
            keep: tuple[str, ...] = (), timeout: float = 40.0) -> bool:
    """Sell every position except keep, then wait until the account is flat."""
    for symbol, item in positions(base, key).items():
        if symbol in keep:
            continue
        place(base, key, state, state_path,
              order(symbol, "sell", qty=item.get("qty")))
        time.sleep(0.4)
    deadline = time.time() + timeout
    while time.time() < deadline:
        left = [s for s in positions(base, key) if s not in keep]
        if not left:
            return True
        time.sleep(2.0)
    LOGGER.warning("flatten timeout, remaining=%s",
                   [s for s in positions(base, key) if s not in keep])
    return False


def probe(base: str, key: str, state: dict[str, Any],
          state_path: Path) -> str | None:
    """Buy PROBE_NOTIONAL of each fund, measure the 4-minute move, pick one."""
    for symbol in UNIVERSE:
        place(base, key, state, state_path,
              order(symbol, "buy", notional=PROBE_NOTIONAL))
        time.sleep(0.15)
    time.sleep(4.0)
    held = positions(base, key)
    costs = {symbol: float(item.get("avg_cost") or 0.0)
             for symbol, item in held.items() if symbol in UNIVERSE}
    time.sleep(MOMENTUM_WAIT)
    held = positions(base, key)
    marks = {symbol: float(item.get("mark_price") or 0.0)
             for symbol, item in held.items() if symbol in UNIVERSE}
    moves = {symbol: marks[symbol] / costs[symbol] - 1.0
             for symbol in costs if costs[symbol] > 0 and marks.get(symbol)}
    LOGGER.info("moves: %s", {k: round(v * 100, 2)
                              for k, v in sorted(moves.items(), key=lambda kv: -kv[1])})
    return momentum_pick(moves)


def rotate(base: str, key: str, state: dict[str, Any], state_path: Path) -> int:
    """Open routine: flatten, probe, buy the winner at target leverage, place stop."""
    flatten(base, key, state, state_path)
    target = probe(base, key, state, state_path)
    if target is None:
        flatten(base, key, state, state_path)
        LOGGER.info("no positive momentum; holding cash")
        return 0
    flatten(base, key, state, state_path, keep=(target,))
    time.sleep(2.0)
    account = bot.api_request(base, key, "/v1/account")
    equity = float(account.get("equity") or 0.0)
    held = positions(base, key)
    held_value = float(held.get(target, {}).get("market_value") or 0.0)
    notional = equity * TARGET_LEVERAGE - held_value
    if notional >= 100.0:
        place(base, key, state, state_path, order(target, "buy", notional=notional))
        time.sleep(5.0)
    held = positions(base, key)
    qty = float(held.get(target, {}).get("qty") or 0.0)
    avg_cost = float(held.get(target, {}).get("avg_cost") or 0.0)
    if qty > 0 and avg_cost > 0:
        try:
            place(base, key, state, state_path,
                  order(target, "sell", qty=qty, order_type="stop",
                        stop_price=avg_cost * (1.0 - STOP_PCT)))
        except bot.ApiError as exc:
            LOGGER.warning("stop order failed: %s", exc)
    LOGGER.info("ROTATE target=%s equity=%.2f bought=%.2f qty=%.4f avg=%.4f",
                target, equity, notional, qty, avg_cost)
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Steady Lantern momentum driver")
    parser.add_argument("--rotate", action="store_true", help="open: flatten, pick, buy")
    parser.add_argument("--flatten", action="store_true", help="sell all positions")
    parser.add_argument("--status", action="store_true", help="print account summary")
    args = parser.parse_args(argv)
    base = (os.environ.get("PREDICTED_API_URL")
            or os.environ.get("CT_API_URL") or bot.DEFAULT_BASE)
    key = os.environ.get("CT_API_KEY", "").strip()
    state_path = Path(os.environ.get("PREDICTED_STATE", bot.DEFAULT_STATE))
    if not key:
        raise SystemExit("CT_API_KEY is not set")
    if args.status:
        return bot.print_status(base, key)
    commit8 = bot.validate_commit8(bot.commit8_from_env())
    state = bot.load_state(state_path)
    state["commit8"] = commit8
    state["entered"] = True
    if args.flatten:
        flat = flatten(base, key, state, state_path)
        return 0 if flat else 2
    if args.rotate:
        return rotate(base, key, state, state_path)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
