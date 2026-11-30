# CPI backtest: horizon 7 day(s) before release

*Generated 2026-11-30 21:55 UTC by `historical_backtest.py`.*

- Releases: **65** (2021-06 to 2026-10)
- Contracts scored: **459** ("Above X%" strikes with a two-sided quote)
- Skipped: no candle at horizon: 71
- Nowcast models scored on **34** releases (2024-01 to 2026-10), 257 contracts

Models: `hist` = normal fit to the last 36 CPI MoM changes; `hist_rounded` = same with one-decimal settlement; `nowcast` = Cleveland Fed nowcast (as published before the price snapshot) + historical bias, sigma = its past error SD at this horizon; `bayes` = precision-weighted combination of `hist` and `nowcast`; `pooled_x` = 50/50 log-odds average of the market price and model x.

## 1. Full sample: history-only models

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0779 | 0.2513 | - |
| hist | 0.2063 | 0.6632 | +0.1284 [+0.0881, +0.1707] (significant) |
| hist_rounded | 0.2019 | 0.6616 | +0.1241 [+0.0836, +0.1675] (significant) |
| pooled_hist | 0.1113 | 0.3647 | +0.0335 [+0.0165, +0.0520] (significant) |
| pooled_hist_rounded | 0.1116 | 0.3657 | +0.0337 [+0.0160, +0.0533] (significant) |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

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

### Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist | 0.05 | 124 | 29 | 55/69 | 12% | $-999.95 | -61.5% | [$-2182, $+31] | $75.88 |
| hist | 0.10 | 117 | 30 | 52/65 | 12% | $-999.94 | -63.9% | [$-2164, $+9] | $76.00 |
| hist_rounded | 0.05 | 124 | 31 | 50/74 | 14% | $-999.94 | -58.5% | [$-2210, $-3] | $77.92 |
| hist_rounded | 0.10 | 117 | 30 | 49/68 | 11% | $-999.93 | -64.1% | [$-2154, $+25] | $75.38 |

## 2. Nowcast models (same releases for every row)

| Model | Brier | Log loss | Brier vs market (95% CI over releases) |
|---|---|---|---|
| market mid | 0.0667 | 0.2205 | - |
| hist_rounded | 0.1692 | 0.5965 | +0.1024 [+0.0527, +0.1546] (significant) |
| nowcast | 0.0867 | 0.2753 | +0.0199 [+0.0027, +0.0371] (significant) |
| bayes | 0.0988 | 0.3508 | +0.0320 [+0.0071, +0.0588] (significant) |
| pooled_nowcast | 0.0682 | 0.2250 | +0.0015 [-0.0076, +0.0104] |
| pooled_bayes | 0.0774 | 0.2571 | +0.0107 [-0.0034, +0.0262] |
| nowcast_nobias | 0.0702 | 0.2288 | +0.0035 [-0.0111, +0.0177] |
| bayes_nobias | 0.0898 | 0.3230 | +0.0231 [-0.0033, +0.0519] |

Negative difference = model beats the market. The CI resamples whole releases, because all strikes in one release share a single outcome.

`*_nobias` rows are a post-hoc ablation added after seeing the results (the bias estimated on 2023 had the opposite sign from 2024 on); treat them as diagnostics, not as a pre-registered model.

**market mid**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 83 | 0.03 | 0.02 |
| 0.1-0.2 | 18 | 0.14 | 0.17 |
| 0.2-0.3 | 9 | 0.24 | 0.11 |
| 0.3-0.4 | 9 | 0.35 | 0.22 |
| 0.4-0.5 | 5 | 0.45 | 0.20 |
| 0.5-0.6 | 11 | 0.55 | 0.64 |
| 0.6-0.7 | 11 | 0.63 | 0.64 |
| 0.7-0.8 | 6 | 0.76 | 0.83 |
| 0.8-0.9 | 14 | 0.86 | 0.86 |
| 0.9-1.0 | 91 | 0.97 | 0.99 |

**nowcast**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 98 | 0.01 | 0.03 |
| 0.1-0.2 | 20 | 0.14 | 0.20 |
| 0.2-0.3 | 11 | 0.26 | 0.36 |
| 0.3-0.4 | 14 | 0.36 | 0.86 |
| 0.4-0.5 | 7 | 0.45 | 0.71 |
| 0.5-0.6 | 8 | 0.55 | 1.00 |
| 0.6-0.7 | 10 | 0.65 | 0.70 |
| 0.7-0.8 | 14 | 0.74 | 0.93 |
| 0.8-0.9 | 11 | 0.84 | 1.00 |
| 0.9-1.0 | 64 | 0.98 | 0.98 |

**bayes**

| Predicted bin | Contracts | Avg predicted | Realized YES rate |
|---|---|---|---|
| 0.0-0.1 | 102 | 0.01 | 0.06 |
| 0.1-0.2 | 19 | 0.15 | 0.32 |
| 0.2-0.3 | 6 | 0.25 | 0.50 |
| 0.3-0.4 | 11 | 0.35 | 0.55 |
| 0.4-0.5 | 9 | 0.46 | 0.67 |
| 0.5-0.6 | 9 | 0.55 | 0.78 |
| 0.6-0.7 | 6 | 0.66 | 1.00 |
| 0.7-0.8 | 13 | 0.74 | 0.77 |
| 0.8-0.9 | 13 | 0.86 | 1.00 |
| 0.9-1.0 | 69 | 0.98 | 0.97 |

