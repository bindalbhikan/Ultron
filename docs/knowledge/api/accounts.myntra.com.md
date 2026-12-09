# API calls seen on `accounts.myntra.com`

What each call is for, and what is safe to do with it, is in
the portal's page in `docs/knowledge/`. Calls that change something (POST / PUT that
save, approve, raise or push) are never made by the agent without the owner's approval.

<!-- AUTO:catalogue -->
Generated 09 Dec 2026 by `scripts/knowledge/learn_netcap.py` from netcap-tab-2026-12-09T12-05-21-455Z.json. Names only, no values.

### `GET /_next/data/7GGShL7ev-20tIwMRiOAF/emaillogin.json`

- seen 1x, status 200, from page `/login`
- query: `cidx`, `pageRequested`
- answer: `{pageProps: {errorMessage, cidx, state, appName, showBackIcon, showSignUp, signUpLabel, disclaimerList: […]}, __N_SSP}`
- in the code: not used yet

### `POST /emaillogin`

- seen 1x, status 200, from page `/emaillogin`
- query: `cidx`, `pageRequested`
- body: `{email, password, cidx, state}`
- answer: `{status, body: {clientSide, redirectUrl}}`
- in the code: not used yet

### `POST /logout`

- seen 1x, status 200, from page `/welcome`
- query: `cidx`, `pageRequested`
- answer: `{status, redirectUrl}`
- in the code: `myntra.py`
<!-- /AUTO:catalogue -->

## Notes (by hand)

- Myntra sign-in for the ads portal (Mint Advantage); the whole flow is in `docs/knowledge/myntra-ads.md` (Login).
- `POST /logout` signs the ads login out: never called by a bot.
