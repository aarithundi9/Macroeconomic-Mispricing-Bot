"""Historical backtest of the CPI model against every settled Kalshi KXCPI release.

Two steps:

    python historical_backtest.py fetch    # download Kalshi + FRED data into data/
    python historical_backtest.py run      # score models, write results/

``fetch`` needs network access to api.elections.kalshi.com and
fred.stlouisfed.org (no API keys needed). ``run`` works offline from the CSVs.

What is tested
--------------
For every settled monthly CPI release on Kalshi (series KXCPI, Aug 2021 on),
each "Above X%" contract is priced by several models using only information
available before the release:

* ``hist``          - the bot's original model: normal fit to the last 36
                      seasonally adjusted CPI MoM changes, continuous strike.
* ``hist_rounded``  - same distribution, but accounts for one-decimal
                      settlement: "above 0.2%" needs a printed 0.3, i.e. a true
                      value >= 0.25.
* ``bayes``         - precision-weighted combination of the historical prior
                      and the Cleveland Fed nowcast (only if
                      data/cleveland_nowcast_history.csv is present; see below).
* ``pooled_<m>``    - 50/50 log-odds average of the market price and model m.
                      If pooling beats the market alone, the model carries
                      information the market price does not.

and compared with the **market** (bid/ask mid) at a fixed horizon before
release. Accuracy is scored with Brier score and log loss; uncertainty is
estimated by bootstrapping over *releases* (strikes within one release share a
single outcome, so they are not independent). A trading simulation buys at
the ask / sells at the bid with quarter-Kelly sizing and Kalshi fees.

Known limitations (also written into the report)
------------------------------------------------
* CPI history comes from FRED's current vintage (CPIAUCSL), so it includes
  later revisions and seasonal-factor updates that were not known in real
  time. The effect on a 36-month MoM distribution is small but non-zero.
* Prices are daily candle closes, not intraday snapshots.

Optional nowcast history
------------------------
``data/cleveland_nowcast_history.csv`` with columns ``month,nowcast_mom``
(``month`` as YYYY-MM = the CPI reference month, ``nowcast_mom`` = the Cleveland
Fed CPI MoM nowcast in % as published ~1 day before release). The nowcast's
error SD is estimated on an expanding window of *earlier* months only.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
MARKETS_CSV = DATA_DIR / "kalshi_cpi_markets.csv"
CPI_CSV = DATA_DIR / "cpi_sa_fred.csv"
NOWCAST_CSV = DATA_DIR / "cleveland_nowcast_daily.csv"

KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCSL"

HORIZONS_DAYS = (1, 7)          # price snapshots taken this many days before close
HISTORY_MONTHS = 36             # matches the live bot's BLS window
KELLY_FRACTION = 0.25
MAX_POSITION = 50.0
BANKROLL = 1000.0
FEE_RATE = 0.07
MAX_SPREAD = 0.10               # don't trade contracts with wider quotes
NOWCAST_ERR_MIN = 12
NOWCAST_ERR_DEFAULT = 0.15

MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


# =============================================================== fetching

def _get(path: str, **params) -> dict | None:
    url = KALSHI + path + ("?" + urllib.parse.urlencode(params) if params else "")
    for attempt in range(8):
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                data = json.load(resp)
            time.sleep(0.25)
            return data
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or exc.code >= 500:
                time.sleep(min(2 ** attempt, 30))
                continue
            if exc.code == 404:
                return None
            raise
        except urllib.error.URLError:
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"gave up on {url}")


def _paginate(path: str, key: str, **params) -> list[dict]:
    out, cursor = [], None
    while True:
        p = dict(params)
        if cursor:
            p["cursor"] = cursor
        data = _get(path, **p) or {}
        out.extend(data.get(key, []))
        cursor = data.get("cursor")
        if not cursor or not data.get(key):
            return out


def _ref_month(event_ticker: str) -> str | None:
    """'KXCPI-26AUG' / 'CPI-22JUN' -> '2026-08' / '2022-06'."""
    m = re.search(r"-(\d{2})([A-Z]{3})$", event_ticker)
    if not m or m.group(2) not in MONTHS:
        return None
    return f"20{m.group(1)}-{MONTHS[m.group(2)]:02d}"


def _parse_strike(market: dict) -> tuple[str, float] | None:
    """Return ('greater', X) for 'Above X%' contracts; None otherwise."""
    if market.get("strike_type") == "greater" and market.get("floor_strike") is not None:
        return "greater", float(market["floor_strike"])
    m = re.search(r"-T(-?\d+(?:\.\d+)?)$", market.get("ticker", ""))
    if m and "above" in (market.get("yes_sub_title") or market.get("subtitle") or "").lower():
        return "greater", float(m.group(1))
    return None


def _px(side: dict | None) -> float | None:
    if not side:
        return None
    v = side.get("close_dollars", side.get("close"))
    return None if v in (None, "") else float(v)


def _candles(ticker: str, close: datetime, historical: bool) -> list[dict]:
    start = int((close - timedelta(days=max(HORIZONS_DAYS) + 3)).timestamp())
    end = int(close.timestamp())
    path = (f"/historical/markets/{ticker}/candlesticks" if historical
            else f"/series/KXCPI/markets/{ticker}/candlesticks")
    data = _get(path, start_ts=start, end_ts=end, period_interval=1440)
    if data is None and not historical:
        data = _get(f"/historical/markets/{ticker}/candlesticks",
                    start_ts=start, end_ts=end, period_interval=1440)
    return (data or {}).get("candlesticks", [])


def fetch() -> None:
    DATA_DIR.mkdir(exist_ok=True)

    # --- FRED CPI (seasonally adjusted CPI-U, same as BLS CUSR0000SA0)
    print("FRED: downloading CPIAUCSL ...")
    with urllib.request.urlopen(FRED_CSV_URL, timeout=30) as resp:
        CPI_CSV.write_bytes(resp.read())

    # --- Kalshi events
    print("Kalshi: listing settled KXCPI events ...")
    events = _paginate("/events", "events", series_ticker="KXCPI", status="settled", limit=200)
    print(f"  {len(events)} events")

    rows: list[dict] = []
    for i, ev in enumerate(sorted(events, key=lambda e: e["event_ticker"])):
        et = ev["event_ticker"]
        ref = _ref_month(et)
        if ref is None:
            continue
        markets = _paginate("/markets", "markets", event_ticker=et, limit=200)
        historical = False
        if not markets:
            markets = _paginate("/historical/markets", "markets", event_ticker=et, limit=200)
            historical = True
        print(f"  [{i + 1}/{len(events)}] {et}: {len(markets)} markets"
              f"{' (historical)' if historical else ''}")
        for mk in markets:
            strike = _parse_strike(mk)
            if strike is None or mk.get("result") not in ("yes", "no"):
                continue
            close = datetime.fromisoformat(mk["close_time"].replace("Z", "+00:00"))
            candles = _candles(mk["ticker"], close, historical)
            row = {
                "event_ticker": et, "ref_month": ref, "ticker": mk["ticker"],
                "close_time": mk["close_time"], "strike_type": strike[0],
                "strike": strike[1], "result": mk["result"],
                "expiration_value": mk.get("expiration_value", ""),
            }
            for h in HORIZONS_DAYS:
                cutoff = (close - timedelta(days=h)).timestamp()
                eligible = [c for c in candles if c["end_period_ts"] <= cutoff]
                c = eligible[-1] if eligible else None
                row[f"bid_{h}d"] = _px(c.get("yes_bid")) if c else None
                row[f"ask_{h}d"] = _px(c.get("yes_ask")) if c else None
                vol = (c.get("volume_fp", c.get("volume")) if c else None)
                row[f"vol_{h}d"] = float(vol) if vol not in (None, "") else None
            rows.append(row)

    fields = list(rows[0].keys())
    with MARKETS_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} contracts to {MARKETS_CSV}")


# =============================================================== modelling

N = statistics.NormalDist()


def load_cpi_mom() -> dict[str, float]:
    """Return {YYYY-MM: SA CPI MoM % change}."""
    levels: list[tuple[str, float]] = []
    with CPI_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            date = row.get("observation_date") or row.get("DATE")
            try:
                levels.append((date[:7], float(row["CPIAUCSL"])))
            except (TypeError, ValueError):
                continue
    return {m: (v / pv - 1.0) * 100.0 for (pm, pv), (m, v) in zip(levels, levels[1:])}


def prior_for(ref: str, mom: dict[str, float]) -> tuple[float, float] | None:
    """Mean/SD of the HISTORY_MONTHS MoM changes strictly before ``ref``."""
    hist = [v for m, v in sorted(mom.items()) if m < ref][-HISTORY_MONTHS:]
    if len(hist) < 12:
        return None
    return statistics.fmean(hist), statistics.stdev(hist)


def _printed_value(raw: str) -> float | None:
    """Parse Kalshi's ``expiration_value`` ('0.4', '0.5%', '') to a float."""
    try:
        return float((raw or "").strip().rstrip("%"))
    except ValueError:
        return None


