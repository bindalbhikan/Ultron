# Myntra Ads (`advertising.myntra.com`, "Mint Advantage") — what the calls are for

Learned from the owner's capture of 8 Dec 2026 (home, product listing ads, campaigns, additional
reports, invoices, PLA credit, release orders, transaction log, users). Field-level detail of every
call: `api/spectrum-advertising-api.myntra.com.md`. Used by `myntra-ads` (`docs/bots/myntra-ads.md`, since 9 Dec 2026):
summary, report views, wallet, action cards; how a working uses them: `docs/PORTALS.md` (Myntra Ads).

## Login and account

- **Bots do not sign in** (9 Dec 2026): Myntra refused Patchright headless (HTTP/2 error) and the plain-HTTP login
  POST hung; the owner's cookies are used instead (`docs/PORTALS.md`). The steps below are how the browser signs in.

- UI `https://advertising.myntra.com/ad-user/...`, API `https://spectrum-advertising-api.myntra.com/api/...`.
- A separate Myntra ads login (one email login per brand ad account), **not** the partner portal
  session (`partnersapi.myntrainfo.com` cookies do not work here). Sign-in (capture of 9 Dec 2026,
  `api/accounts.myntra.com.md`): email + password, no OTP and no CAPTCHA seen, plain HTTP (no browser):
  1. `GET https://accounts.myntra.com/login?cidx=<ads app id>&pageRequested=https://advertising.myntra.com`
     (the ads app id starts `ads_myntra-`; the ads site sends the browser here).
  2. `GET /_next/data/<build id>/emaillogin.json?cidx&pageRequested` -> `pageProps: {cidx, state, appName,
     errorMessage}`. The build id changes with Myntra's releases: read it from the login page, never hard-code it.
  3. `POST /emaillogin?cidx&pageRequested` JSON `{email, password, cidx, state}` -> `{status: SUCCESS,
     body: {clientSide, redirectUrl}}`; a wrong password comes back in `errorMessage` / a non-SUCCESS status.
  4. Follow `redirectUrl` = `https://spectrum-advertising-api.myntra.com/api/user/login/mintadvantage?back&cidx&
     access_token&token_type&refresh_token`: it sets the ads session cookies, then every `/api/mint/...` call works.
- Session ended: any call answers HTTP 403 `{statusType: ERROR, statusMessage: "Forbidden:Unauthorized"}`
  (seen right after a logout) -> sign in again. `POST /api/user/logout/mintadvantage` (form `xsrf`) and
  `accounts.myntra.com/logout` sign out: never called by a bot. If a CAPTCHA or OTP ever appears, report it,
  never solve it (AGENTS.md).
- Every API call sends the login cookies plus headers `x-myntra-app-name: mintadvantage`,
  `ad-account-id`, `business-account-id`, `X-Requested-With`. The page URL carries the same two ids as
  `bAccountId` / `aAccountId` (business account `BA…`, ad account `AA…`; values stay in `.env`, not here).
- Ad account kind seen: `advertiserType BRAND`, `adAccountType NON_AGENCY`, `operationType SELF_SERVE`,
  a few `brandCodes`, features `product_targeting_banner`, `revenue-boost`.
- Answers are `{status: {statusCode, statusType, statusMessage}, data}`.

## Calls — all **Read** unless noted

