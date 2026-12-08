"""Myntra calculator: one TP / SP workbook per Myntra account, rebuilt every day at 2 AM (docs/bots/myntra-calc.md).

The owner's tool (PRICING/MYNTRA CAL V2) needed its inputs by hand; here everything is read fresh, read only:
  portal (portals/myntra_pricing.py)   the account's style list, recommendations (incentive anchors, TP events), the rate
                                       card terms per brand / article type, GT per level, the logistics rate card PDF
  MasterSheet (core/master_sheet.py)   MASTER STYLE CODE (the SKU column) of each style id
  the owner's cost sheet (COST_SHEET_ID)  FINAL COST of each MASTER STYLE CODE (else the MasterSheet's COST)
  the last workbook on Drive           the owner's own columns (TP typed by hand, Return %, REMARK, 999 PRICE SET, LIQ TP)

Brands: Fashfun, Murcia, DressBerry, all about you; EXIM every brand.
TP of a style: the one the owner typed (a TP that is not the last run's OG TP), else COST x MARKUP (OG TP).
Every Brand-Category is checked against the portal's own settlement calculator; a difference is named on the Summary.
An account that fails (no session, a portal error) is left out and named; its Drive workbook stays as it was.
"""
from __future__ import annotations

import argparse
import io
import logging
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import polars as pl

from ..core import clients, telegram
from ..core.app import run_bot
from ..core.config import output_dir, required
from ..portals.myntra import ACCOUNTS
from ..portals.myntra_pricing import Pricing, Refused
from . import model as M
from . import workbook as W

log = logging.getLogger("bindal.myntra_calc")

FOLDER = ("MYNTRA", "CALCULATOR")       # Drive AGENT WORK/MYNTRA/CALCULATOR
MARKUP = 1.22                           # OG TP = COST x 1.22 (the owner's calculator, MAIN, Oct 2026)
ROYALTY = 0.01                          # Myntra's own brands (brandType INTERNAL) pay 1 % royalty; seller brands none
BRANDS = ("Fashfun", "Murcia", "DressBerry", "all about you")    # the owner's brands, 8 Dec 2026 (case does not count)
ALL_BRANDS = ("EXIM",)                  # accounts whose every brand is priced
RETURNS = 0.30                          # Return % of a style the last workbook did not have, when it had none at all
CHECK_LP = (199, 299, 399, 499, 599, 699, 799, 899, 999, 1199, 1499, 1999)      # List Prices checked per Brand-Category
TRIES = 5                               # styles tried per brand / article type for the portal's style view


def file_name(account: str) -> str:
    return f"{account} SELLER ID {ACCOUNTS[account]}.xlsx"


def when(text) -> datetime | None:
    return datetime.fromisoformat(str(text)[:19]) if text else None


def day(text) -> date | None:
    d = date.fromisoformat(str(text)[:10]) if text else None
    return None if d and d.year >= 2999 else d


