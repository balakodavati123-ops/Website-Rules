"""NSE index-option rules for NIFTY expiry days (checked Dec 2026) and the desk's expiry-day playbook, measured in quant/run_0dte.py.

Rules:
  - NIFTY is NSE's only weekly index option. It expires on Tuesday (since 1 Sep 2025; Thursday before). When that Tuesday is a trading
    holiday, it expires on the previous trading day (e.g. Mon 19 Oct 2026 for Dussehra, Mon 23 Nov 2026 for Guru Nanak Jayanti).
  - The monthly contract is the month's last expiry (last Tuesday, shifted the same way).
  - Contracts expiring today trade until 15:30 and settle in cash at NIFTY's closing price (NSE averages the last 30 minutes).
  - Lot 65. Option premium is paid in full upfront.
  - Every SHORT option expiring today carries an extra 2% extreme-loss margin (ELM) on its notional, and calendar spreads lose their
    margin benefit on expiry day, so a credit trade needs far more margin than its maximum loss on that day.
  - STT: 0.1% on option sales; 0.125% of intrinsic value on a bought option that expires in the money (sell it before 15:30 instead).
Nothing here places an order.
"""
from __future__ import annotations

from datetime import date, timedelta

LOT = 65
TUESDAY_FROM = date(2025, 9, 1)
EXTRA_ELM = 0.02
LAST_ENTRY = "14:30"                     # after this the desk opens nothing that expires today


def _weekday(d: date) -> int:
    return 1 if d >= TUESDAY_FROM else 3                  # Tuesday, or Thursday before the Sep 2025 switch


def _trading(d: date, holidays: set) -> bool:
    return d.weekday() < 5 and d not in holidays


def _shift_back(d: date, holidays: set) -> date:
    while not _trading(d, holidays):
        d -= timedelta(days=1)
    return d


def weekly_expiry(d: date, holidays: set | None = None) -> date:
    """The NIFTY weekly expiry on or after trading day d."""
    hol = holidays or set()
    w = _weekday(d)
    t = d + timedelta(days=(w - d.weekday()) % 7)
    e = _shift_back(t, hol)
    if e < d:                                                # this week's expiry already passed (it was shifted before d)
        e = _shift_back(t + timedelta(days=7), hol)
    return e


def monthly_expiry(year: int, month: int, holidays: set | None = None) -> date:
    first_next = date(year + (month == 12), month % 12 + 1, 1)
    d = first_next - timedelta(days=1)
    w = _weekday(d)
    while d.weekday() != w:
        d -= timedelta(days=1)
    return _shift_back(d, holidays or set())


def is_expiry_day(d: date, holidays: set | None = None) -> bool:
    return _trading(d, holidays or set()) and weekly_expiry(d, holidays) == d


def is_monthly_expiry(d: date, holidays: set | None = None) -> bool:
    return is_expiry_day(d, holidays) and monthly_expiry(d.year, d.month, holidays) == d


def extra_elm_rs(spot: float, short_lots: int, lot: int = LOT) -> int:
    """The extra 2% ELM a short option expiring today adds, per the lots sold (before SPAN and the base ELM)."""
    return round(EXTRA_ELM * spot * lot * short_lots)


def day_card(d: date, spot: float | None, research: dict | None, holidays: set | None = None, chain_expiry: str | None = None) -> dict:
    """What the desk shows on an expiry day: the rules in force today and the measured playbook (quant/results/zero_dte.json).
    chain_expiry (the live option chain's nearest expiry) wins over the calendar, which does not know every exchange holiday."""
    nxt = date.fromisoformat(chain_expiry) if chain_expiry else weekly_expiry(d, holidays)
    exp = nxt == d
    monthly = exp and 0 <= (monthly_expiry(nxt.year, nxt.month) - nxt).days < 7          # the month's last expiry (holiday-shifted ones included)
    out = {"expiry_today": exp, "monthly": monthly, "next_expiry": str(nxt),
           "last_entry": LAST_ENTRY, "rules": [
               "Contracts expiring today stop at 15:30 and settle at NIFTY's closing price (average of the last 30 minutes).",
               "Every option sold today needs an extra 2% margin" + (f" (about Rs {extra_elm_rs(spot, 1):,} a lot now)" if spot else "") + "; calendar spreads get no margin relief today.",
               "Premium is paid in full; a bought option left in the money pays 0.125% STT on its value - sell it before 15:30.",
               "Desk: one trade at most today, nothing new after " + LAST_ENTRY + ", no bets on options 150+ points from the money after 12:30."]}
    pb = (research or {}).get("playbook")
    if pb:
        out["playbook"] = pb
    return out
