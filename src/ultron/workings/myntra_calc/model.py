"""The calculator's math in Python: the same steps as the workbook's formulas (workbook.py), used to write the cells'
values and to check them against the portal's own settlement of every live style.

Words (the owner's tool, PRICING/MYNTRA CAL V2):
  List Price   what the customer sees on the portal (the portal's selling price)
  GT           forward logistics fee of the style's level, by List Price
  Sell Price   List Price - GT; the commission and fixed fee slabs go by it
  settlement   Sell Price - (commission + collection fee + fixed fee) x GST: the portal's gross settlement
  payout       settlement less royalty, seller marketing, the return cost and TDS / TCS: what TP is compared with

Which rates a style gets at a price:
  1. its TP event's own commission and fee, while the settlement on them is within the event's TP settlement
  2. the rate card less the fixed fee incentive, while the List Price is within the style's anchor (x 1 + tolerance);
     a style without an anchor, or whose anchor the portal does not enforce yet, gets the incentive at any price
  3. the plain rate card
The collection fee (0-2 %, per style) is charged with 2 and 3, not with a TP event.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

GST = 1.18
TDS_TCS = 0.006
FAR = 1e99
Steps = list[tuple[float, float]]           # [(from this price, value)]


def at(steps: Steps, x: float) -> float:
    """Value of a step function at x (0 when it has none)."""
    value = steps[0][1] if steps else 0.0
    for start, v in steps:
        if x >= start:
            value = v
    return value


@dataclass
class Card:
    """One Brand-Category-Gender-Level's charges."""
    brand: str
    category: str
    gender: str
    level: int
    commission: Steps                       # fraction, without GST
    fee: Steps                              # Rs, without GST
    incentive: Steps                        # Rs off the fee, without GST
    gt: Steps                               # Rs by List Price
    royalty: float = 0.0
    marketing: float = 0.0
    return_fee: tuple[float, float, float] = (0.0, 0.0, 0.0)      # local, zonal, national
    level_name: str = ""
    terms: dict = field(default_factory=dict)        # name -> (start, end) dates
    marketing_basis: str = ""
    styles: int = 0
    note: str = ""

    @property
    def key(self) -> str:
        return f"{self.brand}-{self.category}-{self.gender}"


@dataclass
class Event:
    """A TP (Transfer Price) window of a style; commission a fraction and fee Rs, both with GST as the portal gives them."""
    style: int
    settlement: float
    start: datetime
    end: datetime
    cohort: str
    opted: bool
    commission: float
    fee: float


@dataclass
class Anchor:
    """A style's incentive recommendation."""
    style: int
    settlement: float
    tolerance: float                        # %
    opted: bool
    updated: str
    price: float | None = None
    max_lp: float | None = None
    max_sell: float | None = None
    enforced: bool = True                   # False: the portal gives the incentive above Max List Price today
    cap: str = "Yes"                        # Cap in force: Yes / Yes (portal): lowered to the live quote / No (portal)


@dataclass
class Grid:
    """The slabs every Brand-Category of the workbook shares: column j holds the prices below ends[j]."""
    slabs: list[float]
    bands: list[float]

    @classmethod
    def of(cls, cards: list[Card]) -> "Grid":
        slabs = sorted({x for c in cards for s in (c.commission, c.fee, c.incentive) for x, _ in s if x > 0})
        bands = sorted({x for c in cards for x, _ in c.gt if x > 0})
        return cls([*slabs, FAR], [*bands, FAR])

    @staticmethod
    def column(ends: list[float], x: float) -> int:
        return next(i for i, end in enumerate(ends) if x < end)

    @staticmethod
    def start(ends: list[float], i: int) -> float:
        return ends[i - 1] if i else 0.0

    @staticmethod
    def label(ends: list[float], i: int) -> str:
        return f"{ends[i]:g}" if ends[i] < FAR else f"{ends[i - 1]:g}+" if i else "0+"


