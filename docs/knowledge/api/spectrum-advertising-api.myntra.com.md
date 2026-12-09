# API calls seen on `spectrum-advertising-api.myntra.com`

What each call is for, and what is safe to do with it, is in
the portal's page in `docs/knowledge/`. Calls that change something (POST / PUT that
save, approve, raise or push) are never made by the agent without the owner's approval.

<!-- AUTO:catalogue -->
Generated 09 Dec 2026 by `scripts/knowledge/learn_netcap.py` from myntra ads overview.json, netcap-tab-2026-12-09T12-05-21-455Z.json. Names only, no values.

### `GET /api/boot/mintadvantage`

- seen 3x, status 200, from page `/`, `/ad-user/home`
- answer: `{__version, device: {isMobile, isDesktop}, baseUrl, config: {}, isStatsDEnabled, isBrowserStatsDEnabled, isPageLoadStatsDEnabled, isZipkinEnabled, zipkinBaseUrl, cidx, switches: {unity: {context.poll.interval, bootcall.ttl: {babylon}}, partnerportalui: {sellerCurationTilesEnabled, apps.status: {screens: {…}, roles: {…}, limits: {…}, message}, returns.batchsize, sellerOrders.cmsApiBatchSize, returns.rtoStatus: {RTO_INITIATED, RTO_CONFIRMED, RTO_IN_TRANSIT, RECEIVED_IN_REGIONAL_HANDOVER_CENTER, RECEIVED_AT_RETURNS_PROCESSING_CENTER, RTO_DISPATCHED, RECEIVED_IN_RETURNS_HUB, READY_FOR_PICKUP_BY_SELLER, DELIVERED_TO_SELLER / DELIVERED_TO_VENDOR, RTO_LOST / LOST_IN_RETURNS_HUB}, returns.customerReturnStatus: {RECEIVED_AT_RETURNS_PROCESSING_CENTER, ON_HOLD_WITH_RETURN_PROCESSING_CENTER, APPROVED_`
- in the code: not used yet

### `GET /api/mint/accounts/ad-account/details`

- seen 11x, status 200, from page `/ad-user/account-details`, `/ad-user/additional-reports`, `/ad-user/home`
- query: `adAccountId`, `enrichPartnerDetails`
- answer: `{status: {statusCode, statusMessage, statusType, totalCount}, data: {adAccountId, accountName, advertiserType, adAccountType, businessEntity, operationType, brandCodes: […], featuresList: […]}}`
- in the code: not used yet

### `GET /api/mint/accounts/brand-list`

- seen 5x, status 200, from page `/ad-user/account-details`, `/ad-user/additional-reports`, `/ad-user/invoices`
- in the code: not used yet

### `GET /api/mint/accounts/business-account/details`

- seen 6x, status 200, from page `/ad-user/home`, `/ad-user/release-orders`
- query: `businessAccountId`
- answer: `{status: {statusCode, statusMessage, statusType, totalCount}, data: {businessAccountId, businessAccountName, partnerAccountDetails: {addresses: [{…}], partnerContactPersons: [{…}], kycDocuments: [{…}]}, businessEntity}}`
- in the code: not used yet

### `GET /api/mint/accounts/getAdAccountSummary`

