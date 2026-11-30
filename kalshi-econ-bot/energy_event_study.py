"""Event study: do Kalshi CPI prices lag energy-price and nowcast shocks?

    python energy_event_study.py fetch   # hourly Kalshi quotes + FRED energy -> data/
    python energy_event_study.py run     # -> results/energy_event_study.md

Question
--------
Headline CPI's month-to-month swings are driven mostly by energy, and energy
prices are public in real time. If Kalshi's CPI ladder reprices *slowly* after
an energy move, the price should keep drifting in the shock's direction after
the move is already public. That drift would be tradeable even if no model
beats the market on average.

Release timing used (all US Eastern; sources in the report)
-----------------------------------------------------------
* BLS CPI: 8:30 a.m. on release day. Kalshi KXCPI closes a few minutes before.
* NYMEX WTI / RBOB / heating oil settle on a 2:28-2:30 p.m. window; ICE Brent
  settles 7:30 p.m. London (2:30 p.m. ET). FRED's daily spot series (EIA
  data) are end-of-day assessments, so each day-d energy price is treated as
  public at **3:00 p.m. ET on day d**.
* EIA weekly retail gasoline (Monday prices): released Mondays ~5:00 p.m. ET
  until 2025-04-07, Tuesdays ~10:00 a.m. ET from then on (Wednesday after a
  Monday holiday; holiday shifts are approximated as +1 day).
* Cleveland Fed nowcast: updated each business day; the time of day is not
  published, so the nowcast tests use whole calendar-day windows and the report
  shows which day's Brent price each nowcast update reflects.

Market measure
--------------
For each release the "Above X%" ladder is turned into one number, the
market-implied expected CPI MoM print. With strikes s_1 < ... < s_n and
P_i = P(print > s_i), E[print] = s_1 + sum_i gap_i * P_i, so a change in the
implied mean is sum_i gap_i * dP_i (gap = distance to the next strike, 0.1
for the last). Quotes are bid/ask mids, carried forward from the last hourly
candle; strikes with no two-sided quote at either end are skipped.

Pre-specified tests (fixed before running)
------------------------------------------
Unit of observation: one (release, energy business day d) pair. Slopes are
OLS with intercept; 95% CIs bootstrap whole releases.

Primary
  H1  NY Harbor gasoline spot (DGASNYH) log return on day d, restricted to days
      inside the CPI reference month. Response: change in implied mean from
      3 p.m. day d to 3 p.m. the next energy business day ("drift").
      Lag => slope > 0.
  H2  Cleveland Fed daily CPI MoM nowcast change on day d. Response: change in
      implied mean from 4 p.m. day d to 4 p.m. the next day ("drift").
      Lag => slope > 0. Same units (MoM %), so slope = fraction of the nowcast
      change still to be priced.

Secondary (reported, not used to claim an edge)
  * Same-window ("contemporaneous") slopes, as a sanity check that the market
    responds at all.
  * Brent (nowcast input), WTI, heating oil, Henry Hub natural gas.
  * Placebo: energy days AFTER the reference month ends. That month's energy
    prices are already fixed, so the market should not respond.
  * EIA weekly retail gasoline release: response in the 24 hours after the
    publication time vs the change in retail prices.
  * Tradability: on the top-20% |gasoline| days in the reference month, buy
    the strike nearest 50% in the shock's direction at the 3 p.m. ask and
    sell at the next day's 3 p.m. bid, paying Kalshi fees on both legs.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import gzip
import math
import random
import statistics
import urllib.request
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import historical_backtest as hb

ET = ZoneInfo("America/New_York")
DATA_DIR = hb.DATA_DIR
RESULTS_DIR = hb.RESULTS_DIR
HOURLY_CSV = DATA_DIR / "kalshi_cpi_hourly.csv.gz"
ENERGY_CSV = DATA_DIR / "energy_daily_fred.csv"
CACHE_DIR = DATA_DIR / ".hourly_cache"     # gitignored

ENERGY_SERIES = {
    "gasoline_nyh": "DGASNYH",     # NY Harbor conventional gasoline spot, $/gal
    "brent": "DCOILBRENTEU",       # Brent spot, $/bbl (the nowcast's daily input)
    "wti": "DCOILWTICO",           # WTI Cushing spot, $/bbl
    "heating_oil": "DHOILNYH",     # NY Harbor No. 2 heating oil spot, $/gal
    "natgas": "DHHNGSP",           # Henry Hub natural gas spot, $/MMBtu
    "retail_gas_weekly": "GASREGW",  # EIA US regular retail gasoline, Monday prices
}
FIRST_RELEASE = "2022-01"
LOOKBACK_DAYS = 80               # hourly history fetched before each close
ENERGY_PUBLIC = time(15, 0)      # day-d spot prices treated as public at 3 p.m. ET
NOWCAST_ANCHOR = time(16, 0)     # end of the nowcast's publication day
EIA_TUESDAY_SWITCH = date(2025, 4, 7)
FEE_RATE = 0.07


# =================================================================== fetch

def fetch() -> None:
    fetch_energy()
    fetch_hourly()


def fetch_energy() -> None:
    print("FRED energy series ...")
    series: dict[str, dict[str, float]] = {}
    for name, sid in ENERGY_SERIES.items():
        rows = {}
        with urllib.request.urlopen(f"{hb.FRED_CSV_URL.split('?')[0]}?id={sid}", timeout=30) as r:
            for line in r.read().decode().splitlines()[1:]:
                d, _, v = line.partition(",")
                try:
                    rows[d] = float(v)
                except ValueError:
                    pass
        series[name] = rows
        print(f"  {name}: {len(rows)} obs, last {max(rows)}")
    dates = sorted(set().union(*[s.keys() for s in series.values()]))
    with ENERGY_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["date"] + list(ENERGY_SERIES))
        for d in dates:
            if d >= "2021-01-01":
                w.writerow([d] + [series[n].get(d, "") for n in ENERGY_SERIES])



def fetch_hourly() -> None:
    markets = [r for r in csv.DictReader(hb.MARKETS_CSV.open(encoding="utf-8"))
               if r["ref_month"] >= FIRST_RELEASE]
    # Per-contract cache so an interrupted download resumes where it stopped.
    CACHE_DIR.mkdir(exist_ok=True)
    print(f"Kalshi hourly candles for {len(markets)} contracts (cache: {CACHE_DIR}) ...")
    for i, m in enumerate(markets):
        out = CACHE_DIR / f"{m['ticker']}.csv"
        if out.exists():
            continue
        close = datetime.fromisoformat(m["close_time"].replace("Z", "+00:00"))
        start = int((close - timedelta(days=LOOKBACK_DAYS)).timestamp())
        end = int(close.timestamp())
        data = None
        for path in (f"/historical/markets/{m['ticker']}/candlesticks",
                     f"/series/KXCPI/markets/{m['ticker']}/candlesticks"):
            data = hb._get(path, start_ts=start, end_ts=end, period_interval=60)
            if data and data.get("candlesticks"):
                break
        rows = []
        for c in (data or {}).get("candlesticks", []):
            bid, ask = hb._px(c.get("yes_bid")), hb._px(c.get("yes_ask"))
            if bid is not None and ask is not None:
                rows.append((c["end_period_ts"], bid, ask))
        tmp = out.with_suffix(".tmp")
        with tmp.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
        tmp.replace(out)
        if (i + 1) % 25 == 0 or i == len(markets) - 1:
            print(f"  [{i + 1}/{len(markets)}] {m['ticker']}: {len(rows)} hours", flush=True)

    with gzip.open(HOURLY_CSV, "wt", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "ts", "bid", "ask"])
        for m in markets:
            path = CACHE_DIR / f"{m['ticker']}.csv"
            if path.exists():
                for ts, bid, ask in csv.reader(path.open(encoding="utf-8")):
                    w.writerow([m["ticker"], ts, bid, ask])
    print(f"Wrote {HOURLY_CSV}")


# ==================================================================== load

class Ladder:
    """Hourly quotes for one release; answers 'implied-mean change' queries."""

    def __init__(self, ref: str, close: datetime, strikes: dict[str, float]):
        self.ref, self.close = ref, close
        self.strikes = strikes                     # ticker -> strike
        self.ts: dict[str, list[int]] = defaultdict(list)
        self.q: dict[str, list[tuple[float, float]]] = defaultdict(list)
        order = sorted(strikes.values())
        self.gap = {s: (order[i + 1] - s if i + 1 < len(order) else 0.1) for i, s in enumerate(order)}

    def add(self, ticker: str, ts: int, bid: float, ask: float) -> None:
        self.ts[ticker].append(ts)
        self.q[ticker].append((bid, ask))

    def quote(self, ticker: str, at: datetime) -> tuple[float, float] | None:
        ts = self.ts.get(ticker)
        if not ts:
            return None
        i = bisect.bisect_right(ts, int(at.timestamp())) - 1
        if i < 0:
            return None
        bid, ask = self.q[ticker][i]
        if not (0.0 <= bid < ask <= 1.0) or (bid == 0.0 and ask == 1.0):
            return None
        return bid, ask

    def d_mean(self, t0: datetime, t1: datetime) -> float | None:
        """Change in market-implied expected print between t0 and t1."""
        if t1 >= self.close or t0 >= t1:
            return None
        total, used = 0.0, 0
        for tk, s in self.strikes.items():
            a, b = self.quote(tk, t0), self.quote(tk, t1)
            if a is None or b is None:
                continue
            total += self.gap[s] * ((b[0] + b[1]) / 2 - (a[0] + a[1]) / 2)
            used += 1
        return total if used >= 3 else None

    def atm(self, at: datetime, max_spread: float = 0.10) -> tuple[str, float, float] | None:
        """Strike whose mid is closest to 0.5 at time ``at``, among strikes with
        a real market (spread <= ``max_spread``). Without the filter, an empty
        book (bid 0.01 / ask 0.99) has a mid of exactly 0.5 and gets picked."""
        best = None
        for tk in self.strikes:
            q = self.quote(tk, at)
            if q is None or q[1] - q[0] > max_spread:
                continue
            dist = abs((q[0] + q[1]) / 2 - 0.5)
            if best is None or dist < best[0]:
                best = (dist, tk, q)
        return (best[1], *best[2]) if best else None


def load_ladders() -> dict[str, Ladder]:
    rows = [r for r in csv.DictReader(hb.MARKETS_CSV.open(encoding="utf-8"))
            if r["ref_month"] >= FIRST_RELEASE]
    by_ticker, ladders = {}, {}
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["ref_month"]].append(r)
    for ref, rs in grouped.items():
        close = datetime.fromisoformat(rs[0]["close_time"].replace("Z", "+00:00"))
        ladders[ref] = Ladder(ref, close, {r["ticker"]: float(r["strike"]) for r in rs})
        for r in rs:
            by_ticker[r["ticker"]] = ladders[ref]
    with gzip.open(HOURLY_CSV, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            lad = by_ticker.get(r["ticker"])
            if lad:
                lad.add(r["ticker"], int(r["ts"]), float(r["bid"]), float(r["ask"]))
    return ladders


def load_energy() -> dict[str, list[tuple[date, float]]]:
    out: dict[str, list[tuple[date, float]]] = defaultdict(list)
    with ENERGY_CSV.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            d = date.fromisoformat(r["date"])
            for name in ENERGY_SERIES:
                if r[name]:
                    out[name].append((d, float(r[name])))
    return out


def at_et(d: date, t: time) -> datetime:
    return datetime.combine(d, t, tzinfo=ET).astimezone(timezone.utc)


def in_ref_month(d: date, ref: str) -> bool:
    return d.strftime("%Y-%m") == ref


# ================================================================== stats

def ols_slope(pts: list[tuple[float, float]]) -> float:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else float("nan")


def boot_slope(obs: list[tuple[str, float, float]], n: int = 2000, seed: int = 5):
    """obs = [(release, x, y)]; returns (slope, lo, hi, n_obs, n_releases)."""
    g = defaultdict(list)
    for ref, x, y in obs:
        g[ref].append((x, y))
    keys = list(g)
    point = ols_slope([p for k in keys for p in g[k]])
    rng = random.Random(seed)
    stats = []
    for _ in range(n):
        pts = [p for _ in keys for p in g[rng.choice(keys)]]
        if len({x for x, _ in pts}) > 1:
            stats.append(ols_slope(pts))
    stats.sort()
    return point, stats[int(0.025 * len(stats))], stats[int(0.975 * len(stats)) - 1], len(obs), len(keys)


def boot_mean(obs: list[tuple[str, float]], n: int = 2000, seed: int = 9):
    g = defaultdict(list)
    for ref, v in obs:
        g[ref].append(v)
    keys = list(g)
    rng = random.Random(seed)
    stats = sorted(statistics.fmean([v for _ in keys for v in g[rng.choice(keys)]]) for _ in range(n))
    return statistics.fmean(v for _, v in obs), stats[int(0.025 * n)], stats[int(0.975 * n)]


def ols2(pts: list[tuple[float, float, float]]) -> float:
    """Coefficient on x1 in y = a + b1*x1 + b2*x2 (pts = [(x1, x2, y)])."""
    n = len(pts)
    m1 = sum(p[0] for p in pts) / n
    m2 = sum(p[1] for p in pts) / n
    my = sum(p[2] for p in pts) / n
    s11 = sum((p[0] - m1) ** 2 for p in pts)
    s22 = sum((p[1] - m2) ** 2 for p in pts)
    s12 = sum((p[0] - m1) * (p[1] - m2) for p in pts)
    s1y = sum((p[0] - m1) * (p[2] - my) for p in pts)
    s2y = sum((p[1] - m2) * (p[2] - my) for p in pts)
    det = s11 * s22 - s12 ** 2
    return (s22 * s1y - s12 * s2y) / det if det else float("nan")


def boot_ols2(obs, n: int = 2000, seed: int = 6):
    """obs = [(release, x1, x2, y)] -> (b1, lo, hi, n_obs, n_releases)."""
    g = defaultdict(list)
    for ref, x1, x2, y in obs:
        g[ref].append((x1, x2, y))
    keys = list(g)
    point = ols2([p for k in keys for p in g[k]])
    rng = random.Random(seed)
    stats = sorted(ols2([p for _ in keys for p in g[rng.choice(keys)]]) for _ in range(n))
    return point, stats[int(0.025 * n)], stats[int(0.975 * n)], len(obs), len(keys)


def energy_obs_controlled(ladders, energy, name):
    """Drift window with the next day's own return as a control."""
    series = energy[name]
    out = []
    for i in range(1, len(series) - 3):
        (d_prev, p_prev), (d, p), (d_next, p_next) = series[i - 1], series[i], series[i + 1]
        if min(p, p_prev, p_next) <= 0:
            continue
        r, r_next = math.log(p / p_prev), math.log(p_next / p)
        t0, t1 = at_et(d, ENERGY_PUBLIC), at_et(d_next, ENERGY_PUBLIC)
        for ref, lad in ladders.items():
            if not in_ref_month(d, ref):
                continue
            dm = lad.d_mean(t0, t1)
            if dm is not None:
                out.append((ref, r, r_next, dm))
    return out


