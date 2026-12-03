"""The portal files the MasterSheet run fetches itself, fresh each run (owner, 3 Dec 2026), in place of the owner's
copies in PORTAL SHEET: Flipkart's listings of every state, and each Myntra account's listings report. Only the run's
own input/ folder changes. A portal that fails keeps the PORTAL SHEET copy, and Telegram names it."""
from __future__ import annotations

import logging
from datetime import date, timedelta
from pathlib import Path

from ..core import clients
from ..core.myntra_listings import listings_report
from ..core.xlsx import write_sheets
from ..portals.flipkart import STATES
from ..portals.myntra import ACCOUNTS

log = logging.getLogger("bindal.master_sheet")

FLIPKART_FILE = "FLIPKART-LISTINGS.xls"     # the name's .xls is what the tool tells a Flipkart file by
FLIPKART_COLUMNS = {"Product Title": "title", "Seller SKU Id": "sku_id", "Flipkart Serial Number": "product_id",
                    "Listing ID": "listing_id"}


def write_flipkart(path: Path, listings: list[dict]) -> Path:
    """Seller Hub's listing file as the tool reads it: the header, a row of help text, then the listings."""
    headers = [*FLIPKART_COLUMNS, "Listing Status"]
    rows = [[x.get(k) for k in FLIPKART_COLUMNS.values()] + [STATES.get(x.get("internal_state"), x.get("internal_state"))]
            for x in listings]
    return write_sheets(path, [("Listings", headers, [[""] * (len(headers) - 1) + ["-"], *rows])])


def flipkart(folder: Path) -> str:
    """Every listing of every state, in place of the owner's FLIPKART-*.xls; what was read, for Telegram."""
    client = clients.flipkart()
    found: dict[str, dict] = {}
    for state in STATES:
        found.update((x["listing_id"], x) for x in client.listings(state))      # raises unless every one was read
    if not found:
        raise RuntimeError("no listings")
    new = write_flipkart(folder / "flipkart.part", list(found.values()))
    for old in folder.glob("FLIPKART-*.xls"):
        old.unlink()
    new.rename(folder / FLIPKART_FILE)
    return f"Flipkart {len(found):,}"


def myntra(account: str, folder: Path) -> str:
    made, data = listings_report(account, date.today() - timedelta(days=1), ask=False)
    (folder / f"MYNTRA-LISTING-{account}.csv").write_bytes(data)
    return f"Myntra {account} {made:%d %b}"


def refresh(folder: Path, notes: list[str]) -> list[str]:
    """Fetch them all into the run's input/ folder; what is fresh. A failed one goes to the notes."""
    fresh = []
    for name, fetch in [("Flipkart", lambda: flipkart(folder)),
                        *((f"Myntra {a}", lambda a=a: myntra(a, folder)) for a in ACCOUNTS)]:
        try:
            fresh.append(fetch())
        except Exception as exc:  # noqa: BLE001 - the PORTAL SHEET copy still counts
            log.warning("%s listings not fetched: %s", name, exc)
            notes.append(f"⚠️ {name} listings not fetched, PORTAL SHEET copy used: {str(exc)[:80]}")
    log.info("Fresh from the portals: %s", fresh)
    return fresh