def p_above(mu: float, sd: float, x: float, rounded: bool) -> float:
    threshold = x + 0.05 if rounded else x
    return 1.0 - N.cdf((threshold - mu) / sd)


def pool(p_market: float, p_model: float, w: float = 0.5) -> float:
    def lg(p):
        p = min(max(p, 1e-4), 1 - 1e-4)
        return math.log(p / (1 - p))
    z = (1 - w) * lg(p_market) + w * lg(p_model)
    return 1.0 / (1.0 + math.exp(-z))


def import_nowcasts(src_dir: Path) -> None:
    """Combine Cleveland Fed monthly MoM downloads into one daily CSV.

    Each download (``Month-Over-MonthPercentChange-YYYY-M.csv``) holds the
    daily nowcast history for one reference month. ``Label`` is the nowcast
    date as MM/DD; dates run past the reference month (until BLS releases the
    number), so the year rolls over when the month number drops. Rows where
    the CPI column is blank (after the release) are dropped.
    """
    out: dict[tuple[str, str], dict] = {}
    for path in sorted(src_dir.glob("*.csv")):
        m = re.search(r"-(\d{4})-(\d{1,2})(?: \(\d+\))?\.csv$", path.name)
        if not m:
            print(f"  skipping {path.name} (unrecognised name)")
            continue
        year, month = int(m.group(1)), int(m.group(2))
        ref = f"{year}-{month:02d}"
        prev_month, cur_year = None, year
        with path.open(encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                label = (row.get("Label") or "").strip()
                cpi = (row.get("CPI Inflation") or "").strip()
                if not re.fullmatch(r"\d{2}/\d{2}", label):
                    continue
                mm, dd = int(label[:2]), int(label[3:])
                if prev_month is not None and mm < prev_month:
                    cur_year += 1
                prev_month = mm
                if not cpi:
                    continue
                date = f"{cur_year}-{mm:02d}-{dd:02d}"
                out[(ref, date)] = {
                    "ref_month": ref, "date": date, "cpi": cpi,
                    "core_cpi": (row.get("Core CPI Inflation") or "").strip(),
                    "pce": (row.get("PCE Inflation") or "").strip(),
                    "core_pce": (row.get("Core PCE Inflation") or "").strip(),
                }
    rows = [out[k] for k in sorted(out)]
    with NOWCAST_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["ref_month", "date", "cpi", "core_cpi", "pce", "core_pce"])
        w.writeheader()
        w.writerows(rows)
    refs = sorted({r["ref_month"] for r in rows})
    print(f"Wrote {len(rows)} daily nowcasts for {len(refs)} months "
          f"({refs[0]} to {refs[-1]}) to {NOWCAST_CSV}")