def fee(price: float) -> float:
    return FEE_RATE * price * (1 - price)


# ================================================================= events

def energy_obs(ladders, energy, name, window, months="in"):
    """(release, log return on day d, implied-mean change in window)."""
    series = energy[name]
    out = []
    for i in range(1, len(series) - 3):
        d_prev, p_prev = series[i - 1]
        d, p = series[i]
        d_next = series[i + 1][0]
        if p <= 0 or p_prev <= 0:
            continue
        r = math.log(p / p_prev)
        if window == "contemp":
            t0, t1 = at_et(d_prev, ENERGY_PUBLIC), at_et(d, ENERGY_PUBLIC)
        else:
            t0, t1 = at_et(d, ENERGY_PUBLIC), at_et(d_next, ENERGY_PUBLIC)
        for ref, lad in ladders.items():
            inside = in_ref_month(d, ref)
            after = d.strftime("%Y-%m") > ref
            if (months == "in" and not inside) or (months == "after" and not after):
                continue
            dm = lad.d_mean(t0, t1)
            if dm is not None:
                out.append((ref, r, dm))
    return out


def nowcast_obs(ladders, window):
    """(release, nowcast change published on day d, implied-mean change)."""
    nc = hb.load_nowcasts()
    out = []
    for ref, series in nc.items():
        lad = ladders.get(ref)
        if not lad:
            continue
        for (d0, v0), (d1, v1) in zip(series, series[1:]):
            day = date.fromisoformat(d1)
            prev = date.fromisoformat(d0)
            if window == "pre":        # previous anchor -> start of publication day
                t0, t1 = at_et(prev, NOWCAST_ANCHOR), at_et(day, time(8, 0))
            elif window == "day":      # publication day, 8 a.m. -> 4 p.m.
                t0, t1 = at_et(day, time(8, 0)), at_et(day, NOWCAST_ANCHOR)
            else:                      # drift: 4 p.m. day -> 4 p.m. next day
                t0, t1 = at_et(day, NOWCAST_ANCHOR), at_et(day + timedelta(days=1), NOWCAST_ANCHOR)
            dm = lad.d_mean(t0, t1)
            if dm is not None:
                out.append((ref, v1 - v0, dm))
    return out


