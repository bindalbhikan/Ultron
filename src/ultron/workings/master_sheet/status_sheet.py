"""The owner's Google Sheet ACTIVE INACTIVE SHEET (STATUS_SHEET_ID), read each run (owner, 3 Dec 2026): its FABRIC CODE tab
is the workbook's FABRIC CODE sheet, and its ACTIVE / INACTIVE / PERMANENT INACTIVE tabs give MASTER DATA's last column,
STATUS. Read only. A copy is kept in AGENT WORK/MASTER SHEET; when Google or a tab cannot be read that copy is used and
Telegram says so, and without a copy the run fails with nothing written."""
from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from python_calamine import CalamineWorkbook

from ..core.config import required
from . import legacy as L

log = logging.getLogger("bindal.master_sheet")

FILE = "ACTIVE INACTIVE SHEET.xlsx"
FABRIC = "FABRIC CODE"
SHORT = 0.7
FABRIC_COLUMNS = ["SKU", "FABRCI CODE"]          # the owner's heading, as the tool reads it
STATUSES = ("ACTIVE", "INACTIVE", "PERMANENT INACTIVE")        # a SKU in two tabs: the first of these


def _key(value) -> str:
    return L.text(value).upper()


def parse(path: Path) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """(SKU -> fabric code, SKU -> status, SKUs in two status tabs). Raises when a tab or its SKU column is missing, or
    the fabric codes, or all statuses, are empty."""
    tabs = {}
    with CalamineWorkbook.from_path(str(path)) as wb:
        for name in (FABRIC, *STATUSES):
            if name not in wb.sheet_names:
                raise ValueError(f"no {name} tab")
            rows = wb.get_sheet_by_name(name).to_python(skip_empty_area=False)
            head = [_key(v) for v in rows[0]] if rows else []
            if "SKU" not in head:
                raise ValueError(f"no SKU column in {name}")
            tabs[name] = (head, rows[1:])
    head, rows = tabs[FABRIC]
    code = next((head.index(h) for h in ("FABRCI CODE", "FABRIC CODE") if h in head), None)
    if code is None:
        raise ValueError(f"no fabric code column in {FABRIC}")
    fabric = {_key(r[head.index("SKU")]): L.text(r[code]) for r in rows
              if _key(r[head.index("SKU")]) and L.text(r[code]) and not L.text(r[code]).startswith("#")}
    status: dict[str, str] = {}
    twice = []
    for name in STATUSES:
        head, rows = tabs[name]
        for sku in dict.fromkeys(_key(r[head.index("SKU")]) for r in rows):
            if sku and not sku.startswith("#"):
                if sku in status:
                    twice.append(sku)
                status.setdefault(sku, name)
    if not fabric or not status:
        raise ValueError("empty")
    return fabric, status, twice


def being_edited(new: tuple[int, int], before: tuple[int, int], modified: str, now: datetime) -> bool:
    """The sheet holds far fewer fabric codes or statuses than before and was changed within the hour: a tab cleared to
    paste a new list (3 Dec 2026: 1 of 1,206 codes was read). One left so for longer is meant."""
    short = any(n < SHORT * b for n, b in zip(new, before, strict=True))
    return short and now - datetime.fromisoformat(modified.replace("Z", "+00:00")) < timedelta(hours=1)


def read(work: Path, folder, notes: list[str], save: bool, known_codes: int = 0) -> tuple[dict[str, str], dict[str, str]]:
    """(fabric codes, statuses) from Google, else from the copy in folder (AGENT WORK/MASTER SHEET). known_codes: the
    workbook's own fabric codes, what a first run without a copy is measured against."""
    from ..core.drive import XLSX, DriveFile
    path = work / FILE
    copy = folder.download(FILE, work / "copy" / FILE)
    last = parse(copy) if copy else None
    try:
        sheet = DriveFile(required("STATUS_SHEET_ID"), folder.http)
        path.write_bytes(sheet.export_xlsx())
        fabric, status, twice = parse(path)
        before = (len(last[0]), len(last[1])) if last else (known_codes, 0)
        if being_edited((len(fabric), len(status)), before, sheet.metadata()["modifiedTime"], datetime.now(timezone.utc)):
            raise ValueError(f"being edited: {len(fabric):,} fabric codes and {len(status):,} statuses, "
                             f"before {before[0]:,} and {before[1]:,}")
    except Exception as exc:  # noqa: BLE001 - the last copy counts
        reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        log.warning("ACTIVE INACTIVE SHEET not used: %s", reason)
        if last is None:
            raise RuntimeError(f"ACTIVE INACTIVE SHEET not used ({reason}) and no copy of it on Drive (nothing written)") from exc
        fabric, status, twice = last
        notes.append(f"⚠️ ACTIVE INACTIVE SHEET not used ({reason}): its last copy used")
    else:
        if save:
            try:
                folder.put(path, XLSX)
            except Exception as exc:  # noqa: BLE001 - the run itself has the fresh sheet
                notes.append(f"⚠️ {FILE} copy not saved: {type(exc).__name__}")
    if twice:
        notes.append(f"⚠️ In two status tabs (ACTIVE first, then INACTIVE): {', '.join(twice[:10])}"
                     + (f" +{len(twice) - 10}" if len(twice) > 10 else ""))
    log.info("ACTIVE INACTIVE SHEET: %d fabric codes, %s", len(fabric), dict(Counter(status.values())))
    return fabric, status


def fabric_sheet(sheets, fabric: dict[str, str]):
    """The owner's sheets with FABRIC CODE from the Google Sheet. A SKU only the workbook has keeps its code, at the end."""
    out, old, at = [], [], len(sheets)
    for i, (name, headers, rows, merges) in enumerate(sheets):
        if name != FABRIC:
            out.append((name, headers, rows, merges))
            continue
        at = i
        rows = [list(r) for r in rows]
        for (r0, c0), (r1, c1) in merges:           # 0-based, the header is row 0
            for r in range(max(r0, 1), r1 + 1):
                for c in range(c0, c1 + 1):
                    rows[r - 1][c] = rows[max(r0, 1) - 1][c0]
        head = [_key(h) for h in headers]
        sku, code = head.index("SKU"), next(head.index(h) for h in ("FABRCI CODE", "FABRIC CODE") if h in head)
        old = [[_key(r[sku]), L.text(r[code])] for r in rows if _key(r[sku]) not in fabric and _key(r[sku]) and L.text(r[code])]
    out.insert(at, (FABRIC, list(FABRIC_COLUMNS), [[k, v] for k, v in fabric.items()] + old, []))
    return out, len(old)


def statuses_of(rows: list[list], status: dict[str, str]) -> list[str]:
    """STATUS per MASTER DATA row: of its MY SKU, else of its MASTER STYLE CODE; blank when in no tab."""
    my, final_my = L.MASTER_COLUMNS.index("MY SKU"), L.MASTER_COLUMNS.index("FINAL MY SKU")
    return [status.get(_key(r[my])) or status.get(_key(r[final_my]), "") for r in rows]
