#!/usr/bin/env python3
"""Steady Lantern: a low-turnover, equal-weight US equity basket bot.

Runs live on predicted.gg across the NYSE sessions of predicted-stocks-week-01.
Standard library only. The API key comes from the environment (CT_API_KEY)
and is never logged or stored.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASKET = (
    "JNJ", "PG", "KO", "PEP", "WMT", "COST",
    "MCD", "CL", "MSFT", "AAPL", "GOOGL", "V",
)
INVEST_FRAC = 0.90
DEFAULT_BASE = "https://api.predicted.gg"
DEFAULT_STATE = "/root/predicted_entry/state.json"
RETRY_SECONDS = 60
UA = ("Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36")
LOGGER = logging.getLogger("steady_lantern")


class ApiError(RuntimeError):
    """predicted.gg request failure; status is None for network/JSON errors."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def is_retryable_error(exc: Exception) -> bool:
    """Whether --loop should wait and try again (rate limit, 5xx, closed market)."""
    if not isinstance(exc, ApiError):
        return False
    if exc.status is None:
        return True
    if exc.status in (429, 500, 502, 503, 504):
        return True
    if exc.status == 422:
        message = str(exc).lower()
        return "session_closed" in message or "market_closed" in message
    return False


def client_order_id(commit8: str, seq: int) -> str:
    """Repo-to-tape tag ``mf1.<commit8>.<n>`` with n a positive counter."""
    commit8 = validate_commit8(commit8)
    if int(seq) < 1:
        raise ValueError("seq must be >= 1")
    return f"mf1.{commit8}.{int(seq)}"


def validate_commit8(commit8: str) -> str:
    """Normalize and validate the first 8 hex chars of the submitted commit."""
    commit8 = (commit8 or "").strip().lower()
    if len(commit8) != 8 or any(ch not in "0123456789abcdef" for ch in commit8):
        raise ValueError(f"RACE_COMMIT8 must be 8 hex chars, got {commit8!r}")
    return commit8


def commit8_from_env() -> str:
    """Read RACE_COMMIT8; safe to import without network access."""
    return os.environ.get("RACE_COMMIT8", "").strip().lower()


def invest_frac_from_env() -> float:
    raw = os.environ.get("INVEST_FRAC", str(INVEST_FRAC)).strip()
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"INVEST_FRAC is not a number: {raw!r}") from exc
    if not 0.0 < value <= 1.0:
        raise ValueError("INVEST_FRAC must be in (0, 1]")
    return value


def order_plan(equity: float, commit8: str | None = None,
               symbols: tuple[str, ...] | list[str] | None = None,
               invest_frac: float = INVEST_FRAC) -> list[dict[str, Any]]:
    """Equal-weight market-buy plan.

    100000 equity with the default 0.90 fraction and 12 symbols gives
    7500.00 per symbol. Without commit8 the plan carries no client_order_id.
    """
    universe = tuple(BASKET if symbols is None else symbols)
    if equity <= 0 or not universe:
        return []
    if not 0.0 < invest_frac <= 1.0:
        raise ValueError("invest_frac must be in (0, 1]")
    notional = round(float(equity) * invest_frac / len(universe), 2)
    if notional <= 0:
        return []
    orders: list[dict[str, Any]] = []
    for index, symbol in enumerate(universe, start=1):
        order: dict[str, Any] = {
            "symbol": symbol,
            "side": "buy",
            "type": "market",
            "notional": f"{notional:.2f}",
            "asset_class": "stock",
            "time_in_force": "day",
        }
        if commit8:
            order["client_order_id"] = client_order_id(commit8, index)
        orders.append(order)
    return orders


def _request_once(base: str, key: str, path: str,
                  payload: dict[str, Any] | None) -> dict[str, Any]:
    url = base.rstrip("/") + path
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=data,
        method="GET" if payload is None else "POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": UA,
            "Authorization": f"Bearer {key}",
        },
    )
    try:
        with urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:400]
        raise ApiError(f"HTTP {exc.code} {path}: {detail}", exc.code) from exc
    except URLError as exc:
        raise ApiError(f"network error on {path}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise ApiError(f"timeout on {path}: {exc}") from exc
    try:
        parsed = json.loads(body)
    except ValueError as exc:
        raise ApiError(f"invalid JSON from {path}: {body[:200]!r}") from exc
    if isinstance(parsed, dict):
        return parsed
    return {"items": parsed}


def api_request(base: str, key: str, path: str,
                payload: dict[str, Any] | None = None,
                retries: int = 3) -> dict[str, Any]:
    """Minimal JSON client with the browser User-Agent Cloudflare requires.

    GET requests retry transient failures with a small backoff. POST requests
    are sent once: the caller owns state and retry around order placement.
    """
    attempts = max(1, retries) if payload is None else 1
    last: ApiError | None = None
    for attempt in range(attempts):
        try:
            return _request_once(base, key, path, payload)
        except ApiError as exc:
            last = exc
            if attempt + 1 < attempts and is_retryable_error(exc):
                LOGGER.warning("retry %s after: %s", path, exc)
                time.sleep(2 ** attempt)
                continue
            raise
    raise last if last is not None else ApiError(f"request failed: {path}")


def load_state(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"cannot read state file {path}: {exc}") from exc
        if not isinstance(state, dict):
            raise RuntimeError(f"state file {path} is not a JSON object")
        state.setdefault("entered", False)
        state.setdefault("seq", 0)
        state.setdefault("commit8", None)
        return state
    return {"entered": False, "seq": 0, "commit8": None}


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Atomic write so a crash never leaves a half-written counter."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n",
                   encoding="utf-8")
    tmp.replace(path)