def load_nowcasts() -> dict[str, list[tuple[str, float]]]:
    """{ref_month: [(YYYY-MM-DD, CPI MoM nowcast %), ...]} sorted by date."""
    if not NOWCAST_CSV.exists():
        return {}
    out: dict[str, list[tuple[str, float]]] = defaultdict(list)
    with NOWCAST_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            try:
                out[row["ref_month"]].append((row["date"], float(row["cpi"])))
            except (KeyError, TypeError, ValueError):
                continue
    return {k: sorted(v) for k, v in out.items()}


def nowcast_asof(series: list[tuple[str, float]], close: datetime, horizon: int) -> float | None:
    """Latest nowcast published on a day strictly before the price snapshot
    day (``close - horizon`` days), so nothing published later leaks in."""
    cutoff = (close - timedelta(days=horizon)).date().isoformat()
    vals = [v for d, v in series if d < cutoff]
    return vals[-1] if vals else None


NC_DIAG: dict[str, tuple[float, float, float, float, int]] = {}


@dataclass
class Contract:
    event: str
    ref: str
    ticker: str
    strike: float
    outcome: int
    bid: float
    ask: float
    printed: float | None
    probs: dict[str, float]

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0


def build_contracts(horizon: int) -> tuple[list[Contract], list[str]]:
    mom = load_cpi_mom()
    nowcasts = load_nowcasts()

    # Printed (one-decimal) values per release, for nowcast error estimation.
    printed: dict[str, float] = {}
    raw_rows = list(csv.DictReader(MARKETS_CSV.open(encoding="utf-8")))
    for r in raw_rows:
        v = _printed_value(r["expiration_value"])
        if v is not None:
            printed[r["ref_month"]] = v

    # Close time per release, and the nowcast as of the same horizon, so
    # past nowcast errors are measured exactly the way they'd be used.
    close_by_ref: dict[str, datetime] = {}
    for r in raw_rows:
        close_by_ref.setdefault(
            r["ref_month"], datetime.fromisoformat(r["close_time"].replace("Z", "+00:00")))
    nc_at_h = {ref: nowcast_asof(series, close_by_ref[ref], horizon)
               for ref, series in nowcasts.items() if ref in close_by_ref}

    contracts: list[Contract] = []
    skipped = defaultdict(int)
    for r in raw_rows:
        bid, ask = r[f"bid_{horizon}d"], r[f"ask_{horizon}d"]
        if not bid or not ask:
            skipped["no candle at horizon"] += 1
            continue
        bid, ask = float(bid), float(ask)
        if not (0.0 <= bid < ask <= 1.0) or (bid == 0.0 and ask == 1.0):
            skipped["no two-sided quote"] += 1
            continue
        ref = r["ref_month"]
        prior = prior_for(ref, mom)
        if prior is None:
            skipped["insufficient CPI history"] += 1
            continue
        mu, sd = prior
        x = float(r["strike"])
        probs = {
            "hist": p_above(mu, sd, x, rounded=False),
            "hist_rounded": p_above(mu, sd, x, rounded=True),
        }
        nc = nc_at_h.get(ref)
        if nc is not None:
            # Expanding window: only releases that settled before this one.
            errs = [printed[m] - nc_at_h[m] for m in sorted(nc_at_h)
                    if m < ref and m in printed and nc_at_h[m] is not None]
            if len(errs) >= NOWCAST_ERR_MIN:
                nc_sd = statistics.stdev(errs)
                bias = statistics.fmean(errs)
                center = nc + bias
                probs["nowcast"] = p_above(center, nc_sd, x, rounded=True)
                prec_p, prec_n = 1 / sd ** 2, 1 / nc_sd ** 2
                w = prec_n / (prec_p + prec_n)
                post_mu = w * center + (1 - w) * mu
                post_sd = (1 / (prec_p + prec_n)) ** 0.5
                probs["bayes"] = p_above(post_mu, post_sd, x, rounded=True)
                # Post-hoc ablation (added after seeing results): no bias term.
                probs["nowcast_nobias"] = p_above(nc, nc_sd, x, rounded=True)
                w0 = prec_n / (prec_p + prec_n)
                probs["bayes_nobias"] = p_above(w0 * nc + (1 - w0) * mu, post_sd, x, rounded=True)
                NC_DIAG.setdefault(ref, (nc, nc_sd, bias, w, len(errs)))
        mid = (bid + ask) / 2.0
        for name in list(probs):
            probs[f"pooled_{name}"] = pool(mid, probs[name])
        contracts.append(Contract(
            event=r["event_ticker"], ref=ref, ticker=r["ticker"], strike=x,
            outcome=1 if r["result"] == "yes" else 0, bid=bid, ask=ask,
            printed=printed.get(ref), probs=probs,
        ))
    notes = [f"{k}: {v}" for k, v in skipped.items()]
    return contracts, notes


