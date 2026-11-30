"""Sanity tests for the probability model and backtest accounting.

Run with:  python -m pytest test_model.py   (or just: python test_model.py)
"""

from __future__ import annotations

import math

from backtest import Snapshot, _kelly_contracts, _side_terms, backtest, kalshi_fee
from strategy import Strike, bayesian_normal_update, strike_probability


# ------------------------------------------------------------ bayesian update

def test_equal_precision_gives_equal_weights():
    mu, sd, w = bayesian_normal_update(0.2, 0.1, 0.4, 0.1)
    assert math.isclose(w, 0.5)
    assert math.isclose(mu, 0.3)
    assert math.isclose(sd, 0.1 / math.sqrt(2))


def test_more_accurate_source_gets_more_weight():
    # Nowcast error SD (0.05) is half the historical SD (0.10) -> 4x precision.
    mu, sd, w = bayesian_normal_update(0.2, 0.10, 0.4, 0.05)
    assert math.isclose(w, 0.8)
    assert math.isclose(mu, 0.36)
    assert sd < 0.05  # posterior narrower than either input


# --------------------------------------------------------- strike probability

def test_override_sigma_tightens_tails():
    history = [0.1, 0.2, 0.3, 0.4, 0.5, 0.2, 0.3, 0.4]
    tail = Strike(type="greater", floor=0.6, cap=None)
    wide = strike_probability(history, tail, mu_override=0.3)
    tight = strike_probability(history, tail, mu_override=0.3, sigma_override=0.08)
    assert wide is not None and tight is not None
    assert tight[0] < wide[0]


# ------------------------------------------------------------------ backtest

def _snap(ticker, action, yes_price, p_yes, ts="2026-01-01T00:00:00+00:00"):
    return Snapshot(timestamp=ts, market_ticker=ticker, market_price=yes_price,
                    our_probability=p_yes, edge=abs(p_yes - yes_price),
                    action=action, category="cpi")


def test_buy_no_is_sized():
    # Market says 70% YES, we say 40% -> buy NO at 0.30 with 60% win prob.
    side_price, p_win = _side_terms(_snap("T", "buy_no", 0.70, 0.40))
    assert math.isclose(side_price, 0.30) and math.isclose(p_win, 0.60)
    assert _kelly_contracts(1000.0, p_win, side_price) > 0


def test_no_trade_pnl_and_dedup():
    snaps = [
        _snap("T", "buy_no", 0.70, 0.40, ts="2026-01-01T00:00:00+00:00"),
        _snap("T", "buy_no", 0.70, 0.40, ts="2026-01-01T00:05:00+00:00"),
    ]
    outcomes = {"T": {"status": "finalized", "result": "no"}}
    res = backtest(snaps, outcomes, edge_threshold=0.10, include_fees=False)
    assert res["num_trades"] == 1  # duplicate snapshot ignored
    t = res["trades"][0]
    assert math.isclose(t.pnl, t.contracts * (1.0 - 0.30))


def test_fee_rounds_up_to_cent():
    # 0.07 * 10 * 0.5 * 0.5 = 0.175 -> $0.18
    assert math.isclose(kalshi_fee(10, 0.5), 0.18)


# ------------------------------------------------------------ event study

def test_ladder_implied_mean_change():
    from datetime import datetime, timedelta, timezone
    from energy_event_study import Ladder

    t0 = datetime(2026, 1, 5, tzinfo=timezone.utc)
    t1 = t0 + timedelta(hours=5)
    lad = Ladder("2025-12", t0 + timedelta(days=10),
                 {"A": 0.1, "B": 0.2, "C": 0.3, "D": 0.4})
    # Every strike's probability rises by 10 points -> implied mean +0.04
    # (4 strikes x 0.1 gap x 0.10).
    for tk, p in {"A": 0.8, "B": 0.6, "C": 0.3, "D": 0.1}.items():
        lad.add(tk, int(t0.timestamp()), p - 0.01, p + 0.01)
        lad.add(tk, int(t1.timestamp()), p + 0.09, p + 0.11)
    assert math.isclose(lad.d_mean(t0, t1), 0.04, abs_tol=1e-9)
    # No change measured once the market has closed.
    assert lad.d_mean(t0, t0 + timedelta(days=11)) is None


if __name__ == "__main__":
    import sys
    failures = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except AssertionError as exc:
                failures += 1
                print(f"FAIL {name}: {exc}")
    sys.exit(1 if failures else 0)