@dataclass
class Style:
    """What the workbook knows of one style when pricing it."""
    card: Card
    anchor: Anchor | None = None
    event: Event | None = None
    collection: float = 0.0                 # fraction of the Sell Price, without GST


def event_on(events: list[Event], day: date) -> Event | None:
    """The TP event the portal uses that day: the latest-starting one, and of its cohorts the highest TP settlement."""
    running = [e for e in events if e.start.date() <= day <= e.end.date()]
    return max(running, key=lambda e: (e.start, e.settlement), default=None)


def sell_price(card: Card, lp: float) -> float:
    return lp - at(card.gt, lp)


def list_price(card: Card, grid: Grid, sell: float) -> float:
    """The lowest List Price that leaves this Sell Price after GT."""
    for i, end in enumerate(grid.bands):
        low = grid.start(grid.bands, i)
        lp = max(sell + at(card.gt, low), low)
        if lp < end:
            return lp
    raise AssertionError("the last GT band has no end")


def rates(style: Style, lp: float) -> tuple[str, float, float, float]:
    """(TP / INCENTIVE / STANDARD, commission, fixed fee, collection fee) at a List Price, all without GST."""
    card, e = style.card, style.event
    sell = sell_price(card, lp)
    if e and sell * (1 - e.commission) - e.fee <= e.settlement + 1e-9:
        return "TP", e.commission / GST, e.fee / GST, 0.0
    off = at(card.incentive, sell) if within_anchor(style, lp) else 0.0
    return "INCENTIVE" if off else "STANDARD", at(card.commission, sell), at(card.fee, sell) - off, style.collection


def capped(style: Style) -> Anchor | None:
    """The style's anchor when it caps the incentive. An anchor the portal does not enforce yet (8 Dec 2026: MAIN's
    anchors re-issued that night, its live quotes still had the incentive above Max List Price) caps nothing."""
    a = style.anchor
    return a if a is not None and a.enforced and a.max_lp is not None else None


def within_anchor(style: Style, lp: float) -> bool:
    a = capped(style)
    return a is None or lp <= a.max_lp


def settlement(style: Style, lp: float) -> float:
    _, c, f, k = rates(style, lp)
    sell = sell_price(style.card, lp)
    return sell - (sell * (c + k) + f) * GST


def set_anchor(style: Style, grid: Grid) -> None:
    """Anchor price = the lowest List Price whose settlement with the incentive reaches the anchor's settlement."""
    a, card = style.anchor, style.card
    if a is None:
        return
    best = None
    for i, end in enumerate(grid.slabs):
        low = grid.start(grid.slabs, i)
        c, f = at(card.commission, low) + style.collection, at(card.fee, low) - at(card.incentive, low)
        sell = max((a.settlement + f * GST) / (1 - c * GST), low)
        if sell < end:
            best = list_price(card, grid, sell)
            break
    a.price = round(best, 2) if best else None
    a.max_lp = round(best * (1 + a.tolerance / 100), 2) if best else None
    a.max_sell = round(a.max_lp - at(card.gt, a.max_lp), 2) if a.max_lp else None


@dataclass
class Priced:
    """A TP TO SP row's computed cells."""
    fees: list[float]
    commissions: list[float]
    sells: list[float]
    return_charges: float
    tp_sell: float | None
    sp: float
    lp: float
    line: "Line"


@dataclass
class Line:
    """The charges at a List Price, as both pricing sheets show them."""
    gt: float
    sell: float
    slot: int
    kind: str
    comm_pct: float
    comm: float
    collection: float
    royalty: float
    marketing: float
    fee: float
    reverse: float
    gst: float
    tds: float
    payout: float
    settlement: float


