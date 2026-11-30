from datetime import date

from ultron.workings.sale.returns import portal_block, returns_by_day

D1, D2 = date(2026, 11, 2), date(2026, 11, 3)
ROWS = [
    ["DATE", "PORTAL", "COUNT", "OTP", "STATUS", "Name", ""],
    ["02-11-2026", "Myntra_Main_TLPL_FL", "83", "1", "PICKUP", "A", ""],   # a pickup never counts
    ["02-11-2026", "Myntra_Main_TLPL_FL", "31", "1", "RETURN", "A", ""],
    ["02-11-2026", "Myntra_DBCC_MMRJ_EK", "17", "1", "RETURN", "A", ""],
    ["02-11-2026", "Ajio Bluedart", "7", "NO OTP", "RETURN", "A", ""],
    ["02-11-2026", "Ajio_Shadowfax", "38", "1", "RETURN", "A", ""],
    ["02-11-2026", "Amazon", "4", "1", "RETURN", "A", ""],
    ["02-11-2026", "NYKAA_BLUEDART", "1", "1", "RETURN", "A", ""],
    ["02-11-2026", "Flipkart", "", "1", "RETURN", "A", ""],              # COUNT not typed yet
    ["02-11-2026", "Flipkart", "186", "1", "RETURN", "A", "JITU"],
    ["02-11-2026", "Shopsy_X", "2", "1", "RETURN", "A", ""],
    ["03-11-2026", "Meesho_Valmo", "12", "1", "RETURN", "A", ""],
    ["04-11-2026", "Meesho_Valmo", "5", "1", "RETURN", "A", ""],         # outside the report days
]


def test_portal_block():
    assert portal_block("Myntra_FF X MUR CC_BOAT_FL") == "MYNTRA"
    assert portal_block("Ajio Bluedart") == "AJIO B2C"
    assert portal_block("Amazon") == "AZ/FX/FBA"
    assert portal_block("Unknown_X") is None


def test_returns_by_day():
    values, notes = returns_by_day(ROWS, [D1, D2])
    assert values == {(D1, "MYNTRA"): 48, (D1, "AJIO B2C"): 45, (D1, "AZ/FX/FBA"): 4, (D1, "NYKAA"): 1,
                      (D2, "MEESHO"): 12}
    assert (D1, "FLIPKART") not in values          # a blank COUNT leaves the day out, never a part sum
    assert any("02 Nov FLIPKART" in n for n in notes)
    assert any("Shopsy_X" in n for n in notes)