- seen 10x, status 200, from page `/ad-user/home`, `/ad-user/release-orders`
- query: `ad_account_id`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {profiles: [{type, value}], fc_balance, wallet_balance, fc_total_amount, campaign_count, live_campaign_count}}`
- in the code: not used yet

### `POST /api/mint/accounts/menu-account-list`

- seen 3x, status 200, from page `/ad-user/home`
- body: `{accountIds}`
- answer: `{status: {statusCode, statusMessage, statusType, totalCount}, data: {totalRecords, totalPages, pageNumber, records: [{businessAccountId, status, accountName, adFormats: […], createdAt, updatedAt, createdBy, updatedBy, adAccounts: [{…}]}], first, last, empty}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getAdGroupStyles`

- seen 2x, status 200, from page `/ad-user/manage-campaign/{id}/{id}`
- body: `{entity_filter: [{field, operator, values: […]}], search_spec: […], pagination_context: {page_number, page_size}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {ad_group_style_details: [{selected_styles: {…}, is_selected}], total_records}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getAdgroupDetails`

- seen 4x, status 200, from page `/ad-user/manage-campaign/{id}`, `/ad-user/manage-campaign/{id}/{id}`
- body: `{payload: {entity_filter: [{field, operator, values: […]}], pagination_context: {page_number, page_size}, sort_by: [{field, direction}], search_spec: [{searchable_fields: […], search_term, exact_match}]}, metadata: {ad_account_id, business_account_id, network_account_id}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {ad_group_details: [{actions_allowed: […], targeted_keywords: […], placementBids: [{…}], targeted_style_ids: […], bid_type, ad_group_name, _ad_group_name, ad_group_id, _ad_group_id, ad_group_status, _ad_group_status, created_on, _created_on, created_by, _created_by, start_date, _start_date, end_date, _end_date, targeting, _targeting, budget_pacing_type, _budget_pacing_type, daily_limit, _daily_limit, ad_group_budget: {…}, _ad_group_budget, cpc, _cpc, selected_products_count, _selected_products_count, campaign_id, _campaign_id, is_campaign_settled, _is_campaign_settled, objective_type, _objective_type, features: {…}, _features}], total_records, total_pages}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getBrandAndCategoryTree`

- seen 2x, status 200, from page `/ad-user/invoices`, `/ad-user/manage-campaign/create`
- body: `{applied_filters: [{field_name, field_values: […], filter_operator}], include_category_tree}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {category_tree: {Accessories: {Jewellery: {…}, Scarves: {…}, Watches: {…}, Socks: {…}, Sports Accessories: {…}, Accessories: {…}, Wallets: {…}, Bags: {…}, Gloves: {…}, Stoles: {…}, Headwear: {…}, Belts: {…}, Eyewear: {…}}, Apparel: {Bottomwear: {…}, Loungewear and Nightwear: {…}, Topwear: {…}, Dress: {…}, Apparel Set: {…}, Innerwear: {…}}, Personal Care: {Fragrance: {…}}, Footwear: {Sandal: {…}, Flip Flops: {…}, Shoes: {…}}}, brand_codes: […]}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getCampaignDetails`

- seen 12x, status 200, from page `/ad-user/manage-campaign`, `/ad-user/manage-campaign/{id}`, `/ad-user/product-listing-ads`
- body: `{payload: {entity_filter: [{field, operator, values: […]}], pagination_context: {page_number, page_size}, sort_by: [{field, direction}]}, metadata: {ad_account_id}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {campaign_entries: [{actions_allowed: […], campaign_name, _campaign_name, campaign_id, _campaign_id, campaign_type, _campaign_type, campaign_status, _campaign_status, start_date, _start_date, end_date, _end_date, ad_account_details: {…}, _ad_account_details, updated_on, _updated_on, created_by, _created_by, budget_details: {…}, _budget_details, fund_allocation_type, _fund_allocation_type, created_on, _created_on, number_of_funds, _number_of_funds, business_account_details: {…}, _business_account_details, is_settled, _is_settled, effective_budget, _effective_budget}], total_records, total_pages}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getInvoiceDownloadUrl`

- seen 2x, status 200, from page `/ad-user/invoices`
- body: `{payload: {ad_account_id, type, invoice_id}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {type, signed_url, parts: […], total_invoice_count, expires_at_ms}}`
- in the code: not used yet

### `POST /api/mint/campaign-catalog/getInvoices`

- seen 3x, status 200, from page `/ad-user/invoices`
- body: `{payload: {ad_account_id, entity_filter: [{field, operator, values: […]}], pagination_context: {page_number, page_size}, sort_by: [{field, direction}]}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {rows: [{invoice_number, ro_number, brand_name, bu_name, invoice_date_ms, invoice_month, invoice_amount}], total_records, total_pages}}`
- in the code: not used yet

### `POST /api/mint/getFundDetails`

- seen 7x, status 200, from page `/ad-user/pla-credit`, `/ad-user/pla-credit/{id}`, `/ad-user/release-orders`
- body: `{payload: {entity_filter: [{field, operator, values: […]}], pagination_context: {page_number, page_size}}, metadata: {ad_account_id, business_account_id, network_account_id}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {fund_entries: [{ro_entry: {…}, fund_name, fund_id, start_date, end_date, created_by, created_on, fund_status, fund_type, ad_account_details: {…}, business_account_details: {…}, budget_details: {…}, fund_source}], total_records, total_pages}}`
- in the code: not used yet

### `POST /api/mint/getTransactionLogs`

- seen 4x, status 200, from page `/ad-user/transaction-log`
- body: `{metadata: {ad_account_id}, pagination_context: {page_number, page_size}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {transactions: [{transaction_id, transaction_amount, transaction_type, campaign_id, campaign_name, fund_id, fund_name, timestamp, fund_type, type}], total_records}}`
- in the code: not used yet

### `GET /api/mint/getWalletSummary`

- seen 4x, status 200, 403, from page `/ad-user/home`
- query: `ad_account_id`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {ro_balance, fc_balance, live_ro_number, transactions_count, live_fc_count}}`
- in the code: not used yet

### `POST /api/mint/khabri/getActionCards`

- seen 4x, status 200, from page `/ad-user/home`
- body: `{ad_account_id, pagination: {page, size}, filter: {insightIds: […]}}`
- answer: `{status: {statusType, statusCode, statusMessage}, data: {cards: [{id, insightId, entityType, entityId, tag, title, description, ctaText, topicTags: […], renderType, createdAt}], page, size, totalCount, pillLabels: {aggregatedTags: [{…}], topicTags: [{…}]}}}`
- in the code: not used yet

### `POST /api/mint/reporting/generateAdditionalReport`

- seen 8x, status 200, from page `/ad-user/additional-reports`
- body: `{ad_account_id, business_account_id, date_filter: {start_date, end_date}, seller_report_type, entity_filter: […]}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {status: {status_type, success: {code, message}, _success}}}`
- in the code: not used yet

### `POST /api/mint/reporting/getAdditionalReport`

- seen 10x, status 200, from page `/ad-user/additional-reports`
- body: `{ad_account_id, business_account_id, pagination_context: {page_number, page_size}, sort_by: [{field, direction}]}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {report_entities: [{entity_filter: […], seller_report_type, report_id, report_status, start_date, end_date, created_on}], status: {status_type, success: {code, message}, _success}, total_records, total_pages}}`
- in the code: not used yet

### `POST /api/mint/reporting/getReport`

- seen 17x, status 200, from page `/ad-user/product-listing-ads`, `/ad-user/product-listing-ads/{id}`, `/ad-user/product-listing-ads/{id}/{id}`
- body: `{ad_account_id, pagination_context: {page_number, page_size}, date_filter: {start_date, end_date}, report_view, sorting: [{field, direction}]}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {status: {status_type, success: {code, message}, _success}, total_records, total_pages, ad_account_level_report: {campaign_report: [{…}], daily_report: […], placement_report: […]}, report_data}}`
- in the code: not used yet

### `POST /api/mint/reporting/getReportDownloadUrl`

- seen 2x, status 200, from page `/ad-user/additional-reports`
- body: `{ad_account_id, report_id, business_account_id}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {status: {status_type, success: {code, message}, _success}, url}}`
- in the code: not used yet

### `POST /api/mint/reporting/getSummary`

- seen 11x, status 200, from page `/ad-user/home`, `/ad-user/product-listing-ads`, `/ad-user/product-listing-ads/{id}`
- body: `{ad_account_id, date_filter: {start_date, end_date}}`
- answer: `{status: {statusCode, statusType, statusMessage}, data: {detailed_summary: [{date, reporting_metrics: {…}}], status: {status_type, success: {code, message}, _success}, overall_summary: {impressions, clicks, ctr, units_sold, total_revenue, overall_roi, total_budget_spend}, last_updated_engagement_metrics, last_updated_revenue_metrics}}`
- in the code: not used yet

### `GET /api/mint/users/list`

- seen 1x, status 200, from page `/ad-user/manage-users`
- query: `accountId`, `pageSize`
- answer: `{status: {statusCode, statusMessage, statusType}, data: {totalRecords, totalPages, pageNumber, records: [{uidx, role, invitedOn, email, userName}], first, last, empty}}`
- in the code: not used yet

### `POST /api/user/logout/mintadvantage`

- seen 1x, status ?, from page `/ad-user/home`
- query: `pageRequested`
- body: `{xsrf}`
- in the code: not used yet
<!-- /AUTO:catalogue -->

## Notes (by hand)

- What each call is for, the report types and the report ideas: `docs/knowledge/myntra-ads.md`.