# =============================================================== scoring

def brier(p: float, y: int) -> float:
    return (p - y) ** 2


def logloss(p: float, y: int) -> float:
    p = min(max(p, 1e-3), 1 - 1e-3)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def by_release(contracts: list[Contract]) -> dict[str, list[Contract]]:
    groups: dict[str, list[Contract]] = defaultdict(list)
    for c in contracts:
        groups[c.event].append(c)
    return groups


def bootstrap_diff(groups: dict[str, list[Contract]], model: str,
                   loss=brier, n_boot: int = 2000, seed: int = 7) -> tuple[float, float, float]:
    """Mean (model - market) loss per contract with a 95% CI, resampling releases."""
    rng = random.Random(seed)
    keys = list(groups)
    per_release = {
        k: (sum(loss(c.probs[model], c.outcome) - loss(c.mid, c.outcome) for c in v), len(v))
        for k, v in groups.items()
    }
    point = sum(s for s, _ in per_release.values()) / sum(n for _, n in per_release.values())
    stats = []
    for _ in range(n_boot):
        sample = [per_release[rng.choice(keys)] for _ in keys]
        stats.append(sum(s for s, _ in sample) / sum(n for _, n in sample))
    stats.sort()
    return point, stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot)]


def calibration(contracts: list[Contract], get_p, bins: int = 10) -> list[tuple[str, int, float, float]]:
    buckets: dict[int, list[tuple[float, int]]] = defaultdict(list)
    for c in contracts:
        p = get_p(c)
        buckets[min(int(p * bins), bins - 1)].append((p, c.outcome))
    out = []
    for b in range(bins):
        items = buckets.get(b, [])
        if items:
            out.append((f"{b / bins:.1f}-{(b + 1) / bins:.1f}", len(items),
                        statistics.fmean(p for p, _ in items),
                        statistics.fmean(y for _, y in items)))
    return out


