"""One account's calculator workbook, in the layout of the owner's Myntra calculator (PRICING/MYNTRA CAL V2): Summary,
TP TO SP (Table5), SP TO TP (Table4), Parameter, Parameter1, Parameter Incentive, Style Anchor, GT Report, _Calc_Config.

Every price is an Excel formula on the parameter sheets, so a TP, return % or List Price typed in recalculates. The cell
values written with the formulas are model.py's, so the file is right before anything opens it in Excel.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as col

from . import model as M
from .model import FAR, GST, Anchor, Card, Event, Grid, Style

BLUE = "#1F4E78"
NA = "NA"                               # no COST in the cost sheet (owner, 8 Dec 2026): shown as NA, never blank or 0
TYPED = ("Recommended TP", "REMARK", "999 PRICE SET", "LIQ TP")      # the owner's own columns of TP TO SP, kept by style


@dataclass
class Row:
    """One live style."""
    style_id: int
    style: Style
    sku: str = ""
    cost: float | None = None
    tp: float | None = None                 # the TP column: the owner's typed one, else the cost's
    cost_tp: float | None = None            # cost x markup (OG TP)
    returns: float = 0.0
    price: float | None = None              # List Price on the portal now
    portal: float | None = None             # the portal's settlement at that price
    typed: dict = field(default_factory=dict)


@dataclass
class Book:
    account: str
    seller: int
    built: datetime
    rows: list[Row]
    cards: list[Card]
    events: list[Event]
    anchors: list[Anchor]
    return_table: list[tuple[str, tuple[float, float, float]]]
    returns: float                          # the account's return %
    markup: float
    notes: list[tuple[str, str]] = field(default_factory=list)      # Summary: what, value


class Sheet:
    """Formats and the small writers every sheet uses."""

    def __init__(self, path: Path):
        self.wb = xlsxwriter.Workbook(str(path), {"strings_to_formulas": False, "strings_to_urls": False})
        add = self.wb.add_format
        self.head = add({"bold": True, "font_color": "#FFFFFF", "bg_color": BLUE, "align": "center", "valign": "vcenter",
                         "text_wrap": True, "border": 1, "border_color": "#A5B8C9"})
        self.title = add({"bold": True, "font_size": 14, "font_color": BLUE})
        self.bold, self.accent = add({"bold": True}), add({"bold": True, "font_color": BLUE})
        self.accent_day = add({"bold": True, "font_color": BLUE, "num_format": "dd-mmm-yyyy", "align": "left"})
        self.pct, self.pct2, self.pct0 = (add({"num_format": f}) for f in ("0.0%", "0.00%", "0%"))
        self.num, self.day, self.id = (add({"num_format": f}) for f in ("#,##0.00", "dd-mmm-yyyy", "0"))
        self.typed = add({"bg_color": "#FFF2CC"})
        self.typed_num = add({"bg_color": "#FFF2CC", "num_format": "0.00"})
        self.typed_pct = add({"bg_color": "#FFF2CC", "num_format": "0%"})
        self.red = add({"bold": True, "font_color": "#C00000", "bg_color": "#9DB3C6"})
        self.soon = add({"bg_color": "#D2DCE5"})

    def table(self, ws, name: str, top: int, left: int, headers: list[str], rows: int) -> None:
        ws.add_table(top, left, top + max(rows, 1), left + len(headers) - 1, {
            "name": name, "style": "Table Style Light 9",
            "columns": [{"header": h, "header_format": self.head} for h in headers]})

    def name(self, name: str, sheet: str, r1: int, c1: int, r2: int, c2: int) -> None:
        self.wb.define_name(name, f"='{sheet}'!${col(c1)}${r1 + 1}:${col(c2)}${r2 + 1}")


def put(ws, r: int, c: int, value, fmt=None) -> None:
    """A plain value; an empty cell for None."""
    if value is None or value == "":
        ws.write_blank(r, c, None, fmt)
    elif isinstance(value, (datetime, date)):
        ws.write_datetime(r, c, datetime(value.year, value.month, value.day), fmt)
    elif isinstance(value, str):
        ws.write_string(r, c, value, fmt)
    else:
        ws.write_number(r, c, value, fmt)


# ---- formulas both pricing sheets share; c("List Price") is the cell of that column in the row

def line_formulas(c) -> dict[str, str]:
    """Charges of a row with a List Price (the same columns on both sheets)."""
    m = f"MATCH({c('Brand-Category')},Card_Keys,0)"
    sell, slot = c("Sell Price"), c("Slab Slot")
    tp_c, tp_f = f"N({c('TP Comm %')})", f"N({c('TP Fixed Fee')})"                  # with GST
    tp_on = f'AND(N({c("TP Limit")})>0,{sell}*(1-{tp_c})-{tp_f}<=N({c("TP Limit")}))'
    near = f'OR({c("Anchor Max LP")}="",{c("List Price")}<=N({c("Anchor Max LP")}))'
    net, std = f"INDEX(Net_FF_Rates,{m},{slot})", f"INDEX(Fixed_Fee_Rates,{m},{slot})"
    back = f"{c('Return %')}/(1-{c('Return %')})"
    style = c("Style id ")
    event = (f'TP_Styles,{style},TP_From,_xlfn.MAXIFS(TP_From,TP_Styles,{style},TP_From,"<="&Pricing_Date,TP_To,'
             f'">="&Pricing_Date),TP_To,">="&Pricing_Date')
    f = {
        "GT Charges": f"INDEX(GT_Rates,{m},MATCH(TRUE,INDEX({c('List Price')}<GT_Thresholds,0),0))",
        "Sell Price": f"{c('List Price')}-{c('GT Charges')}",
        "Slab Slot": f"MATCH(TRUE,INDEX({sell}<Price_Thresholds,0),0)",
        "Slab Price Point": f"INDEX(Price_Slots,1,{slot})",
        "Comm %": f"IF({tp_on},{tp_c}/{GST},INDEX(Commission_Rates,{m},{slot}))",
        "Comm": f"{sell}*{c('Comm %')}",
        "Collection Fee": f"IF({tp_on},0,{sell}*N({c('Collection %')}))",
        "Royalty ": f"INDEX(Royalty_Rates,{m})*{sell}",
        "Marketing": f"INDEX(Marketing_Rates,{m})*{sell}",
        "Fixed Fee": f"IF({tp_on},{tp_f}/{GST},IF({near},{net},{std}))",
        "Rvs Shipping": f"(VLOOKUP({c('Level')},Return_Fee,4,0)+{c('Fixed Fee')})*{back}",
        "GST on Charges": f"SUM({c('Comm')}:{c('Rvs Shipping')})*{GST - 1:.2f}",
        "TDS_TCS": f"{sell}*TDS_TCS",
        "Payout": f"{sell}-SUM({c('Comm')}:{c('TDS_TCS')})",
        "Desired Gross Settlement Amount": f"{sell}-({c('Comm')}+{c('Collection Fee')}+{c('Fixed Fee')})*{GST}",
        "Incentive Status": f'IF({tp_on},"TP Applied",IF(AND({near},{net}<{std}),"Incentive Applied","Not Applied"))',
    }
    return {k: f'IF({c("List Price")}="","",{v})' for k, v in f.items()} | {
        "Level": f'IFERROR(INDEX(Commission_Levels,{m}),"")',
        "Brand-Category": f'{c("Brand")}&"-"&{c("Category")}&"-"&{c("Gender")}',
        "Incentive Opt-in": f'IFERROR(INDEX(Anchor_Optin,MATCH({style},Anchor_Styles,0))&"","")',
        "TP Limit": f'IF(_xlfn.MAXIFS(TP_Settle,{event})=0,"",_xlfn.MAXIFS(TP_Settle,{event}))',
        "TP Opt-in": f'IF({c("TP Limit")}="","",IF(COUNTIFS(TP_Optin,"Yes",{event})>0,"Yes","No"))',
        "TP Comm %": f'IF({c("TP Limit")}="","",_xlfn.MAXIFS(TP_Comm,{event},TP_Settle,{c("TP Limit")}))',
        "TP Fixed Fee": f'IF({c("TP Limit")}="","",_xlfn.MAXIFS(TP_FF,{event},TP_Settle,{c("TP Limit")}))',
        "Anchor Max LP": f'IFERROR(IF(LEFT(INDEX(Anchor_Cap,MATCH({style},Anchor_Styles,0)),3)="Yes",INDEX(Anchor_Max_LP,MATCH({style},Anchor_Styles,0)),""),"")',
        "Anchor Max Sell": f'IFERROR(IF(LEFT(INDEX(Anchor_Cap,MATCH({style},Anchor_Styles,0)),3)="Yes",INDEX(Anchor_Max_Sell,MATCH({style},Anchor_Styles,0)),""),"")',
    }


def line_values(row: Row, ln: M.Line | None, grid: Grid) -> dict:
    s = row.style
    e, a = s.event, s.anchor
    v = {"Level": s.card.level_name, "Brand-Category": s.card.key, "TP Limit": e.settlement if e else "",
         "TP Opt-in": ("Yes" if e.opted else "No") if e else "", "TP Comm %": e.commission if e else "",
         "TP Fixed Fee": e.fee if e else "", "Incentive Opt-in": ("Yes" if a.opted else "No") if a else "",
         "Anchor Max LP": (a.max_lp or "") if a and a.enforced else "",
         "Anchor Max Sell": (a.max_sell or "") if a and a.enforced else ""}
    if ln:
        v |= {"GT Charges": ln.gt, "Sell Price": ln.sell, "Slab Slot": ln.slot,
              "Slab Price Point": grid.label(grid.slabs, ln.slot - 1), "Comm %": ln.comm_pct, "Comm": ln.comm,
              "Collection Fee": ln.collection, "Royalty ": ln.royalty, "Marketing": ln.marketing, "Fixed Fee": ln.fee,
              "Rvs Shipping": ln.reverse, "GST on Charges": ln.gst, "TDS_TCS": ln.tds, "Payout": ln.payout,
              "Desired Gross Settlement Amount": ln.settlement,
              "Incentive Status": {"TP": "TP Applied", "INCENTIVE": "Incentive Applied"}.get(ln.kind, "Not Applied")}
    return v


INPUTS = ["Style id ", "Brand", "Category", "Gender", "SKU"]
CHARGES = ["GT Charges", "Sell Price", "Slab Slot", "Slab Price Point", "Comm %", "Comm", "Collection Fee", "Royalty ",
           "Marketing", "Fixed Fee", "Rvs Shipping", "GST on Charges", "TDS_TCS"]
HELPERS = ["Incentive Status", "Incentive Opt-in", "TP Opt-in", "TP Limit", "TP Comm %", "TP Fixed Fee", "Anchor Max LP"]
PERCENT = {"Comm %", "TP Comm %", "Marketing.", "Royalty", "Collection %"}


class Pricing:
    """A pricing sheet: its columns, then one row at a time from {column: formula} and {column: value}."""

    def __init__(self, s: Sheet, ws, columns: list[str], hidden: set[str], formats: dict):
        self.s, self.ws, self.columns, self.hidden = s, ws, columns, hidden
        self.at = {c: i for i, c in enumerate(columns)}
        self.formats = {c: formats.get(c) or (s.pct2 if c in PERCENT or c[0] == "C" and c[1:].isdigit() else s.num)
                        for c in columns}

    def cell(self, r: int):
        return lambda name: f"${col(self.at[name])}{r + 1}"

    def write(self, r: int, formulas: dict, values: dict) -> None:
        for name, i in self.at.items():
            if name in formulas:
                self.ws.write_formula(r, i, "=" + formulas[name], self.formats[name], values.get(name, ""))
            else:
                put(self.ws, r, i, values.get(name), self.formats[name])

    def close(self, table: str, rows: int, freeze: int) -> None:
        self.s.table(self.ws, table, 0, 0, self.columns, rows)
        self.ws.set_row(0, 45)
        self.ws.freeze_panes(1, freeze)
        for name, i in self.at.items():
            width = 22 if name in ("SKU", "REMARK", "Remark") else 14 if i < 4 else 11.5
            self.ws.set_column(i, i, width, None, {"hidden": name in self.hidden})


def tp_to_sp(s: Sheet, ws, book: Book, grid: Grid) -> None:
    n = len(grid.slabs)
    block = {b: [f"{b}{i:02d}" for i in range(1, n + 1)] for b in "PFCS"}
    columns = [*INPUTS, "TP", "Return %", "Level", "Brand-Category", *block["P"], *block["F"], *block["C"], "Marketing.",
               "Royalty", "Return Charges", *block["S"], "SP", "List Price", *CHARGES, "Payout",
               "Desired Gross Settlement Amount", "Recommended TP", "OG TP", "DELTA", "REMARK", "999 PRICE SET", "LIQ TP",
               *HELPERS, "Anchor Max Sell", "TP Sell", "Collection %", "COST", "Current List Price"]
    hidden = {"Level", "Brand-Category", *block["P"], *block["F"], *block["C"], "Marketing.", "Royalty", "Return Charges",
              *block["S"], *CHARGES}
    p = Pricing(s, ws, columns, hidden, {"Style id ": s.id, "TP": s.typed_num, "Return %": s.typed_pct, "Slab Slot": s.id,
                                         **{c: s.typed for c in TYPED}})
    for r, row in enumerate(book.rows, 1):
        c = p.cell(r)
        m = f"MATCH({c('Brand-Category')},Card_Keys,0)"
        f = line_formulas(c)
        none = f'N({c("TP")})<=0'
        others = f"{c('Marketing.')}-{c('Royalty')}-TDS_TCS"
        lost = f"(1-{c('Return %')})"
        ms = c("Anchor Max Sell")
        for i in range(1, n + 1):
            a = f"{i:02d}"
            net, std = (f"INDEX({x},{m},{i})*{GST}" for x in ("Net_FF_Rates", "Fixed_Fee_Rates"))
            f["P" + a] = f"INDEX(Price_Slots,1,{i})"
            f["C" + a] = f"(INDEX(Commission_Rates,{m},{i})+N({c('Collection %')}))*{GST}"
            f["F" + a] = (f'IF({ms}="",{net},IF((N({c("TP")})+{net}/{lost}+{c("Return Charges")})/(1-{c("C" + a)}-{others})'
                          f'<={ms},{net},{std}))')
            f["S" + a] = f'IF({none},"",({c("TP")}+{c("F" + a)}/{lost}+{c("Return Charges")})/(1-{c("C" + a)}-{others}))'
        sells = f"{c('S01')}:{c(f'S{n:02d}')}"
        slot = f"MATCH(TRUE,INDEX({sells}<Price_Thresholds,0),0)"
        tp_c, tp_f = f"N({c('TP Comm %')})", f"N({c('TP Fixed Fee')})"
        tp_sell = f"({c('TP')}+{tp_f}/{lost}+{c('Return Charges')})/(1-{tp_c}-{others})"
        gts = f"INDEX(GT_Rates,{m},0)"
        band = f"MATCH(TRUE,INDEX({c('SP')}+{gts}<GT_Thresholds,0),0)"
        f |= {"Marketing.": f"INDEX(Marketing_Rates,{m})*{GST}", "Royalty": f"INDEX(Royalty_Rates,{m})*{GST}",
              "Return Charges": f"VLOOKUP({c('Level')},Return_Fee,4,0)*{c('Return %')}/{lost}*{GST}",
              "TP Sell": f'IF(OR({none},{c("TP Limit")}=""),"",IF({tp_sell}*(1-{tp_c})-{tp_f}<={c("TP Limit")},{tp_sell},""))',
              "SP": f'IF({none},"",IF(N({c("TP Sell")})>0,{c("TP Sell")},MAX(INDEX({sells},1,{slot}),INDEX(Slab_Starts,1,{slot}))))',
              "List Price": f'IF({none},"",MAX({c("SP")}+INDEX({gts},1,{band}),INDEX(GT_Starts,1,{band})))',
              "DELTA": f'IF({none},"",{c("Payout")}-{c("TP")})'}
        card = row.style.card
        v = {"Style id ": row.style_id, "Brand": card.brand, "Category": card.category, "Gender": card.gender, "SKU": row.sku,
             "TP": NA if row.tp is None else row.tp, "Return %": row.returns,
             "OG TP": NA if row.cost_tp is None else row.cost_tp, "COST": NA if row.cost is None else row.cost, "Current List Price": row.price,
             "Collection %": row.style.collection, "Marketing.": card.marketing * GST, "Royalty": card.royalty * GST,
             "Return Charges": card.return_fee[2] * row.returns / (1 - row.returns) * GST, **row.typed,
             **{f"P{i:02d}": grid.label(grid.slabs, i - 1) for i in range(1, n + 1)}}
        priced = M.price_for(row.style, grid, row.tp or 0, row.returns)        # F / C have values without a TP too
        v |= {f"{b}{i:02d}": x for b, xs in (("F", priced.fees), ("C", priced.commissions)) for i, x in enumerate(xs, 1)}
        priced = priced if row.tp else None
        v |= line_values(row, priced and priced.line, grid)
        if priced:
            v |= {f"S{i:02d}": x for i, x in enumerate(priced.sells, 1)}
            v |= {"SP": priced.sp, "List Price": priced.lp, "DELTA": priced.line.payout - row.tp,
                  "TP Sell": priced.tp_sell if priced.tp_sell is not None else ""}
        p.write(r, f, v)
    p.close("Table5", len(book.rows), 5)


def sp_to_tp(s: Sheet, ws, book: Book, grid: Grid) -> None:
    columns = [*INPUTS, "Return %", "Incentive", "List Price", "Level", "Brand-Category", *CHARGES, "Incentive2", "Payout",
               "Desired Gross Settlement Amount", "TP", "Delta", "Remark", "Final Upload", *HELPERS, "Collection %",
               "Settlement on Myntra", "Difference"]
    p = Pricing(s, ws, columns, {"Level", "Brand-Category", *CHARGES, "Incentive2"},
                {"Style id ": s.id, "List Price": s.typed_num, "Return %": s.typed_pct, "Incentive": s.typed_pct,
                 "Slab Slot": s.id, "Remark": s.typed})
    last = len(book.rows) + 1
    for r, row in enumerate(book.rows, 1):
        c = p.cell(r)
        f = line_formulas(c)
        f.pop("Anchor Max Sell")
        lp, shown = c("List Price"), c("Desired Gross Settlement Amount")
        tp = f"INDEX('TP TO SP'!$F$2:$F${last},MATCH({c('Style id ')},'TP TO SP'!$A$2:$A${last},0))"
        f |= {"Payout": f'IF({lp}="","",{c("Sell Price")}-SUM({c("Comm")}:{c("TDS_TCS")})+{c("Incentive2")})',
              "Incentive2": f'IF({lp}="","",{lp}*{c("Incentive")}*{GST})',
              "TP": f'IF(N({tp})=0,"",{tp})',
              "Delta": f'IF(OR({c("TP")}="",{lp}=""),"",{c("Payout")}-{c("TP")})',
              "Final Upload": f'IF({lp}="","",ROUND({shown},0))'}
        if row.portal is not None:                       # only true at the price the portal was asked for
            f["Difference"] = f'IF({lp}={row.price:g},{shown}-{c("Settlement on Myntra")},"")'
        card = row.style.card
        ln = M.line_at(row.style, grid, row.price, row.returns) if row.price else None
        v = {"Style id ": row.style_id, "Brand": card.brand, "Category": card.category, "Gender": card.gender, "SKU": row.sku,
             "Return %": row.returns, "Incentive": 0, "List Price": row.price, "Collection %": row.style.collection,
             "TP": row.tp or "", "Settlement on Myntra": row.portal, "Remark": row.typed.get("Remark")}
        v |= line_values(row, ln, grid)
        if ln:
            v |= {"Incentive2": 0, "Delta": ln.payout - row.tp if row.tp else "", "Final Upload": int(ln.settlement + 0.5),
                  "Difference": ln.settlement - row.portal if row.portal is not None else ""}
        p.write(r, f, v)
    p.close("Table4", len(book.rows), 5)


# ---- parameter sheets

def parameters(s: Sheet, ws: dict, book: Book, grid: Grid) -> None:
    cards, n = book.cards, len(book.cards)
    slots = [grid.label(grid.slabs, i) for i in range(len(grid.slabs))]
    bands = [grid.label(grid.bands, i) for i in range(len(grid.bands))]
    low = [grid.start(grid.slabs, i) for i in range(len(slots))]
    end = 4 + len(slots)

    def block(sheet: str, table: str, first: int, headers: list[str], cells) -> None:
        """A per Brand-Category table, its first data row at `first`; cells(card, row) writes the cells after the names."""
        w = ws[sheet]
        for r, card in enumerate(cards, first):
            for i, x in enumerate((card.brand, card.category, card.gender, card.key)):
                put(w, r, i, x)
            cells(card, r)
        s.table(w, table, first - 1, 0, ["Brand", "Article Type", "Gender", "Vlookup", *headers], n)

    # Parameter1: the plain rate card, without GST
    w = ws["Parameter1"]
    c1, f1 = 1, n + 3

    def commission(card: Card, r: int) -> None:
        put(w, r, 4, card.level_name)
        for i, x in enumerate(low, 5):
            put(w, r, i, M.at(card.commission, x), s.pct)
        put(w, r, end + 1, card.royalty, s.pct0)
        put(w, r, end + 2, card.marketing, s.pct)

    def fee(card: Card, r: int) -> None:
        put(w, r, 4, card.level_name)
        for i, x in enumerate(low, 5):
            put(w, r, i, M.at(card.fee, x))

    block("Parameter1", "Commission", c1, ["Level", *slots, "Royalty", "Marketing"], commission)
    block("Parameter1", "Fixed_Fee", f1, ["Level", *slots], fee)
    for name, r, a, b in (("Card_Keys", c1, 3, 3), ("Commission_Levels", c1, 4, 4), ("Commission_Rates", c1, 5, end),
                          ("Royalty_Rates", c1, end + 1, end + 1), ("Marketing_Rates", c1, end + 2, end + 2),
                          ("Fixed_Fee_Rates", f1, 5, end)):
        s.name(name, "Parameter1", r, a, r + n - 1, b)
    w.set_column(0, 2, 14)
    w.set_column(3, 3, 32)
    w.freeze_panes(1, 4)

    # Parameter: TDS / TCS, return fee, GT
    w = ws["Parameter"]
    w.write(0, 0, "TDS_TCS", s.bold)
    w.write(0, 1, M.TDS_TCS)
    s.wb.define_name("TDS_TCS", "=Parameter!$B$1")
    w.write(2, 0, "Return Fee", s.accent)
    for r, (name, fees) in enumerate(book.return_table, 4):
        w.write_row(r, 0, [name, *fees])
    s.table(w, "Return_Fee_Table", 3, 0, ["Level", "L", "Z", "N"], len(book.return_table))
    s.name("Return_Fee", "Parameter", 4, 0, 3 + len(book.return_table), 3)
    g1 = len(book.return_table) + 7
    w.write(g1 - 2, 0, "GT Charges (Rs) by List Price", s.accent)

    def gt(card: Card, r: int) -> None:
        put(w, r, 4, card.level)
        for i in range(len(bands)):
            put(w, r, 5 + i, M.at(card.gt, grid.start(grid.bands, i)))
    block("Parameter", "GT_Charges", g1, ["Portal Level", *bands], gt)
    s.name("GT_Rates", "Parameter", g1, 5, g1 + n - 1, 4 + len(bands))
    w.set_column(0, 2, 16)
    w.set_column(3, 3, 32)

    # Parameter Incentive: the incentive on the fixed fee with its term, then the net fee the calculator uses
    sheet = "Parameter Incentive"
    w = ws[sheet]
    w.write(0, 0, "Rate Card Mode", s.bold)
    w.write(0, 1, "Incentivised", s.accent)
    w.data_validation(0, 1, 0, 1, {"validate": "list", "source": ["Incentivised", "Standard"]})
    w.write(1, 0, "Pricing Date", s.bold)
    w.write_formula(1, 1, "=TODAY()", s.day, (book.built.date() - date(1899, 12, 30)).days)
    s.wb.define_name("RateCard_Mode", f"='{sheet}'!$B$1")
    s.wb.define_name("Pricing_Date", f"='{sheet}'!$B$2")
    i1, n1 = 4, n + 7

    def incentive(card: Card, r: int) -> None:
        for i, x in enumerate(card.terms.get("Fixed fee", (None, None)), 4):
            put(w, r, i, x, s.day)
        for i, x in enumerate(low, 6):
            put(w, r, i, M.at(card.incentive, x))

    def net_fee(card: Card, r: int) -> None:
        k = r - n1 + i1 + 1
        w.write_formula(r, 4, f'=IF(AND(RateCard_Mode="Incentivised",OR($E{k}="",$E{k}<=Pricing_Date),OR($F{k}="",'
                              f'$F{k}>=Pricing_Date)),"Applied","Not Applied")', None, "Applied")
        for i, x in enumerate(low):
            w.write_formula(r, 5 + i, f'=Parameter1!{col(5 + i)}{r - n1 + f1 + 1}-IF($E{r + 1}="Applied",{col(6 + i)}{k},0)',
                            None, M.at(card.fee, x) - M.at(card.incentive, x))

    block(sheet, "Incentive_Fixed_Fee", i1, ["Term Start", "Term End", *slots], incentive)
    w.write(n1 - 2, 0, "Net Fixed Fee Rs without GST (rate card - incentive while its term runs)", s.accent)
    block(sheet, "Net_Fixed_Fee", n1, ["Incentive", *slots], net_fee)
    s.name("Net_FF_Rates", sheet, n1, 5, n1 + n - 1, end)
    w.set_column(0, 2, 15)
    w.set_column(3, 3, 32)
    w.set_column(4, 5, 12)

    # _Calc_Config: the slabs and GT bands as numbers
    w = ws["_Calc_Config"]
    for r, (label, values) in enumerate((("Price Point", slots), ("Threshold", grid.slabs), ("Slab start", low),
                                         ("GT Band", bands), ("GT Threshold", grid.bands),
                                         ("GT start", [grid.start(grid.bands, i) for i in range(len(bands))]))):
        w.write(r, 0, label, s.bold)
        for i, x in enumerate(values, 1):
            put(w, r, i, x)
    for name, r, count in (("Price_Slots", 0, len(slots)), ("Price_Thresholds", 1, len(slots)), ("Slab_Starts", 2, len(slots)),
                           ("GT_Thresholds", 4, len(bands)), ("GT_Starts", 5, len(bands))):
        s.name(name, "_Calc_Config", r, 1, r, count)


def style_anchor(s: Sheet, ws, book: Book) -> None:
    ws.write(0, 0, "Fetched", s.bold)
    ws.write_datetime(0, 1, book.built, s.accent_day)
    ws.write(0, 3, "Incentive: only while List Price <= Max List Price = Anchor Price x (1 + Tolerance %), where Cap in force "
                   "is Yes. Anchor Price = List Price where the settlement with the incentive is the Anchor Settlement. (portal): the "
                   "style's live quote at its List Price disagreed, so No = the incentive is paid above Max List Price (an anchor "
                   "not enforced yet); Yes (portal) = Max List Price lowered to below the List Price, where it is not paid.")
    ws.write(1, 3, "TP event: the style's own TP Comm % / TP Fixed Fee (with GST) while the settlement is within the TP "
                   "Settlement of the event running on the Pricing Date.")
    cards = {r.style_id: r.style.card for r in book.rows}
    for r, a in enumerate(book.anchors, 4):
        c = cards[a.style]
        for i, x in enumerate((a.style, c.brand, c.category, a.settlement, a.tolerance, a.price, a.max_lp, a.max_sell,
                               "Yes" if a.opted else "No", a.updated, a.cap)):
            put(ws, r, i, x)
    s.table(ws, "Style_Anchor", 3, 0, ["Style id", "Brand", "Category", "Anchor Settlement", "Tolerance %", "Anchor Price",
                                       "Max List Price", "Max Sell Price", "Opt-in", "Updated", "Cap in force"], len(book.anchors))
    for r, e in enumerate(book.events, 4):
        for i, (x, f) in enumerate(((e.style, None), (cards[e.style].brand, None), (e.settlement, None), (e.start, s.day),
                                    (e.end, s.day), (e.cohort, None), ("Yes" if e.opted else "No", None),
                                    (e.commission, s.pct2), (e.fee, None)), 12):
            put(ws, r, i, x, f)
    s.table(ws, "TP_Windows", 3, 12, ["Style id", "Brand", "TP Settlement", "From", "To", "Cohort", "Opt-in", "TP Comm %",
                                      "TP Fixed Fee"], len(book.events))
    for rows, names in ((book.anchors, (("Anchor_Styles", 0), ("Anchor_Max_LP", 6), ("Anchor_Max_Sell", 7), ("Anchor_Optin", 8), ("Anchor_Cap", 10))),
                        (book.events, (("TP_Styles", 12), ("TP_Settle", 14), ("TP_From", 15), ("TP_To", 16), ("TP_Optin", 18),
                                       ("TP_Comm", 19), ("TP_FF", 20)))):
        for name, c in names:
            s.name(name, "Style Anchor", 4, c, 3 + max(len(rows), 1), c)
    ws.set_column(0, 20, 13)
    ws.freeze_panes(4, 0)


def gt_report(s: Sheet, ws, book: Book) -> None:
    """GT at List Price 100 to 2,000 in steps of 50, per portal level."""
    levels = defaultdict(list)
    for c in book.cards:
        levels[c.level].append(c)
    points = range(100, 2001, 50)
    ws.write(0, 0, "GT charges (Rs) at a List Price, per portal level", s.accent)
    for r, (level, cards) in enumerate(sorted(levels.items()), 2):
        ws.write_row(r, 0, [level, cards[0].level_name, ", ".join(sorted({f"{c.brand} {c.category}" for c in cards})),
                            *[M.at(cards[0].gt, p) for p in points]])
    s.table(ws, "GT_by_Price", 1, 0, ["Portal Level", "Return Fee Level", "Brand-Categories", *map(str, points)], len(levels))
    ws.set_column(0, 1, 13)
    ws.set_column(2, 2, 60)
    ws.freeze_panes(2, 3)


def summary(s: Sheet, ws, book: Book, grid: Grid) -> None:
    today = book.built.date()
    ws.write(0, 0, f"Myntra calculator {book.account} (seller {book.seller})", s.title)
    r = 1
    for what, value in book.notes:
        r += 1
        ws.write(r, 0, what, s.bold)
        put(ws, r, 2, value, s.accent)

    def warn(column: int, first: int, last: int, limits) -> None:
        cell = f"${col(column)}{first + 1}"
        for limit, fmt in zip(limits, (s.red, s.soon)):
            ws.conditional_format(first, column, last, column, {"type": "formula", "format": fmt, "stop_if_true": True,
                                                                "criteria": f"=AND(ISNUMBER({cell}),{cell}<={limit})"})

    events: dict[tuple, dict] = {}
    for e in book.events:
        x = events.setdefault(("TP (Transfer Price)", e.cohort, e.start.date(), e.end.date()), {"items": set(), "opted": set()})
        x["items"].add(e.style)
        if e.opted:
            x["opted"].add(e.style)
    for c in book.cards:
        for name, (start, end) in c.terms.items():
            events.setdefault((f"{name} term", "Brand-Category", start, end), {"items": set(), "opted": set()})["items"].add(c.key)
    r += 2
    ws.write(r, 0, "Events: TP (per style) and rate card terms (per Brand-Category), the first to end first", s.accent)
    r += 1
    ws.write_row(r, 0, ["Event Type", "Applies to", "From", "To", "Status", "Days Left", "Styles / Brand-Categories",
                        "Opted-in styles"], s.head)
    first, far = r + 1, date(9999, 1, 1)
    for (kind, cohort, start, end), x in sorted(events.items(), key=lambda kv: (kv[0][3] or far, kv[0][2] or far, kv[0][0])):
        r += 1
        k, is_tp = r + 1, kind.startswith("TP")
        for i, (v, f) in enumerate(((kind, None), (cohort, None), (start, s.day), (end or "No end date", s.day))):
            put(ws, r, i, v, f)
        status = "Upcoming" if start and today < start else "Ended" if end and today > end else "Running"
        ws.write_formula(r, 4, f'=IF(TODAY()<N(C{k}),"Upcoming",IF(AND(N(D{k})>0,TODAY()>N(D{k})),"Ended","Running"))', None, status)
        ws.write_formula(r, 5, f'=IF(N(D{k})=0,"",D{k}-TODAY())', s.id, (end - today).days if end else "")
        put(ws, r, 6, f"{len(x['items'])} {'styles' if is_tp else 'Brand-Categories'}")
        put(ws, r, 7, len(x["opted"]) if is_tp else None)
    warn(5, first, max(r, first), (3, 7))

    r += 2
    ws.write(r, 0, "Brand-Categories", s.accent)
    r += 1
    top = r
    headers = ["Brand", "Category", "Gender", "Live styles", "Portal Level", "Rate-card Level",
               *[f"GT <{e:g}" if e < FAR else f"GT {grid.label(grid.bands, i)}" for i, e in enumerate(grid.bands)],
               "Return L", "Return Z", "Return N", "Royalty", "Commission from", "Commission to", "Days Left", "Fee from", "Fee to",
               "Days Left", "Max fee incentive", "Marketing", "Marketing basis", "Marketing to", "Days Left", "Note"]
    ws.write_row(r, 0, headers, s.head)
    ws.set_row(r, 32)
    days = [i for i, h in enumerate(headers) if h == "Days Left"]
    for c in book.cards:
        r += 1
        com, fee, mkt = (c.terms.get(k, (None, None)) for k in ("Commission", "Fixed fee", "Seller marketing"))
        plain = [c.brand, c.category, c.gender, c.styles, c.level, c.level_name,
                 *[M.at(c.gt, grid.start(grid.bands, i)) for i in range(len(grid.bands))], *c.return_fee]
        cells = [*[(x, None) for x in plain], (c.royalty, s.pct0), (com[0], s.day), (com[1], s.day), (com[1], None),
                 (fee[0], s.day), (fee[1], s.day), (fee[1], None), (max((x for _, x in c.incentive), default=0), None),
                 (c.marketing, s.pct), (c.marketing_basis, None), (mkt[1], s.day), (mkt[1], None), (c.note, None)]
        for i, (x, f) in enumerate(cells):
            if i in days:
                k = f"{col(i - 1)}{r + 1}"
                ws.write_formula(r, i, f'=IF({k}="","",{k}-TODAY())', s.id, (x - today).days if x else "")
            else:
                put(ws, r, i, x, f)
    for i in days:
        warn(i, top + 1, r, (15, 45))
    ws.autofilter(top, 0, r, len(headers) - 1)
    ws.set_column(0, 1, 24)
    ws.set_column(2, len(headers) - 1, 12)


def write(path: Path, book: Book) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    grid = Grid.of(book.cards)
    s = Sheet(path)
    ws = {n: s.wb.add_worksheet(n) for n in ("Summary", "TP TO SP", "SP TO TP", "Parameter", "Parameter1", "Parameter Incentive",
                                             "Style Anchor", "GT Report", "_Calc_Config")}
    ws["_Calc_Config"].hide()
    parameters(s, ws, book, grid)
    style_anchor(s, ws["Style Anchor"], book)
    tp_to_sp(s, ws["TP TO SP"], book, grid)
    sp_to_tp(s, ws["SP TO TP"], book, grid)
    gt_report(s, ws["GT Report"], book)
    summary(s, ws["Summary"], book, grid)
    s.wb.close()
    return path
