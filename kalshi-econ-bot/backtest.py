"""Backtesting harness: replay snapshots against settled market outcomes.

Usage:
    python backtest.py [--snapshots PATH] [--edge-threshold 0.10]

Loads recorded market snapshots, queries Kalshi API for settled outcomes,
simulates Kelly-sized trades, and computes performance metrics.
"""

from __future__ import annotations

import argparse
import csv
import math
import statistics
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import config
from kalshi_client import KalshiClient
from logger import get_logger

log = get_logger(__name__)


@dataclass
class Snapshot:
    """A market snapshot from daily collection."""

    timestamp: str
    market_ticker: str
    market_price: float
    our_probability: float
    edge: float
    action: str
    category: str


@dataclass
class Trade:
    """A simulated trade from backtest."""

    ticker: str
    entry_price: float
    our_probability: float
    edge_at_entry: float
    contracts: int  # Kelly-sized
    exit_price: float | None
    pnl: float | None


def _side_terms(snap: "Snapshot") -> tuple[float, float]:
    """Return ``(side_price, p_win)`` for the side the snapshot buys.

    Snapshots store the YES price and our P(YES). Buying NO costs
    ``1 - yes_price`` and wins with probability ``1 - P(YES)``.
    """
    if snap.action == "buy_yes":
        return snap.market_price, snap.our_probability
    return 1.0 - snap.market_price, 1.0 - snap.our_probability


def _kelly_contracts(
    bankroll: float,
    p_win: float,
    side_price: float,
    max_per_trade: float = config.MAX_POSITION_SIZE,
) -> int:
    """Return fractional-Kelly contract count for buying one side.

    For a binary contract bought at ``side_price`` that pays $1, net odds are
    ``b = (1 - price) / price`` and full Kelly is ``f = (p*b - (1-p)) / b``,
    which simplifies to ``(p - price) / (1 - price)``. We scale by
    ``config.KELLY_FRACTION`` and cap the dollar size.
    """
    if not (0.0 < side_price < 1.0):
        return 0
    kelly_frac = (p_win - side_price) / (1.0 - side_price)
    if kelly_frac <= 0:
        return 0
    position_size = min(kelly_frac * config.KELLY_FRACTION * bankroll, max_per_trade)
    return max(0, int(position_size / side_price))


