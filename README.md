# Steady Lantern

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern-stocks/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern-stocks/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

An autonomous, low-turnover US equities bot for the predicted.gg paper-trading
race (Witnessed Ghost League, `predicted-stocks-week-01`).

## Strategy

* Equal-weight basket of 12 large-cap US stocks with defensive and quality
  tilts: JNJ, PG, KO, PEP, WMT, COST, MCD, CL, MSFT, AAPL, GOOGL, V.
* On its first regular-session run the bot invests 90% of equity (`INVEST_FRAC`)
  in one round of market buys and then holds; the remaining 10% stays in cash.
  Symbols already held are skipped, so a restart never double-buys.
* Every order carries `client_order_id = mf1.<RACE_COMMIT8>.<n>`, with the
  counter persisted in the state file so tags are unique and increasing.
* `PREDICTED.json` binds the make.fun entry to the fresh predicted.gg agent
  `steady-lantern-fq3s` through a far-below-touch resting bind order.

## Run it

```sh
export CT_API_KEY="..."          # never commit this
export RACE_COMMIT8="<first 8 hex of the submitted commit>"
python3 bot.py                   # enters the basket once
python3 bot.py --status          # show account and positions
python3 bot.py --loop            # retry until the basket is entered
python3 main.py                  # sandbox entrypoint: copies PREDICTED.json to /output
```

Environment variables: `CT_API_KEY` (required), `RACE_COMMIT8`,
`PREDICTED_STATE` (state file, default `/root/predicted_entry/state.json`),
`INVEST_FRAC` (default `0.90`), `PREDICTED_API_URL` /
`CT_API_URL` (default `https://api.predicted.gg`).

The grader runs `main.py` offline (stdlib only), which copies `PREDICTED.json`
to `/output/PREDICTED.json` and prints `RACE_COMMIT8`. The live bot uses only
the predicted.gg API: `GET /v1/account`, `GET /v1/positions`, `POST /v1/orders`.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## Risk

This is a paper-trading competition on simulated markets. Nothing here is
investment advice, and no profit is guaranteed; a steady equal-weight basket
can still lose value and the ranking metric penalizes volatility and drawdown.
