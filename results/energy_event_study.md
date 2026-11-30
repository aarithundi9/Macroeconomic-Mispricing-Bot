# Energy and nowcast event study: do Kalshi CPI prices lag?

*Generated 2026-11-30 22:35 UTC by `energy_event_study.py`. Releases 2022-01 to 2026-10; hourly Kalshi quotes; FRED daily energy.*

Response variable: change in the market-implied expected CPI MoM print (percentage points). Energy slopes are scaled to **pp of implied CPI per +10% energy move**. CIs bootstrap whole releases.

## Primary tests (pre-specified)

| Test | Slope | 95% CI | Obs | Releases |
|---|---|---|---|---|
| H1: gasoline shock -> next-day drift (reference month) | +0.009 pp | [+0.003, +0.015] **(significant)** | 1135 | 58 |
| H2: nowcast change -> next-day drift | +0.007 | [-0.071, +0.087] | 1178 | 46 |

A positive, significant slope would mean the market keeps moving in the shock's direction after the information is public (a lag). H2 is a fraction: +0.20 would mean 20% of a nowcast move is priced only on the following day.

### Robustness: control for the next day's own energy move (added after seeing results)

The drift window (3 p.m. day d -> 3 p.m. day d+1) also contains day d+1's energy move. If energy moves are autocorrelated, H1 could reflect that instead of a lag. Coefficient on day-d return, controlling for the day-(d+1) return:

| Signal | Drift slope, controlled (pp per +10%) | 95% CI | Obs | Releases |
|---|---|---|---|---|
| gasoline_nyh | +0.009 pp | [+0.003, +0.015] **(significant)** | 1135 | 58 |
| wti | +0.007 pp | [+0.002, +0.012] **(significant)** | 1136 | 58 |
| heating_oil | +0.008 pp | [+0.000, +0.017] **(significant)** | 1135 | 58 |

Day-to-day autocorrelation of gasoline spot returns (full FRED history): +0.011.

## Does the market respond at all? (same-window slopes)

| Signal | Slope (pp per +10%) | 95% CI | Obs | Releases |
|---|---|---|---|---|
| gasoline_nyh: same day (reference month) | +0.007 pp | [-0.004, +0.017] | 1120 | 58 |
| brent: same day (reference month) | +0.017 pp | [+0.006, +0.030] **(significant)** | 1136 | 58 |
| wti: same day (reference month) | +0.016 pp | [+0.002, +0.031] **(significant)** | 1121 | 58 |
| heating_oil: same day (reference month) | +0.005 pp | [-0.003, +0.014] | 1120 | 58 |
| natgas: same day (reference month) | -0.000 pp | [-0.003, +0.002] | 1122 | 58 |

## Lag tests for other energy series (secondary)

| Signal | Next-day drift slope (pp per +10%) | 95% CI | Obs | Releases |
|---|---|---|---|---|
| brent | +0.007 pp | [-0.002, +0.015] | 1151 | 58 |
| wti | +0.007 pp | [+0.001, +0.012] **(significant)** | 1136 | 58 |
| heating_oil | +0.009 pp | [+0.000, +0.018] **(significant)** | 1135 | 58 |
| natgas | -0.002 pp | [-0.003, -0.000] **(significant)** | 1137 | 58 |

## Placebo: energy moves after the reference month has ended

That month's energy prices are already fixed, so a rational market should not react.

| Signal | Same-day slope (pp per +10%) | 95% CI | Obs | Releases |
|---|---|---|---|---|
| gasoline_nyh: same day (after month end) | +0.002 pp | [-0.003, +0.007] | 432 | 58 |
| brent: same day (after month end) | +0.002 pp | [-0.005, +0.008] | 438 | 58 |

## Nowcast timing

Which day's Brent price shows up in each daily nowcast change (reference-month days only):

| Alignment | Slope (nowcast pp per unit log return) | 95% CI | Obs |
|---|---|---|---|
| Brent return 0 business day(s) before nowcast date | +0.111 | [-0.031, +0.244] | 933 |
| Brent return 1 business day(s) before nowcast date | +0.226 | [+0.067, +0.378] | 933 |
| Brent return 2 business day(s) before nowcast date | -0.044 | [-0.152, +0.062] | 933 |

Market response to nowcast changes by window (slope = fraction of the nowcast change):

| Window | Slope | 95% CI | Obs | Releases |
|---|---|---|---|---|
| before: 4 p.m. previous day -> 8 a.m. publication day | -0.047 | [-0.110, +0.015] | 1218 | 46 |
| publication day: 8 a.m. -> 4 p.m. | +0.086 | [+0.010, +0.155] **(significant)** | 1221 | 46 |
| after: 4 p.m. -> 4 p.m. next day (H2) | +0.007 | [-0.071, +0.087] | 1178 | 46 |

## EIA weekly retail gasoline release

| Window | Slope (pp per +10% retail gas) | 95% CI | Obs | Releases |
|---|---|---|---|---|
| 24 hours after publication | +0.020 pp | [-0.002, +0.046] | 234 | 58 |

## Tradability check (pre-specified)

Top-20% gasoline days in the reference month (|log return| >= 0.029): buy the strike nearest 50% (among strikes with spread <= 0.10) in the shock's direction at 3 p.m., exit next day at 3 p.m. Median entry spread 0.040; average round-trip cost (half-spreads + fees) 0.078.

*Correction: the first version of this check had no spread filter, so it often picked empty books whose mid happens to be 0.5 and overstated costs (~19c vs ~7c).*

| Measure | Mean per contract | 95% CI | Trades |
|---|---|---|---|
| Move at mid prices (signal only) | +0.0100 | [-0.0037, +0.0257] | 206 |
| Net: buy at ask, sell at bid, fees both legs | -0.0682 | [-0.0846, -0.0518] | 206 |

## Notes and limitations

- FRED daily spot prices are end-of-day assessments; treating them as public at 3 p.m. ET is an approximation (Brent and NYMEX settle at 2:30 p.m. ET).
- Hourly candles only exist when something traded or quotes changed; quotes are carried forward.
- The nowcast's time of day is not published; its windows use whole-day anchors.
- Observations within a release are correlated; only release-level bootstrap CIs are reported.
- Secondary tests are exploratory; with this many of them, one may look significant by chance.

## Timing sources

- [BLS CPI release 8:30 a.m. ET; Kalshi closes minutes before](https://kalshi.com/economics/cpi-predictions)
- [NYMEX RBOB daily settlement 14:28-14:30 ET](https://cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/457088078/NYMEX+RBOB+Gasoline)
- [EIA NYMEX prices are official 2:30 p.m. closes](https://www.eia.gov/dnav/pet/pet_pri_fut_s1_d.htm)
- [EIA Gasoline and Diesel Fuel Update moved to Tuesday ~10 a.m. ET from April 2025](https://www.eia.gov/petroleum/gasdiesel/notice.php)
- [EIA Weekly Petroleum Status Report: Wednesday 10:30 a.m. ET](https://www.eia.gov/petroleum/supply/weekly/schedule.php)
- [Cleveland Fed nowcast inputs (daily Brent, weekly gasoline) and FAQ](https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/indicators-and-data/inflation-nowcasting/nowcasting_faqs.pdf)