def num(x) -> float | None:
    try:
        return float(str(x).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


# ---- inputs

def style_list(data: bytes, today: date) -> pl.DataFrame:
    """The portal's style list: STYLE ID, BRAND, ARTICLE TYPE, LIST PRICE (MRP less the discount running today)."""
    df = pl.read_csv(io.BytesIO(data), infer_schema=False, encoding="utf8-lossy")
    need = {"STYLE ID", "BRAND NAME", "ARTICLE TYPE", "MRP"}
    if not need <= set(df.columns):
        raise RuntimeError(f"Myntra style list: columns {sorted(need - set(df.columns))} missing")
    rows = []
    for r in df.iter_rows(named=True):
        sid, mrp = num(r["STYLE ID"]), num(r["MRP"])
        if not sid:
            continue
        price = mrp
        start, end = (_dmy(r.get(k)) for k in ("START DATE (DD/MM/YYYY)", "END DATE (DD/MM/YYYY)"))
        running = (start is None or start <= today) and (end is None or today <= end)
        off, pct = num(r.get("Rs. DISCOUNT")), num(r.get("DISCOUNT %"))
        if mrp and running and off:
            price = mrp - off
        elif mrp and running and pct:
            price = round(mrp * (1 - pct / 100))
        rows.append({"STYLE ID": int(sid), "BRAND": (r["BRAND NAME"] or "").strip(),
                     "ARTICLE TYPE": (r["ARTICLE TYPE"] or "").strip(), "LIST PRICE": price})
    return pl.DataFrame(rows, schema={"STYLE ID": pl.Int64, "BRAND": pl.Utf8, "ARTICLE TYPE": pl.Utf8,
                                      "LIST PRICE": pl.Float64}).unique("STYLE ID", keep="first", maintain_order=True)


def _dmy(text) -> date | None:
    try:
        return datetime.strptime(str(text).strip(), "%d/%m/%Y").date() if text else None
    except ValueError:
        return None


def costs(dest: Path) -> tuple[dict[str, float] | None, str]:
    """MASTER STYLE CODE -> FINAL COST of the owner's merged cost sheet (AGENT WORK/COST SHEET MERGE WROKING/
    final_single_sheet.xlsx, found by its Drive id COST_SHEET_ID; owner, 8 Dec 2026). (None, why) when it cannot be read:
    the MasterSheet's COST column (filled from the same file at 1 AM) is used then, and the Summary says so."""
    from ..core.drive import DriveFile
    from ..master_sheet import cost_sheet
    try:
        found, twice = cost_sheet.parse(DriveFile(required("COST_SHEET_ID")).download(dest / "cost.xlsx"))
    except Exception as exc:  # noqa: BLE001 - the MasterSheet's copy of the same costs is the fallback
        log.warning("Cost sheet not read: %s", exc)
        return None, f"cost sheet not read ({str(exc)[:120]}): the MasterSheet's COST used"
    return found, f"{len(found):,} SKUs, FINAL COST of the cost sheet" + (f"; {len(twice)} with two costs left blank" if twice else "")


def master(dest: Path) -> dict[int, tuple[str, float | None]]:
    """MYNTRA STYLE ID -> (MASTER STYLE CODE, COST) from the SKU master, any Myntra channel."""
    from ..core import master_sheet as ms
    df = ms.load(dest)
    for c in ("Channel Name", "MYNTRA STYLE ID", "MASTER STYLE CODE"):
        if c not in df.columns:
            raise RuntimeError(f"{ms.FILE} has no {c} column")
    df = (df.filter(pl.col("Channel Name").str.to_uppercase().str.strip_chars().str.starts_with("MYNTRA"))
            .with_columns(pl.col("MYNTRA STYLE ID").str.strip_chars().cast(pl.Float64, strict=False).cast(pl.Int64)
                          .alias("_id"),
                          (pl.col("COST") if "COST" in df.columns else pl.lit(None)).cast(pl.Utf8).str.strip_chars()
                          .cast(pl.Float64, strict=False).alias("_cost"))
            .filter(pl.col("_id").is_not_null())
            .sort("_cost", nulls_last=True)
            .group_by("_id", maintain_order=True)
            .agg(pl.col("MASTER STYLE CODE").drop_nulls().first(), pl.col("_cost").drop_nulls().first()))
    return {r["_id"]: (r["MASTER STYLE CODE"] or "", r["_cost"]) for r in df.iter_rows(named=True)}


def previous(account: str, dest: Path) -> tuple[dict[int, dict], Path | None]:
    """The last workbook's own columns by style id: TP, OG TP, Return %, the TYPED columns, SP TO TP's Remark."""
    from python_calamine import CalamineWorkbook

    from ..core.drive import agent_folder
    folder = agent_folder(*FOLDER)
    path = folder.cached(file_name(account), dest) if folder else None
    if path is None:
        return {}, None
    wb, out = CalamineWorkbook.from_path(str(path)), {}
    for sheet, keep in (("TP TO SP", ("TP", "OG TP", "Return %", *W.TYPED)), ("SP TO TP", ("Remark",))):
        if sheet not in wb.sheet_names:
            continue
        rows = wb.get_sheet_by_name(sheet).to_python()
        if not rows:
            continue
        head = [str(h) for h in rows[0]]
        if "Style id " not in head:
            continue
        at = {k: head.index(k) for k in keep if k in head}
        for r in rows[1:]:
            sid = num(r[head.index("Style id ")])
            if sid:
                x = out.setdefault(int(sid), {})
                x.update({k: r[i] for k, i in at.items() if r[i] not in ("", None)})
    return out, path


def return_fees(pricing: Pricing, today: date) -> tuple[str, M.ReturnFees]:
    import pypdfium2 as pdfium
    name, pdf = pricing.logistics_rate_card(today)
    doc = pdfium.PdfDocument(pdf)
    text = "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))
    return name, M.ReturnFees.read(text)


# ---- the account

def card_of(brand: str, category: str, view: dict, terms: dict, gt: M.Steps, fees: M.ReturnFees) -> M.Card:
    com, fee, mkt = terms.get("commission"), terms.get("fixedfee"), terms.get("sellermarketing")
    if not com or not fee:
        raise LookupError("no " + " / ".join(k for k, t in (("commission", com), ("fixed fee", fee)) if not t) + " term")
    slabs = sorted(fee.get("fixedFee") or [], key=lambda s: s["start"])
    level = int(view.get("articleLevel") or 0)
    name, ret = fees.of(level)
    term = {n: (day(t.get("startedOn")), day(t.get("endedOn"))) for n, t in
            (("Commission", com), ("Fixed fee", fee), ("Seller marketing", mkt)) if t}
    return M.Card(
        brand=brand, category=category, gender=str(view.get("gender") or "").title(), level=level,
        commission=[(float(s["lowerLimit"]), float(s["commission"]) / 100 / M.GST)
                    for s in sorted(com.get("commissionSlab") or [], key=lambda s: s["lowerLimit"])],
        # a fee slab "start 250" is charged above 250 (the portal's scan: 250 -> lower slab, 251 -> this one)
        fee=[(float(s["start"]) + (1 if s["start"] else 0), float(s["value"])) for s in slabs],
        incentive=[(float(s["start"]) + (1 if s["start"] else 0), float(s.get("incentiveValue") or 0)) for s in slabs],
        gt=gt, royalty=ROYALTY if (mkt or {}).get("brandType") == "INTERNAL" else 0.0,
        marketing=float((mkt or {}).get("contributionPercentage") or 0) / 100, return_fee=ret, level_name=name,
        terms=term, marketing_basis=str((mkt or {}).get("contributionBasis") or ""))


def check(pricing: Pricing, card: M.Card, view: dict) -> tuple[int, int, str]:
    """(prices checked, equal within Rs 1, the first difference) of the plain rate card against the portal's calculator."""
    def one(lp):
        try:
            return lp, float(pricing.settlement_at(view, lp)["settlementAmount"])
        except Exception as exc:  # noqa: BLE001 - a price the portal does not quote is not checked
            log.info("%s at %s not quoted: %s", card.key, lp, exc)
            return lp, None
    got = [(lp, s) for lp, s in pricing.each(one, CHECK_LP) if s is not None]
    style, first, ok = M.Style(card), "", 0
    for lp, portal in got:
        mine = M.settlement(style, lp)
        if abs(mine - portal) <= 1:
            ok += 1
        elif not first:
            first = f"at List Price {lp}: calculator {mine:.2f}, portal {portal:.2f}"
    return len(got), ok, first


def live_quotes(pricing: Pricing, views: dict, rows: list[W.Row], events: dict) -> int:
    """Settlement on Myntra: the portal's live quote of each style with an anchor or a TP event, at its List Price now
    (the recommendations' own current settlement can be days old). Where the quote and the anchor disagree on the fee
    incentive (8 Dec 2026: anchors re-issued that night were not all in force yet), the quote wins: incentive paid
    above Max List Price -> no cap; not paid below it -> Max List Price = List Price - 1. Returns (dropped, lowered)."""
    asked = [r for r in rows if r.price and (r.style.anchor or events.get(r.style_id))]

    def one(row: W.Row):
        card = row.style.card
        try:
            return row, pricing.settlement_at(views[(card.brand, card.category)], row.price, row.style_id)
        except Exception as exc:  # noqa: BLE001 - a style the portal does not quote has no live settlement
            log.info("style %s not quoted at %s: %s", row.style_id, row.price, exc)
            return row, None
    loose = lowered = 0
    for row, q in pricing.each(one, asked):
        if q is None:
            continue
        row.portal = float(q["settlementAmount"])
        a, card, lp = row.style.anchor, row.style.card, row.price
        kind = M.rates(row.style, lp)[0]
        if not a or not a.max_lp or kind == "TP" or M.at(card.incentive, M.sell_price(card, lp)) <= 0:
            continue
        paid = float(q.get("incentiveFixedCost") or 0) > 0
        if paid and kind != "INCENTIVE":
            a.enforced, a.cap = False, "No (portal)"
            loose += 1
        elif kind == "INCENTIVE" and not paid:          # List Prices on Myntra are whole rupees
            a.max_lp = lp - 1
            a.max_sell = round(a.max_lp - M.at(card.gt, a.max_lp), 2)
            a.cap = "Yes (portal)"
            lowered += 1
    log.info("live quotes: %d styles; anchors not enforced %d, cap lowered %d", len(asked), loose, lowered)
    return loose, lowered


def build(account: str, today: date, fees_cache: dict, ms_rows: dict, cost: tuple, dest: Path) -> tuple[W.Book, dict]:
    seller = ACCOUNTS[account]
    portal = clients.myntra(account)
    pricing = Pricing(portal, seller)
    try:
        every = style_list(portal.style_list(), today)
        styles = every if account in ALL_BRANDS else every.filter(
            pl.col("BRAND").str.strip_chars().str.to_lowercase().is_in([b.lower() for b in BRANDS]))
        other = sorted(set(every["BRAND"]) - set(styles["BRAND"]))
        try:
            recs, no_recs = pricing.recommendations(), ""
        except Refused as exc:      # FMCC's login, 8 Dec 2026: "PartnerType or userId is null or invalid"
            recs, no_recs = [], f"Pricing > Recommendations refused for this login ({exc})"
            log.warning("%s: %s: built without incentive anchors / TP events", account, no_recs)
        if "fees" not in fees_cache:
            fees_cache["fees"] = return_fees(pricing, today)
        rate_card_name, fees = fees_cache["fees"]

        # one style view per brand / article type: its codes, gender and level
        combos: dict[tuple[str, str], list[int]] = defaultdict(list)
        for r in styles.iter_rows(named=True):
            combos[(r["BRAND"], r["ARTICLE TYPE"])].append(r["STYLE ID"])

        def view_of(item):
            key, ids = item
            for sid in ids[:TRIES]:
                v = pricing.style(sid)
                if v and v.get("brand") and v.get("article"):
                    return key, v
            return key, None
        views = {k: v for k, v in pricing.each(view_of, list(combos.items())) if v}
        missing = {f"{b} {c}": "the portal knows none of its styles" for (b, c) in combos if (b, c) not in views}

        keys = list(views)
        terms = pricing.rate_card([(views[k]["brand"], views[k]["article"], views[k]["gender"]) for k in keys], today)
        levels = {str(v.get("articleLevel")): v for v in views.values()}
        gts = dict(zip(levels, pricing.each(lambda v: pricing.gt_slabs(v), list(levels.values()))))

        cards: dict[tuple[str, str], M.Card] = {}
        for k, t in zip(keys, terms):
            try:
                cards[k] = card_of(k[0], k[1], views[k], t, gts[str(views[k].get("articleLevel"))], fees)
            except LookupError as exc:
                missing[f"{k[0]} {k[1]}"] = str(exc)
        checks = {k: check(pricing, c, views[k]) for k, c in cards.items()}
        log.info("%s: %d styles, %d recommendations, %d Brand-Categories", account, styles.height, len(recs), len(cards))
    finally:
        clients.myntra_done(portal, account)

    # recommendations: the latest incentive anchor of each style, every TP event not yet ended
    # the portal can hold two records of one TP event (same style, start, TP settlement and cohort, the end or the fees
    # differing): the latest one is the one it uses (MAIN 33162868, 8 Dec 2026)
    anchors: dict[int, M.Anchor] = {}
    windows: dict[tuple, M.Event] = {}
    current: dict[int, dict] = {}
    for x in sorted(recs, key=lambda x: (str(x.get("updatedOn") or ""), x.get("id") or 0)):
        sid = int(x.get("styleId") or 0)
        if x.get("currentSellingPrice") is not None:
            current[sid] = x
        if x.get("recommendedSettlementAmount") is None:
            continue
        if x.get("sourceType") == "INCENTIVE":
            tol = (x.get("currentListingPriceBreakdown") or {}).get("tolerance")
            anchors[sid] = M.Anchor(sid, float(x["recommendedSettlementAmount"]), float(0.5 if tol is None else tol),
                                    bool(x.get("optInStatus")), str(x.get("updatedOn") or "")[:10])
        elif x.get("sourceType") == "TP" and x.get("rateCardValidityStart"):
            end = when(x.get("rateCardValidityEnd"))
            if end and end.date() < today:
                continue
            split = x.get("recommendedPriceBreakdownByType") or {}
            b = split.get("PPMP") or next(iter(split.values()), {}) or {}
            e = M.Event(sid, float(x["recommendedSettlementAmount"]), when(x["rateCardValidityStart"]),
                        end or datetime(9999, 12, 31), str(x.get("tpTypeLabel") or x.get("tpType") or ""),
                        bool(x.get("optInStatus")), float(b.get("commissionPercentage") or 0) / 100,
                        float(b.get("fixedFee") or 0))
            windows[(sid, e.start, e.settlement, e.cohort)] = e
    events: dict[int, list[M.Event]] = defaultdict(list)
    for e in windows.values():
        events[e.style].append(e)

    old, old_path = previous(account, dest)
    kept = [num(x.get("Return %")) for x in old.values() if num(x.get("Return %")) is not None]
    default_returns = Counter(kept).most_common(1)[0][0] if kept else RETURNS
    cost_sheet, cost_note = cost
    rows: list[W.Row] = []
    for r in styles.iter_rows(named=True):
        sid, card = r["STYLE ID"], cards.get((r["BRAND"], r["ARTICLE TYPE"]))
        if card is None:
            continue
        card.styles += 1
        sku, cost = ms_rows.get(sid, ("", None))
        if cost_sheet is not None:
            cost = cost_sheet.get(sku.upper()) if sku else None
        cost_tp = round(cost * MARKUP, 2) if cost else None
        was = old.get(sid, {})
        typed_tp, was_og = num(was.get("TP")), num(was.get("OG TP"))
        own = typed_tp is not None and (was_og is None or abs(typed_tp - was_og) > 0.005)
        tp = typed_tp if own or cost_tp is None else cost_tp
        now = current.get(sid) or {}
        price = r["LIST PRICE"] or num(now.get("currentSellingPrice"))
        bd = now.get("currentListingPriceBreakdown") or {}
        sell = (num(bd.get("sellingPrice")) or 0) - (num(bd.get("gtaFee")) or 0)
        collection = round((num(bd.get("collectionCostAmount")) or 0) / M.GST / sell, 4) if sell > 0 else 0.0
        style = M.Style(card, anchors.get(sid), M.event_on(events.get(sid, []), today), collection)
        returns = num(was.get("Return %"))
        rows.append(W.Row(sid, style, sku=sku, cost=cost, tp=tp, cost_tp=cost_tp,
                          returns=default_returns if returns is None else returns, price=price,
                          typed={k: was[k] for k in (*W.TYPED, "Remark") if k in was}))

    grid = M.Grid.of(list(cards.values()))
    for row in rows:
        M.set_anchor(row.style, grid)
    loose, lowered = live_quotes(pricing, views, rows, events)
    clients.myntra_done(portal, account)
    live = {r.style_id for r in rows}
    checked = sum(n for n, _, _ in checks.values())
    equal = sum(ok for _, ok, _ in checks.values())
    for k, (n, ok, first) in checks.items():
        if ok < n:
            cards[k].note = f"differs from the portal {first}"
    no_cost = sum(1 for r in rows if r.cost is None)
    book = W.Book(account=account, seller=seller, built=datetime.now(), rows=rows, cards=list(cards.values()),
                  events=sorted((e for sid in live for e in events.get(sid, [])), key=lambda e: (e.style, e.start)),
                  anchors=[anchors[s] for s in sorted(live & anchors.keys())], return_table=fees.table(),
                  returns=default_returns, markup=MARKUP)
    book.notes = [
        ("Built", f"{book.built:%d %b %Y %H:%M}"),
        ("Styles (portal style list)", f"{len(rows):,} of {every.height:,}"),
        ("Brands", "every brand" if account in ALL_BRANDS else ", ".join(BRANDS)
         + (f" (left out: {', '.join(other)})" if other else "")),
        ("COST", cost_note),
        ("Brand-Categories", len(cards)),
        ("Checked against the portal", f"{equal:,} of {checked:,} prices equal within Rs 1"),
        ("TP", f"typed by hand where it differs from OG TP, else COST x {MARKUP:g} (OG TP)"),
        ("Styles without COST (SKU not in the cost sheet)", no_cost),
        ("Return % of new styles", default_returns),
        ("Return fee", rate_card_name),
        ("Anchors corrected by the portal's live quote", f"{loose:,} not enforced yet (Cap in force No (portal)), "
                                                         f"{lowered:,} cap lowered (Yes (portal))"),
        ("Settlement on Myntra", "the portal's live quote of each style with an anchor or a TP event, at its List Price"),
        ("Incentive anchors / TP events", f"{len(book.anchors):,} / {len(book.events):,}" if not no_recs else
         f"NOT IN THIS WORKBOOK: {no_recs}; prices are the plain rate card with the incentive"),
        ("Last workbook", "kept the owner's columns" if old_path else "none on Drive: first build"),
        *(("Left out: " + k, v) for k, v in sorted(missing.items())),
    ]
    stats = {"styles": len(rows), "cards": len(cards), "checked": checked, "equal": equal, "missing": missing,
             "no_cost": no_cost, "no_tp": sum(1 for r in rows if not r.tp), "no_recs": no_recs}
    return book, stats


def upload(path: Path) -> str:
    from ..core.drive import DriveFile, agent_folder
    folder = agent_folder(*FOLDER, create=True)
    return DriveFile(folder.put(path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")).url


def run(args) -> int:
    today = date.today()
    out = output_dir("myntra-calc")
    accounts = [a.strip().upper() for a in args.accounts.split(",")] if args.accounts else list(ACCOUNTS)
    unknown = [a for a in accounts if a not in ACCOUNTS]
    if unknown:
        raise ValueError(f"unknown Myntra account {', '.join(unknown)} (known: {', '.join(ACCOUNTS)})")
    ms_rows = master(out / "cache")
    cost = costs(out / "cache")
    fees_cache: dict = {}
    lines, failed = [f"🧮 <b>Myntra calculator · {today:%d %b}</b>"], []
    for account in accounts:
        try:
            book, st = build(account, today, fees_cache, ms_rows, cost, out / "cache" / account)
            path = W.write(out / file_name(account), book)
            link = "" if args.no_upload else upload(path)
            name = f'<a href="{link}">{account}</a>' if link else account
            lines.append(f"{name}: {st['styles']:,} styles, {st['cards']} Brand-Categories; portal check "
                         f"{st['equal']:,}/{st['checked']:,} equal" + (f"; {st['no_tp']:,} without TP (no COST)" if st["no_tp"] else ""))
            if st["no_recs"]:
                lines.append(f"  ⚠️ {telegram.esc(st['no_recs'])}: incentive anchors / TP events not applied")
            if st["missing"]:
                lines.append("  Left out: " + telegram.esc(", ".join(sorted(st["missing"]))))
        except Exception as exc:  # noqa: BLE001 - one account's failure leaves the others' workbooks
            log.exception("%s failed", account)
            failed.append(account)
            lines.append(f"❌ {account}: {telegram.esc(str(exc)[:300])} (its Drive workbook is unchanged)")
    text = "\n".join(lines)
    if args.no_telegram:
        print(text)
    else:
        telegram.send(text)
    return 1 if failed else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="run.py myntra-calc", description="Myntra TP / SP calculator per account (2 AM daily)")
    p.add_argument("--accounts", default="", help="e.g. MAIN,DBCC (default: every Myntra account)")
    p.add_argument("--no-upload", action="store_true", help="keep the workbooks in output/, do not put them on Drive")
    p.add_argument("--no-telegram", action="store_true", help="print the report instead of sending it")
    return run_bot("Myntra calculator", p, run, argv)