def fee(contracts: int, price: float) -> float:
    return math.ceil(FEE_RATE * contracts * price * (1 - price) * 100 - 1e-9) / 100


def simulate(contracts: list[Contract], model: str, threshold: float) -> dict:
    """Trade at executable prices: buy YES at the ask, buy NO at 1 - bid."""
    bankroll = BANKROLL
    trades = []
    release_pnl: dict[str, float] = defaultdict(float)
    for c in sorted(contracts, key=lambda c: (c.ref, c.strike)):
        if c.ask - c.bid > MAX_SPREAD:
            continue
        p = c.probs[model]
        yes_edge = p - c.ask
        no_edge = (1 - p) - (1 - c.bid)
        if yes_edge >= threshold:
            side, price, p_win, won = "yes", c.ask, p, c.outcome == 1
        elif no_edge >= threshold:
            side, price, p_win, won = "no", 1 - c.bid, 1 - p, c.outcome == 0
        else:
            continue
        if not 0 < price < 1:
            continue
        f = (p_win - price) / (1 - price) * KELLY_FRACTION
        n = int(min(f * bankroll, MAX_POSITION) / price)
        if n <= 0:
            continue
        pnl = n * ((1 - price) if won else -price) - fee(n, price)
        bankroll += pnl
        release_pnl[c.event] += pnl
        trades.append((c, side, price, n, pnl, won))

    rng = random.Random(11)
    keys = list(release_pnl)
    boots = sorted(sum(release_pnl[rng.choice(keys)] for _ in keys) for _ in range(2000)) if keys else [0.0]
    staked = sum(t[2] * t[3] for t in trades)
    return {
        "trades": len(trades), "releases": len(release_pnl),
        "yes_trades": sum(t[1] == "yes" for t in trades),
        "hit_rate": statistics.fmean(t[5] for t in trades) if trades else 0.0,
        "pnl": bankroll - BANKROLL, "staked": staked,
        "return_on_staked": (bankroll - BANKROLL) / staked if staked else 0.0,
        "pnl_ci": (boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]),
        "fees": sum(fee(t[3], t[2]) for t in trades),
        "trade_list": trades,
    }


def ladder_violations(contracts: list[Contract]) -> tuple[int, int, list[str]]:
    """Count releases where a higher strike's bid exceeds a lower strike's ask.

    P(above higher) can never exceed P(above lower). If bid(higher) > ask(lower)
    you could sell the higher strike and buy the lower one for a riskless gain
    (before fees).
    """
    hits, examples = 0, []
    groups = by_release(contracts)
    for ev, cs in groups.items():
        cs = sorted(cs, key=lambda c: c.strike)
        found = False
        for i, lo in enumerate(cs):
            for hi in cs[i + 1:]:
                if hi.bid > lo.ask + 1e-9:
                    found = True
                    if len(examples) < 5:
                        examples.append(f"{ev}: bid(>{hi.strike}) = {hi.bid:.2f} > "
                                        f"ask(>{lo.strike}) = {lo.ask:.2f}")
        hits += found
    return hits, len(groups), examples