def kalshi_fee(contracts: int, price: float, rate: float = config.KALSHI_FEE_RATE) -> float:
    """Kalshi trading fee: ``rate * C * P * (1 - P)``, rounded up to the cent."""
    if contracts <= 0 or rate <= 0:
        return 0.0
    return math.ceil(rate * contracts * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def load_snapshots(path: Path) -> list[Snapshot]:
    """Load market snapshots from CSV."""
    snapshots = []
    if not path.exists():
        log.warning("Snapshots file not found: %s", path)
        return snapshots

    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            snapshots.append(Snapshot(
                timestamp=row["timestamp"],
                market_ticker=row["market_ticker"],
                market_price=float(row["market_price"]),
                our_probability=float(row["our_probability"]),
                edge=float(row["edge"]),
                action=row["action"],
                category=row["category"],
            ))
    log.info("Loaded %d market snapshots", len(snapshots))
    return snapshots


_SETTLED_STATUSES = ("settled", "finalized", "determined", "closed", "resolved")


def fetch_settled_outcomes(
    kalshi: KalshiClient,
    tickers: set[str],
) -> dict[str, dict[str, Any]]:
    """Fetch settled markets from Kalshi API, keyed by ticker.

    ``GET /markets/{ticker}`` wraps the payload as ``{"market": {...}}``.
    """
    outcomes = {}
    for ticker in tickers:
        try:
            resp = kalshi.get_market(ticker)
            market = resp.get("market", resp)
            status = (market.get("status") or "").lower()
            if status in _SETTLED_STATUSES and extract_settlement_price(market) is not None:
                outcomes[ticker] = market
            else:
                log.debug("Market %s not yet settled (status=%s)", ticker, status)
        except Exception as exc:
            log.warning("Failed to fetch %s: %s", ticker, exc)
    log.info("Fetched outcomes for %d settled markets", len(outcomes))
    return outcomes


def extract_settlement_price(market: dict[str, Any]) -> float | None:
    """Return 1.0 if the market settled YES, 0.0 if NO, else ``None``.

    Kalshi reports the winning side in the ``result`` field.
    """
    result = (market.get("result") or "").lower()
    if result == "yes":
        return 1.0
    if result == "no":
        return 0.0
    return None


def backtest(
    snapshots: list[Snapshot],
    outcomes: dict[str, dict[str, Any]],
    edge_threshold: float = config.EDGE_THRESHOLD,
    initial_bankroll: float = config.STARTING_BANKROLL,
    include_fees: bool = True,
) -> dict[str, Any]:
    """Simulate trades from snapshots against outcomes.

    Returns metrics: pnl, hit_rate, sharpe, max_drawdown, num_trades.
    """
    trades: list[Trade] = []
    bankroll = initial_bankroll
    cumulative_pnl = 0.0
    total_fees = 0.0
    trade_pnls: list[float] = []
    running_balance = [initial_bankroll]

    # The bot logs a snapshot of every flagged market on every loop, so the
    # same contract appears many times. Trading each snapshot would count one
    # bet as many independent ones. Take only the first qualifying snapshot
    # per contract, processed in time order.
    seen: set[str] = set()
    for snap in sorted(snapshots, key=lambda s: s.timestamp):
        if snap.market_ticker in seen:
            continue
        if snap.edge < edge_threshold:
            continue
        if snap.market_ticker not in outcomes:
            continue
        settlement_price = extract_settlement_price(outcomes[snap.market_ticker])
        if settlement_price is None:
            continue

        side_price, p_win = _side_terms(snap)
        contracts = _kelly_contracts(bankroll, p_win, side_price)
        if contracts <= 0:
            continue
        seen.add(snap.market_ticker)

        settled_yes = settlement_price == 1.0
        won = settled_yes if snap.action == "buy_yes" else not settled_yes
        gross = contracts * ((1.0 - side_price) if won else -side_price)
        fee = kalshi_fee(contracts, side_price) if include_fees else 0.0
        pnl = gross - fee

        bankroll += pnl
        cumulative_pnl += pnl
        total_fees += fee
        trade_pnls.append(pnl)
        running_balance.append(bankroll)

        trades.append(Trade(
            ticker=snap.market_ticker,
            entry_price=side_price,
            our_probability=snap.our_probability,
            edge_at_entry=snap.edge,
            contracts=contracts,
            exit_price=1.0 if won else 0.0,
            pnl=pnl,
        ))

    # Compute metrics
    num_winning = sum(1 for t in trades if t.pnl is not None and t.pnl > 0)
    hit_rate = num_winning / len(trades) if trades else 0.0

    # Per-trade Sharpe (mean / stdev of trade PnL). Not annualized: trades
    # are irregular and clustered around release dates, so sqrt(250) scaling
    # would be meaningless.
    sharpe = 0.0
    if len(trade_pnls) > 1:
        stdev_pnl = statistics.stdev(trade_pnls)
        if stdev_pnl > 0:
            sharpe = statistics.fmean(trade_pnls) / stdev_pnl

    max_drawdown = 0.0
    if running_balance:
        peak = running_balance[0]
        for balance in running_balance[1:]:
            if balance < peak:
                drawdown = (peak - balance) / peak
                max_drawdown = max(max_drawdown, drawdown)

    return {
        "num_trades": len(trades),
        "num_winning": num_winning,
        "hit_rate": hit_rate,
        "cumulative_pnl": cumulative_pnl,
        "total_fees": total_fees,
        "final_bankroll": bankroll,
        "roi": (bankroll - initial_bankroll) / initial_bankroll,
        "sharpe_ratio": sharpe,  # per trade, not annualized
        "max_drawdown": max_drawdown,
        "trades": trades,
    }


def main() -> int:
    """Run backtesting."""
    parser = argparse.ArgumentParser(description="Backtest strategy against Kalshi markets.")
    parser.add_argument(
        "--snapshots",
        type=Path,
        default=config.PROJECT_ROOT / "market_snapshots.csv",
        help="Path to market snapshots CSV",
    )
    parser.add_argument(
        "--edge-threshold",
        type=float,
        default=config.EDGE_THRESHOLD,
        help="Minimum edge to trade",
    )
    parser.add_argument(
        "--initial-bankroll",
        type=float,
        default=config.STARTING_BANKROLL,
        help="Starting cash",
    )
    parser.add_argument(
        "--no-fees",
        action="store_true",
        help="Ignore Kalshi trading fees",
    )
    args = parser.parse_args()

    print("\n=== BACKTEST ===\n")
    print(f"Edge threshold: {args.edge_threshold:.2f}")
    print(f"Initial bankroll: ${args.initial_bankroll:.2f}")
    print(f"Snapshots: {args.snapshots}")
    print()

    # Load snapshots
    snapshots = load_snapshots(args.snapshots)
    if not snapshots:
        print("ERROR: No snapshots loaded. Run the bot first to collect data.")
        return 1

    # Fetch settled outcomes from Kalshi
    kalshi = KalshiClient()
    tickers = {s.market_ticker for s in snapshots}
    outcomes = fetch_settled_outcomes(kalshi, tickers)

    if not outcomes:
        print("ERROR: No settled market outcomes found. Markets may not be settled yet.")
        return 1

    # Run backtest
    results = backtest(
        snapshots,
        outcomes,
        edge_threshold=args.edge_threshold,
        initial_bankroll=args.initial_bankroll,
        include_fees=not args.no_fees,
    )

    # Print results
    print("=== RESULTS ===\n")
    print(f"Trades simulated:         {results['num_trades']}")
    print(f"Winning trades:           {results['num_winning']} ({results['hit_rate']:.1%})")
    print(f"Cumulative PnL:           ${results['cumulative_pnl']:.2f}")
    print(f"Final bankroll:           ${results['final_bankroll']:.2f}")
    print(f"ROI:                      {results['roi']:.2%}")
    print(f"Fees paid:                ${results['total_fees']:.2f}")
    print(f"Sharpe (per trade):       {results['sharpe_ratio']:.2f}")
    print(f"Max drawdown:             {results['max_drawdown']:.2%}")
    print()

    if results["trades"]:
        print("Top 5 trades:")
        for trade in sorted(
            results["trades"], key=lambda t: t.pnl or 0.0, reverse=True
        )[:5]:
            print(
                f"  {trade.ticker:12s} | "
                f"entry=${trade.entry_price:.3f} | "
                f"{trade.contracts:3d}x | "
                f"PnL=${trade.pnl:.2f}"
            )

    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