| Call | What it gives |
|---|---|
| `POST /api/mint/reporting/getSummary` `{ad_account_id, date_filter}` | account totals for a date range (`overall_summary`: impressions, clicks, ctr, units_sold, total_revenue, overall_roi, total_budget_spend) and the same per day (`detailed_summary[]`), with `last_updated_engagement_metrics` / `last_updated_revenue_metrics` (data freshness). |
| `POST /api/mint/reporting/getReport` `{ad_account_id, date_filter, report_view, pagination_context, sorting}` | the PLA tables. `report_view`: `REPORT_VIEW_CAMPAIGN_VIEW_UNSPECIFIED` (per campaign), `REPORT_VIEW_DAILY_VIEW` (per day), `REPORT_VIEW_PLACEMENT_VIEW` (per placement), `REPORT_VIEW_ADGROUP_VIEW` (per ad group of a campaign), `REPORT_VIEW_STYLE_VIEW` (per style of an ad group: `product_id` = Myntra style id, `product_name`). Every row has `campaign_metrics`: `budget_metrics` (total_budget, budget_spend, budget_remaining, budget_consumed), `performance_metrics` (impressions, clicks, ctr, cvr, avg_cpc), `revenue_metrics` (units_sold, revenue, roi). |
| `POST /api/mint/reporting/generateAdditionalReport` | **Makes a file** (no change to ads): asks for a downloadable report for a date range. `seller_report_type`: `REPORT_TYPE_CONSOLIDATED_PRODUCT_REPORT`, `REPORT_TYPE_CONSOLIDATED_DAILY_DYNAMIC_BIDDING_REPORT`, `REPORT_TYPE_CONSOLIDATED_PLACEMENT_LEVEL_DYNAMIC_BIDDING_REPORT`, `REPORT_TYPE_KEYWORD_TARGETING_KEYWORD_REPORT`, `REPORT_TYPE_KEYWORD_TARGETING_SEARCH_TERM_REPORT`, `REPORT_TYPE_PRODUCT_TARGETING_REPORT`, `REPORT_TYPE_PLATFORM_LEVEL_TOP_SEARCH_TERMS`. |
| `POST /api/mint/reporting/getAdditionalReport` | the requested reports (`report_id`, type, `report_status`, range, `created_on`): reuse one that already covers the range before asking again (same rule as the partner portal reports). |
| `POST /api/mint/reporting/getReportDownloadUrl` `{report_id}` | a signed link (Azure blob `lgpmonetisation…/adwiser/seller-reports/…`) to the file. The file's columns are not in the capture (body not kept): read the first download to learn them. |
| `POST /api/mint/campaign-catalog/getCampaignDetails` | every campaign: name, id, `campaign_type` (PLA), `campaign_status` (LIVE, DAILY_BUDGET_MET, CAMPAIGN_EXPIRED, ABORTED), dates, `budget_details`, `effective_budget`, `fund_allocation_type` (MANUAL / AUTOMATIC), `is_settled`. |
| `POST /api/mint/campaign-catalog/getAdgroupDetails` | ad groups of a campaign: status, dates, `bid_type`, `cpc`, `placementBids`, `daily_limit`, `budget_pacing_type`, `targeting`, `targeted_keywords`, `targeted_style_ids`, `selected_products_count`. |
| `POST /api/mint/campaign-catalog/getAdGroupStyles` | the styles in an ad group (`selected_styles`, `is_selected`). |
| `POST /api/mint/campaign-catalog/getBrandAndCategoryTree` | brands and article-type tree the account may advertise. |
| `GET /api/mint/accounts/getAdAccountSummary`, `GET /api/mint/getWalletSummary` | wallet: `wallet_balance` / `ro_balance` (paid release orders), `fc_balance` (free PLA credit), live campaign count. |
| `POST /api/mint/getFundDetails` | funds: release orders (RO, paid) and PLA credits (FC, free), status, budget, dates. |
| `POST /api/mint/getTransactionLogs` | wallet ledger: `transaction_type` ADDED / BLOCKED / RELEASED, CREDIT / DEBIT, fund type RO / FC, campaign, timestamp, amount. |
| `POST /api/mint/campaign-catalog/getInvoices`, `getInvoiceDownloadUrl` | ad invoices per month (invoice number, RO number, brand, amount) and the PDF link. |
| `POST /api/mint/khabri/getActionCards` | Myntra's suggestions, e.g. "Styles are not serving in ads", "Low ad group daily budget limit", "Start Keyword Targeting Campaign". |
| `GET /api/mint/accounts/ad-account/details`, `business-account/details`, `brand-list`, `POST menu-account-list`, `GET users/list` | account, brands, business accounts the login can open, team users. |

Placements seen: Top of Search, Rest of Search, Home, PDP, Top of Search MNow, Rest of Search MNow.

**Changes** (never called without the owner's approval and a working built for it): creating or
editing a campaign / ad group / bid / budget (`/ad-user/manage-campaign/create`; the save calls were
not in this capture).

## Reports these calls make possible (1-3 built in `myntra-ads`, 4-5 open — `docs/plan.md` W9)

1. **Daily ads summary** (getSummary per day): spend, revenue, ROI, units, CTR, CPC per brand account,
   yesterday vs 7-day average; alert on ROI drop or spend with no sale.
2. **Style-wise ads P&L** (STYLE_VIEW / consolidated product report, joined to the MasterSheet by
   style id): spend vs ad revenue per style; styles that burn budget with ROI under a cut-off = pause
   list; styles with high ROI = add budget. Ad revenue vs the style's real sale (`portal-sale`) shows
   how much of the sale is bought.
3. **Campaign health**: campaigns DAILY_BUDGET_MET early in the day (losing reach), expired / aborted,
   low budget left; plus Myntra's action cards ("styles not serving").
4. **Placement and keyword report**: which placement / search term earns, negative-keyword candidates.
   Placements are built (PLACEMENTS sheet). Keywords wait: on 10 Dec 2026 every ad group was
   `ad_group_targeting_type` "Auto Targeting" (ADGROUP_VIEW row), so there is no keyword data yet.
   `getAdditionalReport` with only `ad_account_id` answers "Invalid GetDownloadHistoryRequest" (body unknown).
5. **Wallet and invoices** (M2 side): RO / PLA credit balance, ledger, monthly ad invoices for TACoS
   (ad spend / total sale) in the MIS.