# =============================================================== report

def _accuracy_table(L: list[str], contracts: list[Contract], models: list[str]) -> None:
    groups = by_release(contracts)
    L.append("| Model | Brier | Log loss | Brier vs market (95% CI over releases) |")
    L.append("|---|---|---|---|")
    mb = statistics.fmean(brier(c.mid, c.outcome) for c in contracts)
    ml = statistics.fmean(logloss(c.mid, c.outcome) for c in contracts)
    L.append(f"| market mid | {mb:.4f} | {ml:.4f} | - |")
    for m in models:
        b = statistics.fmean(brier(c.probs[m], c.outcome) for c in contracts)
        ll = statistics.fmean(logloss(c.probs[m], c.outcome) for c in contracts)
        d, lo, hi = bootstrap_diff(groups, m)
        sig = " (significant)" if hi < 0 or lo > 0 else ""
        L.append(f"| {m} | {b:.4f} | {ll:.4f} | {d:+.4f} [{lo:+.4f}, {hi:+.4f}]{sig} |")
    L.append("\nNegative difference = model beats the market. The CI resamples whole releases, "
             "because all strikes in one release share a single outcome.\n")


def _calibration_tables(L: list[str], contracts: list[Contract], models: list[str]) -> None:
    for name, getp in [("market mid", lambda c: c.mid)] + [(m, (lambda mm: lambda c: c.probs[mm])(m)) for m in models]:
        L.append(f"**{name}**\n")
        L.append("| Predicted bin | Contracts | Avg predicted | Realized YES rate |")
        L.append("|---|---|---|---|")
        for b, n, ap, rr in calibration(contracts, getp):
            L.append(f"| {b} | {n} | {ap:.2f} | {rr:.2f} |")
        L.append("")