def line_at(style: Style, grid: Grid, lp: float, returns: float) -> Line:
    card = style.card
    sell = sell_price(card, lp)
    kind, c, f, k = rates(style, lp)
    comm, coll, roy, mkt = sell * c, sell * k, sell * card.royalty, sell * card.marketing
    reverse = (card.return_fee[2] + f) * returns / (1 - returns)
    gst = (comm + coll + roy + mkt + f + reverse) * (GST - 1)
    tds = sell * TDS_TCS
    return Line(lp - sell, sell, grid.column(grid.slabs, sell) + 1, kind, c, comm, coll, roy, mkt, f, reverse, gst, tds,
                sell - comm - coll - roy - mkt - f - reverse - gst - tds, sell - (comm + coll + f) * GST)


def price_for(style: Style, grid: Grid, tp: float, returns: float) -> Priced:
    """The lowest Sell Price / List Price whose payout is the TP."""
    card, e, a = style.card, style.event, style.anchor
    back = card.return_fee[2] * returns / (1 - returns) * GST
    others = (card.royalty + card.marketing) * GST + TDS_TCS
    max_sell = a.max_sell if capped(style) else None

    def solve(c: float, f: float) -> float:              # c and f with GST
        return (tp + f / (1 - returns) + back) / (1 - c - others)

    tp_sell = None
    if e:
        s = solve(e.commission, e.fee)
        if s * (1 - e.commission) - e.fee <= e.settlement:
            tp_sell = s
    fees, comms, sells = [], [], []
    for i in range(len(grid.slabs)):
        low = grid.start(grid.slabs, i)
        c = (at(card.commission, low) + style.collection) * GST
        std, net = at(card.fee, low) * GST, (at(card.fee, low) - at(card.incentive, low)) * GST
        f = net if max_sell is None or solve(c, net) <= max_sell else std
        fees.append(f)
        comms.append(c)
        sells.append(solve(c, f))
    if tp_sell is not None:
        sp = tp_sell
    else:
        i = next(i for i, s in enumerate(sells) if s < grid.slabs[i])
        sp = max(sells[i], grid.start(grid.slabs, i))
    lp = list_price(card, grid, sp)
    return Priced(fees, comms, sells, back, tp_sell, sp, lp, line_at(style, grid, lp, returns))


# ---- the return fee of the logistics rate card PDF

ROW = re.compile(r"(Any Other Level|Level\s+(\d+)(?:\s*[-–]\s*(\d+))?)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)"
                 r"(?:\s+(?:Same as Level\s+(\d+)|Old Level\s+(\d+)|(\d+)(?=\s*$)))?", re.M)


@dataclass
class ReturnFees:
    """[(first level, last level, its row's name, (local, zonal, national))], and the fee of any other level."""
    rows: list[tuple[int, int, str, tuple[float, float, float]]]
    other: tuple[float, float, float]

    @classmethod
    def read(cls, text: str) -> "ReturnFees":
        """The "Reverse Logistics" table, up to the next table (air shipping)."""
        start = re.search(r"Reverse Logistics(?: Charges)?\s+Levels?\b", text, re.I)
        part = text[start.start():] if start else ""
        end = re.search(r"Air\s*shipping", part, re.I)
        part = part[:end.start()] if end else ""
        rows, other = [], None
        for m in ROW.finditer(part.replace("\r", "")):
            fee = tuple(float(m[i].replace(",", "")) for i in (4, 5, 6))
            if m[2] is None:
                other = fee
            else:
                rows.append((int(m[2]), int(m[3] or m[2]), f"Level {m[7] or m[8] or m[9] or m[2]}", fee))
        named = {lo for lo, hi, _, _ in rows if lo == hi}
        if other is None or not {1, 2, 3, 4, 5} <= named:
            raise RuntimeError("the return fee table of the logistics rate card could not be read")
        return cls(rows, other)

    def of(self, level: int) -> tuple[str, tuple[float, float, float]]:
        return next(((name, fee) for lo, hi, name, fee in self.rows if lo <= level <= hi), ("Any Other Level", self.other))

    def table(self) -> list[tuple[str, tuple[float, float, float]]]:
        return [*dict((name, fee) for lo, hi, name, fee in self.rows if lo == hi).items(), ("Any Other Level", self.other)]
