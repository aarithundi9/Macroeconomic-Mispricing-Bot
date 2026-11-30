# CPI backtest: horizon 1 day(s) before release

*Generated 2026-11-30 21:55 UTC by `historical_backtest.py`.*

- Releases: **65** (2021-06 to 2026-10)
- Contracts scored: **499** ("Above X%" strikes with a two-sided quote)
- Skipped: no candle at horizon: 31
- Nowcast models scored on **34** releases (2024-01 to 2026-10), 274 contracts

Models: `hist` = normal fit to the last 36 CPI MoM changes; `hist_rounded` = same with one-decimal settlement; `nowcast` = Cleveland Fed nowcast (as published before the price snapshot) + historical bias, sigma = its past error SD at this horizon; `bayes` = precision-weighted combination of `hist` and `nowcast`; `pooled_x` = 50/50 log-odds average of the market price and model x.

## 1. Full sample: history-only models

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0664 | 0.2186 | - |
| hist | 0.2023 | 0.6480 | +0.1359 [+0.0982, +0.1766] (significant) |
| hist_rounded | 0.1963 | 0.6421 | +0.1298 [+0.0914, +0.1717] (significant) |
| pooled_hist | 0.0993 | 0.3283 | +0.0328 [+0.0173, +0.0500] (significant) |
| pooled_hist_rounded | 0.0993 | 0.3283 | +0.0328 [+0.0164, +0.0509] (significant) |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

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

### Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist | 0.05 | 130 | 30 | 67/63 | 9% | $-999.97 | -61.1% | [$-2126, $+6] | $78.70 |
| hist | 0.10 | 124 | 30 | 63/61 | 10% | $-999.96 | -63.5% | [$-2139, $-0] | $77.35 |
| hist_rounded | 0.05 | 136 | 30 | 66/70 | 11% | $-999.97 | -58.5% | [$-2132, $+8] | $80.24 |
| hist_rounded | 0.10 | 127 | 30 | 60/67 | 9% | $-999.96 | -60.9% | [$-2155, $+16] | $79.01 |

## 2. Nowcast models (same releases for every row)

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0588 | 0.1975 | - |
| hist_rounded | 0.1650 | 0.5810 | +0.1062 [+0.0601, +0.1549] (significant) |
| nowcast | 0.0832 | 0.2688 | +0.0244 [+0.0067, +0.0425] (significant) |
| bayes | 0.0946 | 0.3385 | +0.0359 [+0.0122, +0.0630] (significant) |
| pooled_nowcast | 0.0615 | 0.2074 | +0.0028 [-0.0062, +0.0120] |
| pooled_bayes | 0.0704 | 0.2373 | +0.0116 [-0.0014, +0.0263] |
| nowcast_nobias | 0.0680 | 0.2222 | +0.0092 [-0.0040, +0.0224] |
| bayes_nobias | 0.0867 | 0.3111 | +0.0279 [+0.0040, +0.0542] (significant) |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

`*_nobias` rows are a post-hoc ablation added after seeing the results (the bias estimated on 2023 had the opposite sign from 2024 on); treat them as diagnostics, not as a pre-registered model.

**market mid**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 95 | 0.02 | 0.02 |
| 0.1-0.2 | 16 | 0.14 | 0.12 |
| 0.2-0.3 | 5 | 0.25 | 0.00 |
| 0.3-0.4 | 7 | 0.34 | 0.14 |
| 0.4-0.5 | 10 | 0.44 | 0.30 |
| 0.5-0.6 | 8 | 0.55 | 0.62 |
| 0.6-0.7 | 11 | 0.64 | 0.64 |
| 0.7-0.8 | 8 | 0.75 | 0.75 |
| 0.8-0.9 | 8 | 0.86 | 0.88 |
| 0.9-1.0 | 106 | 0.97 | 0.98 |

**nowcast**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 107 | 0.02 | 0.03 |
| 0.1-0.2 | 19 | 0.13 | 0.21 |
| 0.2-0.3 | 12 | 0.25 | 0.33 |
| 0.3-0.4 | 15 | 0.37 | 0.80 |
| 0.4-0.5 | 8 | 0.45 | 0.75 |
| 0.5-0.6 | 7 | 0.54 | 1.00 |
| 0.6-0.7 | 10 | 0.64 | 0.70 |
| 0.7-0.8 | 18 | 0.74 | 0.94 |
| 0.8-0.9 | 9 | 0.85 | 1.00 |
| 0.9-1.0 | 69 | 0.97 | 0.99 |

**bayes**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 111 | 0.01 | 0.06 |
| 0.1-0.2 | 17 | 0.15 | 0.29 |
| 0.2-0.3 | 9 | 0.24 | 0.44 |
| 0.3-0.4 | 11 | 0.36 | 0.45 |
| 0.4-0.5 | 7 | 0.45 | 0.71 |
| 0.5-0.6 | 11 | 0.55 | 0.73 |
| 0.6-0.7 | 7 | 0.65 | 1.00 |
| 0.7-0.8 | 12 | 0.75 | 0.75 |
| 0.8-0.9 | 16 | 0.85 | 1.00 |
| 0.9-1.0 | 73 | 0.98 | 0.97 |

### Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist_rounded | 0.05 | 149 | 32 | 86/63 | 9% | $-999.84 | -37.3% | [$-3068, $+1535] | $159.82 |
| hist_rounded | 0.10 | 132 | 32 | 77/55 | 8% | $-999.80 | -37.3% | [$-3038, $+1510] | $162.69 |
| nowcast | 0.05 | 103 | 34 | 7/96 | 27% | $-847.45 | -21.0% | [$-2366, $+1289] | $192.73 |
| nowcast | 0.10 | 79 | 32 | 5/74 | 28% | $-748.45 | -20.7% | [$-2277, $+1437] | $181.16 |
| bayes | 0.05 | 92 | 33 | 13/79 | 30% | $-870.07 | -23.9% | [$-2151, $+744] | $166.85 |
| bayes | 0.10 | 69 | 28 | 8/61 | 32% | $-666.85 | -20.6% | [$-2051, $+1209] | $154.34 |

### Nowcast inputs per release

| Release | Nowcast | Printed | Error SD used | Bias used | Weight on nowcast | Past errors |
|---|---|---|---|---|---|---|
| 2024-01 | 0.131 | 0.3 | 0.106 | -0.113 | 0.90 | 12 |
| 2024-02 | 0.434 | 0.4 | 0.128 | -0.091 | 0.86 | 13 |
| 2024-03 | 0.341 | 0.4 | 0.124 | -0.087 | 0.86 | 14 |
| 2024-04 | 0.412 | 0.3 | 0.126 | -0.078 | 0.86 | 15 |
| 2024-05 | 0.085 | 0.0 | 0.122 | -0.080 | 0.87 | 16 |
| 2024-06 | 0.068 | -0.1 | 0.118 | -0.080 | 0.88 | 17 |
| 2024-07 | 0.237 | 0.2 | 0.116 | -0.085 | 0.88 | 18 |
| 2024-08 | 0.205 | 0.2 | 0.113 | -0.082 | 0.89 | 19 |
| 2024-09 | 0.106 | 0.2 | 0.112 | -0.079 | 0.89 | 20 |
| 2024-10 | 0.182 | 0.2 | 0.115 | -0.070 | 0.89 | 21 |
| 2024-11 | 0.263 | 0.3 | 0.114 | -0.066 | 0.88 | 22 |
| 2024-12 | 0.377 | 0.4 | 0.113 | -0.062 | 0.87 | 23 |
| 2025-01 | 0.242 | 0.5 | 0.112 | -0.058 | 0.87 | 24 |
| 2025-02 | 0.230 | 0.2 | 0.127 | -0.046 | 0.84 | 25 |
| 2025-03 | 0.028 | -0.1 | 0.124 | -0.045 | 0.84 | 26 |
| 2025-04 | 0.218 | 0.2 | 0.123 | -0.048 | 0.81 | 27 |
| 2025-05 | 0.125 | 0.1 | 0.121 | -0.047 | 0.82 | 28 |
| 2025-06 | 0.254 | 0.3 | 0.119 | -0.046 | 0.79 | 29 |
| 2025-07 | 0.160 | 0.2 | 0.118 | -0.043 | 0.63 | 30 |
| 2025-08 | 0.305 | 0.4 | 0.117 | -0.041 | 0.62 | 31 |
| 2025-09 | 0.376 | 0.3 | 0.117 | -0.036 | 0.61 | 32 |
| 2025-10 | 0.183 | 0.2 | 0.116 | -0.037 | 0.60 | 33 |
| 2025-11 | 0.322 | 0.2 | 0.114 | -0.036 | 0.61 | 34 |
| 2025-12 | 0.205 | 0.3 | 0.114 | -0.038 | 0.58 | 35 |
| 2026-01 | 0.135 | 0.2 | 0.114 | -0.035 | 0.58 | 36 |
| 2026-02 | 0.249 | 0.3 | 0.114 | -0.032 | 0.56 | 37 |
| 2026-03 | 0.844 | 0.9 | 0.113 | -0.030 | 0.52 | 38 |
| 2026-04 | 0.448 | 0.6 | 0.112 | -0.028 | 0.66 | 39 |
| 2026-05 | 0.459 | 0.5 | 0.114 | -0.023 | 0.68 | 40 |
| 2026-06 | -0.061 | -0.4 | 0.113 | -0.021 | 0.69 | 41 |
| 2026-07 | 0.087 | 0.1 | 0.122 | -0.029 | 0.74 | 42 |
| 2026-08 | 0.359 | 0.4 | 0.121 | -0.028 | 0.75 | 43 |
| 2026-09 | 0.531 | 0.6 | 0.120 | -0.026 | 0.75 | 44 |
| 2026-10 | 0.242 | 0.4 | 0.120 | -0.024 | 0.77 | 45 |

## Ladder consistency

Releases where a higher strike's bid exceeded a lower strike's ask (a no-arbitrage violation before fees): **0 of 65**.


## Limitations

- CPI history is FRED's current vintage (revised data and seasonal factors), not real-time vintages.
- Prices are daily candle closes; intraday moves around nowcast updates are not captured.
- About one release per month, so the effective sample is small; read the CIs, not the point estimates.
- The 36-month window, 12-release error warm-up and thresholds were not tuned on this data.
