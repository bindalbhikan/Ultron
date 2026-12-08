"""Myntra calculator: the rate card terms in the portal's shape give the portal's own settlement (8 Dec 2026)."""
from datetime import date, datetime

from ultron.workings.myntra_calc import model as M
from ultron.workings.myntra_calc import pipeline as P
from ultron.workings.myntra_calc import workbook as W

# Fashfun Co-Ords (MAIN), Rate Cards > Search, 8 Dec 2026
TERMS = {
    "commission": {"startedOn": "2026-10-28", "endedOn": "2027-03-30", "commissionSlab": [
        {"commission": 4.72, "lowerLimit": 0, "upperLimit": 300}, {"commission": 7.08, "lowerLimit": 300, "upperLimit": 500},
        {"commission": 12.98, "lowerLimit": 500, "upperLimit": 700}]},
    "fixedfee": {"startedOn": "2026-12-04", "endedOn": "2026-12-20", "fixedFee": [
        {"start": 0, "end": 250, "value": 35, "incentiveValue": 10}, {"start": 250, "end": 450, "value": 43, "incentiveValue": 13},
        {"start": 450, "end": 10_000_000, "value": 61, "incentiveValue": 25}]},
    "sellermarketing": {"startedOn": "2025-04-01", "endedOn": "2999-12-31", "contributionPercentage": 3,
                        "contributionBasis": "GMV", "brandType": "EXTERNAL"},
}
FEES = M.ReturnFees([(1, 1, "Level 1", (80.0, 90.0, 100.0))], (120.0, 130.0, 140.0))


def card() -> M.Card:
    return P.card_of("Fashfun", "Co-Ords", {"gender": "WOMEN", "articleLevel": "34"}, TERMS, [(0, 65.0)], FEES)


def test_card_from_terms_settles_like_the_portal():
    c = card()
    assert (c.gender, c.level, c.royalty, c.marketing) == ("Women", 34, 0.0, 0.03)
    assert c.terms["Seller marketing"] == (date(2025, 4, 1), None)
    # the portal's calculator, style id 1, List Price 500: GT 65, settlement 368.80
    assert round(M.settlement(M.Style(c), 500), 2) == 368.80


def test_anchor_caps_the_incentive_only_while_enforced():
    c = card()
    a = M.Anchor(7, 300.0, 0.5, False, "2026-12-08")
    s = M.Style(c, a)
    M.set_anchor(s, M.Grid.of([c]))
    above = a.max_lp + 20
    assert M.rates(s, above)[0] == "STANDARD"
    a.enforced = False
    assert M.rates(s, above)[0] == "INCENTIVE"


def test_style_list_price_uses_the_discount_running_today():
    csv = ("BRAND NAME,ARTICLE TYPE,STYLE ID,MRP,DISCOUNT %,Rs. DISCOUNT,START DATE (DD/MM/YYYY),END DATE (DD/MM/YYYY)\n"
           "Fashfun,Co-Ords,1,1999.0,,983,04/12/2026,16/12/2026\n"
           "Fashfun,Co-Ords,2,1000.0,,100,01/11/2026,02/11/2026\n").encode()
    df = P.style_list(csv, date(2026, 12, 8))
    assert df["LIST PRICE"].to_list() == [1016.0, 1000.0]


def test_workbook_writes(tmp_path):
    c = card()
    e = M.Event(2, 400.0, datetime(2026, 12, 4), datetime(2026, 12, 20), "All", True, 0.0, 31.0)
    rows = [W.Row(1, M.Style(c), sku="A", cost=300.0, tp=366.0, cost_tp=366.0, returns=0.3, price=740.0),
            W.Row(2, M.Style(c, event=e), tp=None, returns=0.3, price=500.0)]
    c.styles = 2
    book = W.Book("MAIN", 19170, datetime(2026, 12, 8, 2), rows, [c], [e], [], FEES.table(), 0.3, 1.22)
    path = W.write(tmp_path / "MAIN SELLER ID 19170.xlsx", book)
    assert path.stat().st_size > 10_000


def test_no_cost_is_na_never_zero(tmp_path):
    from python_calamine import CalamineWorkbook
    c = card()
    c.styles = 1
    book = W.Book("MAIN", 19170, datetime(2026, 12, 8, 2), [W.Row(1, M.Style(c), sku="X", returns=0.3, price=740.0)], [c],
                  [], [], FEES.table(), 0.3, 1.22)
    rows = CalamineWorkbook.from_path(str(W.write(tmp_path / "x.xlsx", book))).get_sheet_by_name("TP TO SP").to_python()
    head, row = rows[0], rows[1]
    assert [row[head.index(k)] for k in ("COST", "OG TP", "TP")] == ["NA", "NA", "NA"]