def eia_publication(monday: date) -> datetime:
    if monday < EIA_TUESDAY_SWITCH:
        return at_et(monday, time(17, 0))
    return at_et(monday + timedelta(days=1), time(10, 0))


def eia_obs(ladders, energy):
    s = energy["retail_gas_weekly"]
    out = []
    for (d0, p0), (d1, p1) in zip(s, s[1:]):
        pub = eia_publication(d1)
        r = math.log(p1 / p0)
        for ref, lad in ladders.items():
            if not in_ref_month(d1, ref):
                continue
            dm = lad.d_mean(pub, pub + timedelta(hours=24))
            if dm is not None:
                out.append((ref, r, dm))
    return out


def nowcast_brent_alignment(energy) -> list[tuple[str, float, float, float, int]]:
    """Slope of daily nowcast changes on Brent log returns at lags 0..2 days."""
    brent = dict(energy["brent"])
    bdates = sorted(brent)
    ret = {d: math.log(brent[d] / brent[p]) for p, d in zip(bdates, bdates[1:])}
    out = []
    for lag in (0, 1, 2):
        obs = []
        for ref, series in hb.load_nowcasts().items():
            for (d0, v0), (d1, v1) in zip(series, series[1:]):
                day = date.fromisoformat(d1)
                # Only days inside the reference month, when oil still matters.
                if day.strftime("%Y-%m") != ref:
                    continue
                target = day - timedelta(days=lag)
                prior = [d for d in bdates if d <= target]
                if not prior or prior[-1] not in ret:
                    continue
                obs.append((ref, ret[prior[-1]], v1 - v0))
        b, lo, hi, n, k = boot_slope(obs)
        out.append((f"Brent return {lag} business day(s) before nowcast date", b, lo, hi, n))
    return out


