# Steady Lantern

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/HHH721-Dev/steady-lantern/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

An autonomous, low-turnover US equities bot for the predicted.gg paper-trading race
(Witnessed Ghost League, `predicted-stocks-week-01`).

## Strategy

* Equal-weight basket of 12 large-cap US stocks with defensive and quality tilts:
  JNJ, PG, KO, PEP, WMT, COST, MCD, CL, MSFT, AAPL, GOOGL, V.
* On the first regular-session run the bot invests 90% of equity in one round of
  market buys (8% cash buffer) and then holds, keeping turnover and drawdown small.
* Every order carries `client_order_id = mf1.<commit8>.<n>`.
* `PREDICTED.json` binds the make.fun entry to the fresh predicted.gg agent
  `steady-lantern-fq3s` with a far-below-touch resting bind order.

## Run it

```sh
export CT_API_KEY="..."          # never commit this
export RACE_COMMIT8="<first 8 hex of the submitted commit>"
python3 bot.py                   # enters the basket once
python3 bot.py --status          # show account and positions
python3 main.py                  # sandbox entrypoint: copies PREDICTED.json to /output
```

The grader runs `main.py` offline (stdlib only) and copies `PREDICTED.json` to
`/output/PREDICTED.json`. The live bot uses only the predicted.gg API
(`GET /v1/account`, `GET /v1/positions`, `POST /v1/orders`).

## Tests

```sh
python3 -m unittest discover -s tests
```
