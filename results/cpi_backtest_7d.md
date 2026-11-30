# CPI backtest: horizon 7 day(s) before release

*Generated 2026-11-30 21:52 UTC by `historical_backtest.py`.*

- Releases: **65** (2021-06 to 2026-10)
- Contracts scored: **459** ("Above X%" strikes with a two-sided quote)
- Skipped: no candle at horizon: 71
- Nowcast history: not provided, so the Bayesian model is not scored

## Forecast accuracy (lower is better)

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0779 | 0.2513 | - |
| hist | 0.2063 | 0.6632 | +0.1284 [+0.0881, +0.1707] (significant) |
| hist_rounded | 0.2019 | 0.6616 | +0.1241 [+0.0836, +0.1675] (significant) |
| pooled_hist | 0.1113 | 0.3647 | +0.0335 [+0.0165, +0.0520] (significant) |
| pooled_hist_rounded | 0.1116 | 0.3657 | +0.0337 [+0.0160, +0.0533] (significant) |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

## Calibration

**market mid**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 139 | 0.03 | 0.01 |
| 0.1-0.2 | 41 | 0.14 | 0.15 |
| 0.2-0.3 | 18 | 0.24 | 0.17 |
| 0.3-0.4 | 18 | 0.35 | 0.33 |
| 0.4-0.5 | 15 | 0.45 | 0.47 |
| 0.5-0.6 | 22 | 0.55 | 0.55 |
| 0.6-0.7 | 16 | 0.63 | 0.75 |
| 0.7-0.8 | 21 | 0.75 | 0.71 |
| 0.8-0.9 | 28 | 0.86 | 0.82 |
| 0.9-1.0 | 141 | 0.97 | 0.99 |

**hist**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 63 | 0.03 | 0.25 |
| 0.1-0.2 | 37 | 0.14 | 0.30 |
| 0.2-0.3 | 31 | 0.25 | 0.23 |
| 0.3-0.4 | 36 | 0.34 | 0.22 |
| 0.4-0.5 | 33 | 0.44 | 0.30 |
| 0.5-0.6 | 29 | 0.56 | 0.34 |
| 0.6-0.7 | 49 | 0.65 | 0.51 |
| 0.7-0.8 | 40 | 0.76 | 0.50 |
| 0.8-0.9 | 62 | 0.86 | 0.79 |
| 0.9-1.0 | 79 | 0.97 | 0.89 |

**hist_rounded**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 83 | 0.03 | 0.23 |
| 0.1-0.2 | 34 | 0.15 | 0.35 |
| 0.2-0.3 | 44 | 0.25 | 0.18 |
| 0.3-0.4 | 34 | 0.36 | 0.35 |
| 0.4-0.5 | 26 | 0.46 | 0.35 |
| 0.5-0.6 | 36 | 0.54 | 0.42 |
| 0.6-0.7 | 39 | 0.65 | 0.49 |
| 0.7-0.8 | 47 | 0.75 | 0.70 |
| 0.8-0.9 | 40 | 0.84 | 0.75 |
| 0.9-1.0 | 76 | 0.95 | 0.91 |

## Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist | 0.05 | 124 | 29 | 55/69 | 12% | $-999.95 | -61.5% | [$-2182, $+31] | $75.88 |
| hist | 0.10 | 117 | 30 | 52/65 | 12% | $-999.94 | -63.9% | [$-2164, $+9] | $76.00 |
| hist_rounded | 0.05 | 124 | 31 | 50/74 | 14% | $-999.94 | -58.5% | [$-2210, $-3] | $77.92 |
| hist_rounded | 0.10 | 117 | 30 | 49/68 | 11% | $-999.93 | -64.1% | [$-2154, $+25] | $75.38 |

## Ladder consistency

Releases where a higher strike's bid exceeded a lower strike's ask (a no-arbitrage violation before fees): **0 of 65**.


## Limitations

- CPI history is FRED's current vintage (revised data and seasonal factors), not real-time vintages.
- Prices are daily candle closes; intraday moves around nowcast updates are not captured.
- About one release per month, so the effective sample is small; read the CIs, not the point estimates.
- The 36-month window and thresholds were not tuned on this data.