def trade_sim(ladders, energy):
    """Pre-specified tradability check on large gasoline days."""
    s = energy["gasoline_nyh"]
    rets = []
    for (d0, p0), (d1, p1), (d2, _) in zip(s, s[1:], s[2:]):
        rets.append((d1, d2, math.log(p1 / p0)))
    inside = [(d, dn, r) for d, dn, r in rets
              if any(in_ref_month(d, ref) for ref in ladders)]
    if not inside:
        return None
    cutoff = sorted(abs(r) for _, _, r in inside)[int(0.8 * len(inside))]
    pnl = []
    for d, dn, r in inside:
        if abs(r) < cutoff:
            continue
        for ref, lad in ladders.items():
            if not in_ref_month(d, ref):
                continue
            t0, t1 = at_et(d, ENERGY_PUBLIC), at_et(dn, ENERGY_PUBLIC)
            if t1 >= lad.close:
                continue
            pick = lad.atm(t0)
            if not pick:
                continue
            tk, bid0, ask0 = pick
            q1 = lad.quote(tk, t1)
            if not q1:
                continue
            bid1, ask1 = q1
            if r > 0:   # buy YES at ask, sell at bid
                v = (bid1 - ask0) - fee(ask0) - fee(bid1)
            else:       # buy NO at 1-bid, sell NO at 1-ask
                v = ((1 - ask1) - (1 - bid0)) - fee(1 - bid0) - fee(1 - ask1)
            # Same trade at mids, to separate signal from spread cost.
            mid0, mid1 = (bid0 + ask0) / 2, (bid1 + ask1) / 2
            g = (mid1 - mid0) if r > 0 else (mid0 - mid1)
            pnl.append((ref, v, g, ask0 - bid0, g - v))
    return cutoff, pnl


