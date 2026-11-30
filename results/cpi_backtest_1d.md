# CPI backtest: horizon 1 day(s) before release

*Generated 2026-11-30 21:52 UTC by `historical_backtest.py`.*

- Releases: **65** (2021-06 to 2026-10)
- Contracts scored: **499** ("Above X%" strikes with a two-sided quote)
- Skipped: no candle at horizon: 31
- Nowcast history: not provided, so the Bayesian model is not scored

## Forecast accuracy (lower is better)

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0664 | 0.2186 | - |
| hist | 0.2023 | 0.6480 | +0.1359 [+0.0982, +0.1766] (significant) |
| hist_rounded | 0.1963 | 0.6421 | +0.1298 [+0.0914, +0.1717] (significant) |
| pooled_hist | 0.0993 | 0.3283 | +0.0328 [+0.0173, +0.0500] (significant) |
| pooled_hist_rounded | 0.0993 | 0.3283 | +0.0328 [+0.0164, +0.0509] (significant) |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

## Calibration

**market mid**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 179 | 0.03 | 0.01 |
| 0.1-0.2 | 31 | 0.14 | 0.16 |
| 0.2-0.3 | 15 | 0.25 | 0.07 |
| 0.3-0.4 | 16 | 0.34 | 0.25 |
| 0.4-0.5 | 17 | 0.45 | 0.47 |
| 0.5-0.6 | 17 | 0.55 | 0.59 |
| 0.6-0.7 | 22 | 0.64 | 0.73 |
| 0.7-0.8 | 17 | 0.75 | 0.71 |
| 0.8-0.9 | 25 | 0.85 | 0.84 |
| 0.9-1.0 | 160 | 0.97 | 0.98 |

**hist**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 63 | 0.03 | 0.25 |
| 0.1-0.2 | 40 | 0.14 | 0.28 |
| 0.2-0.3 | 38 | 0.25 | 0.21 |
| 0.3-0.4 | 42 | 0.34 | 0.19 |
| 0.4-0.5 | 40 | 0.44 | 0.25 |
| 0.5-0.6 | 34 | 0.56 | 0.29 |
| 0.6-0.7 | 52 | 0.65 | 0.50 |
| 0.7-0.8 | 40 | 0.76 | 0.50 |
| 0.8-0.9 | 65 | 0.86 | 0.78 |
| 0.9-1.0 | 85 | 0.96 | 0.89 |

**hist_rounded**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 83 | 0.03 | 0.23 |
| 0.1-0.2 | 39 | 0.15 | 0.31 |
| 0.2-0.3 | 53 | 0.25 | 0.17 |
| 0.3-0.4 | 41 | 0.36 | 0.29 |
| 0.4-0.5 | 30 | 0.46 | 0.30 |
| 0.5-0.6 | 42 | 0.54 | 0.38 |
| 0.6-0.7 | 39 | 0.65 | 0.49 |
| 0.7-0.8 | 48 | 0.75 | 0.69 |
| 0.8-0.9 | 42 | 0.84 | 0.76 |
| 0.9-1.0 | 82 | 0.95 | 0.91 |

## Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist | 0.05 | 130 | 30 | 67/63 | 9% | $-999.97 | -61.1% | [$-2126, $+6] | $78.70 |
| hist | 0.10 | 124 | 30 | 63/61 | 10% | $-999.96 | -63.5% | [$-2139, $-0] | $77.35 |
| hist_rounded | 0.05 | 136 | 30 | 66/70 | 11% | $-999.97 | -58.5% | [$-2132, $+8] | $80.24 |
| hist_rounded | 0.10 | 127 | 30 | 60/67 | 9% | $-999.96 | -60.9% | [$-2155, $+16] | $79.01 |

## Ladder consistency

Releases where a higher strike's bid exceeded a lower strike's ask (a no-arbitrage violation before fees): **0 of 65**.


## Limitations

- CPI history is FRED's current vintage (revised data and seasonal factors), not real-time vintages.
- Prices are daily candle closes; intraday moves around nowcast updates are not captured.
- About one release per month, so the effective sample is small; read the CIs, not the point estimates.
- The 36-month window and thresholds were not tuned on this data.