def _trading_table(L: list[str], contracts: list[Contract], models: list[str]) -> None:
    L.append(f"Buy YES at the ask / NO at 1 - bid when model edge vs that price exceeds the threshold; "
             f"quarter Kelly, ${MAX_POSITION:.0f} cap, ${BANKROLL:.0f} start, Kalshi fees, "
             f"spread <= {MAX_SPREAD:.2f}, one trade per contract.\n")
    L.append("| Model | Threshold | Trades | Releases | YES/NO | Hit rate | PnL | Return on $ staked | PnL 95% CI | Fees |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for m in models:
        for th in (0.05, 0.10):
            s = simulate(contracts, m, th)
            L.append(f"| {m} | {th:.2f} | {s['trades']} | {s['releases']} | "
                     f"{s['yes_trades']}/{s['trades'] - s['yes_trades']} | {s['hit_rate']:.0%} | "
                     f"${s['pnl']:+.2f} | {s['return_on_staked']:+.1%} | "
                     f"[${s['pnl_ci'][0]:+.0f}, ${s['pnl_ci'][1]:+.0f}] | ${s['fees']:.2f} |")
    L.append("")


def run(horizon: int, out_dir: Path) -> str:
    NC_DIAG.clear()
    contracts, notes = build_contracts(horizon)
    groups = by_release(contracts)
    base = ["hist", "hist_rounded"]
    refs = sorted({c.ref for c in contracts})
    nc_contracts = [c for c in contracts if "bayes" in c.probs]
    nc_models = ["hist_rounded", "nowcast", "bayes", "pooled_nowcast", "pooled_bayes",
                 "nowcast_nobias", "bayes_nobias"]

    L: list[str] = []
    L.append(f"# CPI backtest: horizon {horizon} day(s) before release\n")
    L.append(f"*Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by `historical_backtest.py`.*\n")
    L.append(f"- Releases: **{len(groups)}** ({refs[0]} to {refs[-1]})" if refs else "- No data")
    L.append(f"- Contracts scored: **{len(contracts)}** (\"Above X%\" strikes with a two-sided quote)")
    L.append(f"- Skipped: {', '.join(notes) or 'none'}")
    nc_refs = sorted({c.ref for c in nc_contracts})
    L.append(f"- Nowcast models scored on **{len(nc_refs)}** releases"
             + (f" ({nc_refs[0]} to {nc_refs[-1]}), {len(nc_contracts)} contracts" if nc_refs else
                " (no nowcast history with at least {NOWCAST_ERR_MIN} earlier releases)") + "\n")

    L.append("Models: `hist` = normal fit to the last 36 CPI MoM changes; `hist_rounded` = same with "
             "one-decimal settlement; `nowcast` = Cleveland Fed nowcast (as published before the price "
             "snapshot) + historical bias, sigma = its past error SD at this horizon; `bayes` = "
             "precision-weighted combination of `hist` and `nowcast`; `pooled_x` = 50/50 log-odds "
             "average of the market price and model x.\n")

    L.append("## 1. Full sample: history-only models\n")
    _accuracy_table(L, contracts, base + [f"pooled_{m}" for m in base])
    _calibration_tables(L, contracts, base)
    L.append("### Trading simulation\n")
    _trading_table(L, contracts, base)

    if nc_contracts:
        L.append("## 2. Nowcast models (same releases for every row)\n")
        _accuracy_table(L, nc_contracts, nc_models)
        L.append("`*_nobias` rows are a post-hoc ablation added after seeing the results "
                 "(the bias estimated on 2023 had the opposite sign from 2024 on); treat them "
                 "as diagnostics, not as a pre-registered model.\n")
        _calibration_tables(L, nc_contracts, ["nowcast", "bayes"])
        L.append("### Trading simulation\n")
        _trading_table(L, nc_contracts, ["hist_rounded", "nowcast", "bayes"])
        L.append("### Nowcast inputs per release\n")
        L.append("| Release | Nowcast | Printed | Error SD used | Bias used | Weight on nowcast | Past errors |")
        L.append("|---|---|---|---|---|---|---|")
        printed = {c.ref: c.printed for c in nc_contracts}
        for ref in sorted(NC_DIAG):
            if ref not in printed:
                continue
            nc, sd, bias, w, n = NC_DIAG[ref]
            L.append(f"| {ref} | {nc:.3f} | {printed[ref]} | {sd:.3f} | {bias:+.3f} | {w:.2f} | {n} |")
        L.append("")

    hits, total, ex = ladder_violations(contracts)
    L.append("## Ladder consistency\n")
    L.append(f"Releases where a higher strike's bid exceeded a lower strike's ask "
             f"(a no-arbitrage violation before fees): **{hits} of {total}**.\n")
    for e in ex:
        L.append(f"- {e}")
    L.append("")

    L.append("## Limitations\n")
    L.append("- CPI history is FRED's current vintage (revised data and seasonal factors), not real-time vintages.")
    L.append("- Prices are daily candle closes; intraday moves around nowcast updates are not captured.")
    L.append("- About one release per month, so the effective sample is small; read the CIs, not the point estimates.")
    L.append("- The 36-month window, 12-release error warm-up and thresholds were not tuned on this data.\n")

    out_dir.mkdir(exist_ok=True)
    all_models = base + ["nowcast", "bayes"]
    with (out_dir / f"cpi_backtest_contracts_{horizon}d.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["event", "ref_month", "ticker", "strike", "outcome", "bid", "ask", "mid", "printed"] + all_models)
        for c in contracts:
            w.writerow([c.event, c.ref, c.ticker, c.strike, c.outcome, c.bid, c.ask, round(c.mid, 4),
                        c.printed] + [round(c.probs[m], 4) if m in c.probs else "" for m in all_models])
    report = "\n".join(L)
    (out_dir / f"cpi_backtest_{horizon}d.md").write_text(report, encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["fetch", "import-nowcasts", "run"])
    ap.add_argument("path", nargs="?", help="folder of Cleveland Fed CSVs (import-nowcasts)")
    args = ap.parse_args()
    if args.command == "fetch":
        fetch()
    elif args.command == "import-nowcasts":
        if not args.path:
            ap.error("import-nowcasts needs the folder of downloaded CSVs")
        import_nowcasts(Path(args.path))
    else:
        for h in HORIZONS_DAYS:
            print(run(h, RESULTS_DIR))
            print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