# ================================================================= report

SOURCES = [
    ("BLS CPI release 8:30 a.m. ET; Kalshi closes minutes before", "https://kalshi.com/economics/cpi-predictions"),
    ("NYMEX RBOB daily settlement 14:28-14:30 ET", "https://cmegroupclientsite.atlassian.net/wiki/spaces/EPICSANDBOX/pages/457088078/NYMEX+RBOB+Gasoline"),
    ("EIA NYMEX prices are official 2:30 p.m. closes", "https://www.eia.gov/dnav/pet/pet_pri_fut_s1_d.htm"),
    ("EIA Gasoline and Diesel Fuel Update moved to Tuesday ~10 a.m. ET from April 2025", "https://www.eia.gov/petroleum/gasdiesel/notice.php"),
    ("EIA Weekly Petroleum Status Report: Wednesday 10:30 a.m. ET", "https://www.eia.gov/petroleum/supply/weekly/schedule.php"),
    ("Cleveland Fed nowcast inputs (daily Brent, weekly gasoline) and FAQ", "https://www.clevelandfed.org/-/media/project/clevelandfedtenant/clevelandfedsite/indicators-and-data/inflation-nowcasting/nowcasting_faqs.pdf"),
]


def _row(label, res, scale=1.0, unit=""):
    b, lo, hi, n, k = res
    sig = " **(significant)**" if (lo > 0 or hi < 0) else ""
    return f"| {label} | {b * scale:+.3f}{unit} | [{lo * scale:+.3f}, {hi * scale:+.3f}]{sig} | {n} | {k} |"