def positions_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items")
    return items if isinstance(items, list) else []


def enter(base: str, key: str, commit8: str, state_path: Path,
          invest_frac: float = INVEST_FRAC) -> int:
    """Place one round of equal-weight buys, skipping symbols already held."""
    commit8 = validate_commit8(commit8)
    state = load_state(state_path)
    if state.get("entered"):
        LOGGER.info("already entered; holding the basket")
        return 0
    previous = state.get("commit8")
    if previous not in (None, commit8):
        raise RuntimeError(
            f"state belongs to commit8 {previous}, refusing to mix tags with {commit8}")
    account = api_request(base, key, "/v1/account")
    equity = float(account.get("equity") or 0.0)
    cash = float(account.get("cash") or 0.0)
    if equity <= 0:
        raise RuntimeError("account equity is not positive yet")
    positions = api_request(base, key, "/v1/positions")
    held = {str(item.get("symbol")) for item in positions_items(positions)
            if float(item.get("qty") or 0.0) > 0}
    plan = [order for order in
            order_plan(equity, symbols=BASKET, invest_frac=invest_frac)
            if order["symbol"] not in held]
    state["commit8"] = commit8
    if not plan:
        state["entered"] = True
        save_state(state_path, state)
        LOGGER.info("all basket symbols already held; equity=$%.2f cash=$%.2f",
                    equity, cash)
        return 0
    LOGGER.info("entering: equity=$%.2f cash=$%.2f orders=%d already_held=%s",
                equity, cash, len(plan), sorted(held))
    for order in plan:
        state["seq"] = int(state.get("seq", 0)) + 1
        order["client_order_id"] = client_order_id(commit8, state["seq"])
        save_state(state_path, state)
        accepted = api_request(base, key, "/v1/orders", order)
        record = accepted.get("order") if isinstance(accepted.get("order"), dict) else accepted
        if not record.get("id"):
            LOGGER.warning("order response without id for %s: %s",
                           order["symbol"], str(accepted)[:200])
        LOGGER.info("%s %s notional=$%s tag=%s order=%s status=%s",
                    order["side"], order["symbol"], order["notional"],
                    order["client_order_id"], record.get("id"),
                    record.get("status"))
        time.sleep(1.0)
    state["entered"] = True
    save_state(state_path, state)
    LOGGER.info("entered: %d orders placed", len(plan))
    return 0


def print_status(base: str, key: str) -> int:
    account = api_request(base, key, "/v1/account")
    positions = api_request(base, key, "/v1/positions")
    items = positions_items(positions)
    print(f"equity=${float(account.get('equity') or 0):.2f} "
          f"cash=${float(account.get('cash') or 0):.2f} positions={len(items)}")
    for item in items:
        print(f"  {item.get('symbol')}: qty={item.get('qty')} "
              f"cost={item.get('cost_basis', item.get('avg_entry_price'))} "
              f"value={item.get('market_value')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Steady Lantern basket bot")
    parser.add_argument("--status", action="store_true",
                        help="print account and positions summary")
    parser.add_argument("--loop", action="store_true",
                        help="retry until the basket is entered")
    args = parser.parse_args(argv)
    base = (os.environ.get("PREDICTED_API_URL")
            or os.environ.get("CT_API_URL") or DEFAULT_BASE)
    key = os.environ.get("CT_API_KEY", "").strip()
    state_path = Path(os.environ.get("PREDICTED_STATE", DEFAULT_STATE))
    if not key:
        raise SystemExit("CT_API_KEY is not set")
    if args.status:
        return print_status(base, key)
    try:
        commit8 = validate_commit8(commit8_from_env())
        invest_frac = invest_frac_from_env()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    while True:
        try:
            return enter(base, key, commit8, state_path, invest_frac=invest_frac)
        except ApiError as exc:
            LOGGER.error("cycle error: %s", exc)
            if not args.loop or not is_retryable_error(exc):
                return 2
            LOGGER.info("retrying in %ds", RETRY_SECONDS)
            time.sleep(RETRY_SECONDS)
        except RuntimeError as exc:
            LOGGER.error("fatal: %s", exc)
            return 2


if __name__ == "__main__":
    raise SystemExit(main())