### Trading simulation

Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; quarter Kelly, $50 cap, $1000 start, Kalshi fees, spread <= 0.10, one trade per contract.

| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |
|---|---|---|---|---|---|---|---|---|---|
| hist_rounded | 0.05 | 145 | 31 | 78/67 | 12% | $-999.65 | -34.6% | [$-2797, $+797] | $166.82 |
| hist_rounded | 0.10 | 117 | 32 | 67/50 | 13% | $-999.43 | -35.4% | [$-2719, $+913] | $165.18 |
| nowcast | 0.05 | 92 | 31 | 5/87 | 30% | $-849.62 | -25.2% | [$-1960, $+682] | $144.75 |
| nowcast | 0.10 | 68 | 27 | 3/65 | 32% | $-740.36 | -24.3% | [$-1900, $+1037] | $137.44 |
| bayes | 0.05 | 86 | 28 | 10/76 | 38% | $-865.07 | -24.7% | [$-1918, $+489] | $140.52 |
| bayes | 0.10 | 63 | 25 | 4/59 | 32% | $-858.40 | -31.5% | [$-1804, $+323] | $122.29 |

### Nowcast inputs per release

| Release | Nowcast | Printed | Error SD used | Bias used | Weight on nowcast | Past errors |
|---|---|---|---|---|---|---|
| 2024-01 | 0.184 | 0.3 | 0.106 | -0.111 | 0.90 | 12 |
| 2024-02 | 0.434 | 0.4 | 0.119 | -0.094 | 0.87 | 13 |
| 2024-03 | 0.341 | 0.4 | 0.116 | -0.090 | 0.88 | 14 |
| 2024-04 | 0.412 | 0.3 | 0.118 | -0.080 | 0.87 | 15 |
| 2024-05 | 0.085 | 0.0 | 0.114 | -0.082 | 0.88 | 16 |
| 2024-06 | 0.068 | -0.1 | 0.111 | -0.082 | 0.89 | 17 |
| 2024-07 | 0.237 | 0.2 | 0.109 | -0.087 | 0.90 | 18 |
| 2024-08 | 0.205 | 0.2 | 0.107 | -0.084 | 0.90 | 19 |
| 2024-09 | 0.106 | 0.2 | 0.105 | -0.080 | 0.90 | 20 |
| 2024-10 | 0.182 | 0.2 | 0.110 | -0.072 | 0.90 | 21 |
| 2024-11 | 0.263 | 0.3 | 0.109 | -0.068 | 0.89 | 22 |
| 2024-12 | 0.377 | 0.4 | 0.108 | -0.063 | 0.88 | 23 |
| 2025-01 | 0.242 | 0.5 | 0.107 | -0.060 | 0.88 | 24 |
| 2025-02 | 0.230 | 0.2 | 0.123 | -0.047 | 0.85 | 25 |
| 2025-03 | 0.028 | -0.1 | 0.120 | -0.046 | 0.85 | 26 |
| 2025-04 | 0.218 | 0.2 | 0.119 | -0.049 | 0.82 | 27 |
| 2025-05 | 0.125 | 0.1 | 0.117 | -0.048 | 0.82 | 28 |
| 2025-06 | 0.254 | 0.3 | 0.115 | -0.047 | 0.80 | 29 |
| 2025-07 | 0.160 | 0.2 | 0.114 | -0.044 | 0.65 | 30 |
| 2025-08 | 0.305 | 0.4 | 0.113 | -0.042 | 0.63 | 31 |
| 2025-09 | 0.376 | 0.3 | 0.114 | -0.037 | 0.62 | 32 |
| 2025-10 | 0.183 | 0.2 | 0.113 | -0.038 | 0.62 | 33 |
| 2025-11 | 0.322 | 0.2 | 0.111 | -0.037 | 0.62 | 34 |
| 2025-12 | 0.205 | 0.3 | 0.111 | -0.039 | 0.59 | 35 |
| 2026-01 | 0.135 | 0.2 | 0.111 | -0.035 | 0.59 | 36 |
| 2026-02 | 0.249 | 0.3 | 0.111 | -0.033 | 0.57 | 37 |
| 2026-03 | 0.844 | 0.9 | 0.110 | -0.031 | 0.54 | 38 |
| 2026-04 | 0.448 | 0.6 | 0.110 | -0.028 | 0.67 | 39 |
| 2026-05 | 0.459 | 0.5 | 0.112 | -0.024 | 0.69 | 40 |
| 2026-06 | -0.061 | -0.4 | 0.111 | -0.022 | 0.70 | 41 |
| 2026-07 | 0.087 | 0.1 | 0.120 | -0.030 | 0.75 | 42 |
| 2026-08 | 0.359 | 0.4 | 0.119 | -0.029 | 0.75 | 43 |
| 2026-09 | 0.531 | 0.6 | 0.118 | -0.027 | 0.76 | 44 |
| 2026-10 | 0.242 | 0.4 | 0.117 | -0.025 | 0.77 | 45 |

## Ladder consistency

Releases where a higher strike's bid exceeded a lower strike's ask (a no-arbitrage violation before fees): **0 of 65**.


## Limitations

- CPI history is FRED's current vintage (revised data and seasonal factors), not real-time vintages.
- Prices are daily candle closes; intraday moves around nowcast updates are not captured.
- About one release per month, so the effective sample is small; read the CIs, not the point estimates.
- The 36-month window, 12-release error warm-up and thresholds were not tuned on this data.
