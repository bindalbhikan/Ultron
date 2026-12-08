# Myntra calculator — `python run.py myntra-calc`

**When**: 2:00 AM IST every day (`myntra-calc.yml`, started by the worker's cron, `SCHEDULE` in
`worker/src/worker.js`), after the 1 AM MasterSheet. By hand: `/mycalc` (every account) or `/mycalc MAIN,DBCC` on
Telegram, the Myntra menu button (🧮 Calculator), or the workflow (inputs `accounts`, `no_upload`). Reads only: no
price is changed on the portal.

**Result**: one workbook per Myntra account (`portals/myntra.py` `ACCOUNTS`: MAIN 19170, DBCC 32207, FMCC 35426,
EXIM 109704) in Drive AGENT WORK > MYNTRA > CALCULATOR, named `<ACCOUNT> SELLER ID <id>.xlsx` (replaced in place,
same link), and one Telegram message with the links. It is the owner's hand-run tool (PRICING/MYNTRA CAL V2,
`run.bat`) made automatic: same sheets and columns, nothing typed in by hand.

**Inputs** (all read fresh each run):

| What | From |
|---|---|
| live styles, List Price (MRP less the discount running today) | the portal's style list (`MyntraPortal.style_list`) |
| commission, fixed fee + incentive, seller marketing, with their terms | Rate Cards > Search (`/terms/search/v2/bulk`), one style view per brand + article type for the codes |
| GT per level | the portal's settlement calculator on style id 1 (no anchor), each GT edge found to the rupee |
| return fee per level | the Logistics & Other Charges Rate Card PDF in force (Charges and Policies) |
| incentive anchors, TP events | Pricing > Recommendations (`fetchRecommendationsFilter`) |
| SKU (MASTER STYLE CODE) | MasterSheet, any Myntra channel, by MYNTRA STYLE ID |
| COST | FINAL COST of the owner's cost sheet (AGENT WORK/COST SHEET MERGE WROKING/final_single_sheet.xlsx, Drive id `COST_SHEET_ID`) by MASTER STYLE CODE; unreadable: the MasterSheet's COST (the same costs, copied at 1 AM), named on the Summary |
| TP typed by hand, Return %, REMARK, 999 PRICE SET, LIQ TP, SP TO TP Remark | the last workbook on Drive, by style id |

**Brands** (owner, 8 Dec 2026): Fashfun, Murcia, DressBerry, all about you only; EXIM every brand. The brands
left out are named on the Summary.

Royalty 1 % only for Myntra's own brands (seller marketing term `brandType` INTERNAL), else 0.

**TP** of a style: the one typed by hand (a TP that differs from the last run's OG TP) is kept; otherwise
OG TP = COST × 1.22 (22 % margin on cost, owner). A style whose SKU is not in the cost sheet shows **NA** in COST,
OG TP and TP (owner, 8 Dec 2026: never blank or 0), unless a TP was typed; the Telegram message counts them. **Return %**: kept per style; a new style gets the account's most
common Return %.

**Pricing rules** (`myntra_calc/model.py`; the workbook's formulas are the same steps, checked cell for cell
against Excel's own recalculation, 8 Dec 2026):

1. a TP event running on the Pricing Date: its own commission and fee while the settlement is within its TP
   settlement. Two records of one event (same style, start, settlement, cohort): the latest counts.
2. the rate card less the fixed fee incentive while the List Price is within the style's anchor
   (Max List Price = Anchor Price × (1 + tolerance %)); a style without an anchor gets the incentive at any price.
3. the plain rate card.

**Checks against the portal** (on the Summary and in the Telegram message):

* every Brand-Category at 12 List Prices against the portal's own calculator (8 Dec 2026: 1,368 of 1,368 equal).
* Settlement on Myntra (SP TO TP): the portal's live quote of each style with an anchor or a TP event at its List
  Price. The recommendations' own "current settlement" can be days old, so it is not used. Where the live quote
  and the anchor disagree on the incentive, the quote wins (Style Anchor, Cap in force): **No (portal)** = the
  incentive is paid above Max List Price (an anchor re-issued that night, not enforced yet), so no cap;
  **Yes (portal)** = not paid below it, so Max List Price = List Price − 1. 8 Dec 2026: MAIN 1,253 of 1,256 and
  DBCC 716 of 716 styles equal within Rs 1; the 3 left are July TP windows the portal no longer applies.

**Known edge**: when a TP event's own rates are worse than the rate card, the lowest price that pays the TP can fall
inside the TP window; TP TO SP then shows a negative DELTA (1 of 2,469 MAIN styles, 8 Dec 2026).

**Failures**: an account that fails (no session, a portal error) is left out and named; its Drive workbook stays.
FMCC's login is refused by Pricing > Recommendations ("PartnerType or userId is null or invalid", 8 Dec 2026): its
workbook is built without anchors / TP events and says so on the Summary and in the message. A Brand-Category
without a commission or fixed fee term, or whose styles the portal does not know, is left out and named.

**Time**: about 15 minutes for the four accounts (MAIN 5, DBCC 4, FMCC 4, EXIM 1).