def run() -> str:
    ladders = load_ladders()
    energy = load_energy()
    L = ["# Energy and nowcast event study: do Kalshi CPI prices lag?\n",
         f"*Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `energy_event_study.py`. "
         f"Releases {min(ladders)} to {max(ladders)}; hourly Kalshi quotes; FRED daily energy.*\n",
         "Response variable: change in the market-implied expected CPI MoM print (percentage points). "
         "Energy slopes are scaled to **pp of implied CPI per +10% energy move**. "
         "CIs bootstrap whole releases.\n"]

    L.append("## Primary tests (pre-specified)\n")
    L.append("| Test | Slope | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    h1 = boot_slope(energy_obs(ladders, energy, "gasoline_nyh", "drift"))
    L.append(_row("H1: gasoline shock -> next-day drift (reference month)", h1, 0.1, " pp"))
    h2 = boot_slope(nowcast_obs(ladders, "drift"))
    L.append(_row("H2: nowcast change -> next-day drift", h2))
    L.append("\nA positive, significant slope would mean the market keeps moving in the shock's "
             "direction after the information is public (a lag). H2 is a fraction: +0.20 would mean "
             "20% of a nowcast move is priced only on the following day.\n")

    L.append("### Robustness: control for the next day's own energy move (added after seeing results)\n")
    L.append("The drift window (3 p.m. day d -> 3 p.m. day d+1) also contains day d+1's energy move. "
             "If energy moves are autocorrelated, H1 could reflect that instead of a lag. "
             "Coefficient on day-d return, controlling for the day-(d+1) return:\n")
    L.append("| Signal | Drift slope, controlled (pp per +10%) | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    for name in ["gasoline_nyh", "wti", "heating_oil"]:
        L.append(_row(name, boot_ols2(energy_obs_controlled(ladders, energy, name)), 0.1, " pp"))
    s_g = energy["gasoline_nyh"]
    r_g = [math.log(b / a) for (_, a), (_, b) in zip(s_g, s_g[1:]) if a > 0 and b > 0]
    ac = statistics.correlation(r_g[:-1], r_g[1:])
    L.append(f"\nDay-to-day autocorrelation of gasoline spot returns (full FRED history): {ac:+.3f}.\n")

    L.append("## Does the market respond at all? (same-window slopes)\n")
    L.append("| Signal | Slope (pp per +10%) | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    for name in ["gasoline_nyh", "brent", "wti", "heating_oil", "natgas"]:
        L.append(_row(f"{name}: same day (reference month)", boot_slope(energy_obs(ladders, energy, name, "contemp")), 0.1, " pp"))
    L.append("")

    L.append("## Lag tests for other energy series (secondary)\n")
    L.append("| Signal | Next-day drift slope (pp per +10%) | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    for name in ["brent", "wti", "heating_oil", "natgas"]:
        L.append(_row(f"{name}", boot_slope(energy_obs(ladders, energy, name, "drift")), 0.1, " pp"))
    L.append("")

    L.append("## Placebo: energy moves after the reference month has ended\n")
    L.append("That month's energy prices are already fixed, so a rational market should not react.\n")
    L.append("| Signal | Same-day slope (pp per +10%) | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    for name in ["gasoline_nyh", "brent"]:
        L.append(_row(f"{name}: same day (after month end)", boot_slope(energy_obs(ladders, energy, name, "contemp", months="after")), 0.1, " pp"))
    L.append("")

    L.append("## Nowcast timing\n")
    L.append("Which day's Brent price shows up in each daily nowcast change (reference-month days only):\n")
    L.append("| Alignment | Slope (nowcast pp per unit log return) | 95% CI | Obs |")
    L.append("|---|---|---|---|")
    for label, b, lo, hi, n in nowcast_brent_alignment(energy):
        L.append(f"| {label} | {b:+.3f} | [{lo:+.3f}, {hi:+.3f}] | {n} |")
    L.append("\nMarket response to nowcast changes by window (slope = fraction of the nowcast change):\n")
    L.append("| Window | Slope | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    for label, w in [("before: 4 p.m. previous day -> 8 a.m. publication day", "pre"),
                     ("publication day: 8 a.m. -> 4 p.m.", "day"),
                     ("after: 4 p.m. -> 4 p.m. next day (H2)", "drift")]:
        L.append(_row(label, boot_slope(nowcast_obs(ladders, w))))
    L.append("")

    L.append("## EIA weekly retail gasoline release\n")
    L.append("| Window | Slope (pp per +10% retail gas) | 95% CI | Obs | Releases |")
    L.append("|---|---|---|---|---|")
    L.append(_row("24 hours after publication", boot_slope(eia_obs(ladders, energy)), 0.1, " pp"))
    L.append("")

    L.append("## Tradability check (pre-specified)\n")
    ts = trade_sim(ladders, energy)
    if ts and ts[1]:
        cutoff, pnl = ts
        net = boot_mean([(r, v) for r, v, *_ in pnl])
        gross = boot_mean([(r, g) for r, _, g, *_ in pnl])
        L.append(f"Top-20% gasoline days in the reference month (|log return| >= {cutoff:.3f}): "
                 f"buy the strike nearest 50% (among strikes with spread <= 0.10) in the shock's "
                 f"direction at 3 p.m., exit next day at 3 p.m. Median entry spread "
                 f"{statistics.median(x[3] for x in pnl):.3f}; average round-trip cost (half-spreads + "
                 f"fees) {statistics.fmean(x[4] for x in pnl):.3f}.\n")
        L.append("*Correction: the first version of this check had no spread filter, so it often "
                 "picked empty books whose mid happens to be 0.5 and overstated costs (~19c vs ~7c).*\n")
        L.append("| Measure | Mean per contract | 95% CI | Trades |")
        L.append("|---|---|---|---|")
        L.append(f"| Move at mid prices (signal only) | {gross[0]:+.4f} | [{gross[1]:+.4f}, {gross[2]:+.4f}] | {len(pnl)} |")
        L.append(f"| Net: buy at ask, sell at bid, fees both legs | {net[0]:+.4f} | [{net[1]:+.4f}, {net[2]:+.4f}] | {len(pnl)} |")
    else:
        L.append("No eligible trades.")
    L.append("")

    L.append("## Notes and limitations\n")
    L.append("- FRED daily spot prices are end-of-day assessments; treating them as public at 3 p.m. ET "
             "is an approximation (Brent and NYMEX settle at 2:30 p.m. ET).")
    L.append("- Hourly candles only exist when something traded or quotes changed; quotes are carried forward.")
    L.append("- The nowcast's time of day is not published; its windows use whole-day anchors.")
    L.append("- Observations within a release are correlated; only release-level bootstrap CIs are reported.")
    L.append("- Secondary tests are exploratory; with this many of them, one may look significant by chance.\n")
    L.append("## Timing sources\n")
    for label, url in SOURCES:
        L.append(f"- [{label}]({url})")

    report = "\n".join(L)
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "energy_event_study.md").write_text(report, encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["fetch", "run"])
    args = ap.parse_args()
    if args.command == "fetch":
        fetch()
    else:
        print(run())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
