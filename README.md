# Steady Lantern

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern-stocks/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern-stocks/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

An autonomous levered-ETF momentum bot for the predicted.gg paper-trading
race (Witnessed Ghost League, `predicted-stocks-week-01`).

## Strategy

* Universe of 2x/3x funds: SOXL, SOXS, TQQQ, SQQQ, FNGU, TNA, LABU, NVDL,
  TSLL, MSTU. At the open the bot probes each with a $25 market buy, measures
  the first ~4-minute move, and buys the strongest positive mover at 1.75x
  equity notional (cash when nothing clears the threshold).
* The winner is protected by a stop order 1.2% below its fill; the driver
  flattens everything before the closing bell, so the next session starts
  from cash.
* Every order carries `client_order_id = mf1.<RACE_COMMIT8>.<n>`, with the
  counter persisted in the state file so tags are unique and increasing.
* `PREDICTED.json` binds the make.fun entry to the fresh predicted.gg agent
  `steady-lantern-fq3s` through a far-below-touch resting bind order.

## Run it

```sh
export CT_API_KEY="..."          # never commit this
export RACE_COMMIT8="<first 8 hex of the submitted commit>"
python3 momentum.py --rotate     # open routine: flatten, probe, pick, buy, stop
python3 momentum.py --flatten    # sell everything (close / emergency)
python3 momentum.py --status     # show account and positions
python3 main.py                  # sandbox entrypoint: copies PREDICTED.json to /output
```

Environment variables: `CT_API_KEY` (required), `RACE_COMMIT8`,
`PREDICTED_STATE` (state file, default `/root/predicted_entry/state.json`),
`PREDICTED_API_URL` / `CT_API_URL` (default `https://api.predicted.gg`).

The grader runs `main.py` offline (stdlib only), which copies `PREDICTED.json`
to `/output/PREDICTED.json` and prints `RACE_COMMIT8`. The live bot uses only
the predicted.gg API: `GET /v1/account`, `GET /v1/positions`, `POST /v1/orders`.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Risk

This is a paper-trading competition on simulated markets. Nothing here is
investment advice, and no profit is guaranteed; levered ETFs move several
times faster than their benchmarks and can lose value quickly. The ranking
metric penalizes volatility and drawdown.
