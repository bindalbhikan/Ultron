#!/usr/bin/env python
"""Save the Myntra Ads login for the myntra-ads bot.

    python scripts/myntra/myntra_ads_session.py          scripts/myntra/ads.txt, else the clipboard
    python scripts/myntra/myntra_ads_session.py FILE     the login from FILE

How to get the login (Myntra refuses a bot's own sign-in, so the owner signs in once):
  1. In Chrome, sign in on https://advertising.myntra.com with the ads account.
  2. F12 > Network > reload > click any spectrum-advertising-api.myntra.com request > Headers.
  3. Copy the request headers (or just the "cookie" value) into scripts/myntra/ads.txt (git-ignored) or the clipboard.
  4. Run the command, then delete ads.txt (it holds a live login).

Only the ads cookies (erp.at, erp.rt, session, _xsrf) are kept. They are checked against the ads API (the boot call
must list ad accounts), then saved on the Telegram worker (KV myntra_ads_session; DASHBOARD_URL / DASHBOARD_TOKEN from
.env) and in myntra_session_ads.json here (git-ignored). Each bot run renews them, so the login stays alive while the
bot runs daily (30 days from the last use).
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def clipboard() -> str:
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
                           capture_output=True, text=True, timeout=20)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def main(argv: list[str]) -> int:
    from dotenv import dotenv_values
    for k, v in dotenv_values(ROOT / ".env").items():
        os.environ.setdefault(k, v or "")
    from ultron.workings.portals import myntra_ads as ma

    drop = ROOT / "scripts" / "myntra" / "ads.txt"
    if argv:
        text, where = Path(argv[0]).read_text(encoding="utf-8"), argv[0]
    elif drop.is_file():
        text, where = drop.read_text(encoding="utf-8"), str(drop)
    else:
        text, where = clipboard(), "the clipboard"
    cookies = ma.parse_cookies(text)
    if not cookies.get("erp.at") and not cookies.get("session"):
        print(f"No Myntra Ads login cookies (erp.at / session) in {where}.")
        return 1
    ads = ma.MyntraAds(cookies)
    try:
        accounts = ads.boot()
    except ma.SessionExpired as exc:
        print(f"Myntra did not accept this login: {exc}")
        return 1
    names = [ads.details(a).name or a.ad_account for a in accounts]
    now = ads.cookies()
    (ROOT / "myntra_session_ads.json").write_text(json.dumps(
        {"savedAt": datetime.now().isoformat(timespec="seconds"), "source": "owner",
         "cookie": "; ".join(f"{k}={v}" for k, v in now.items())}), encoding="utf-8")
    saved = ma.save_session(now, source="owner")
    print(f"Myntra Ads login OK: {len(accounts)} ad account(s): {', '.join(names)}")
    print("Saved on the worker." if saved else "NOT saved on the worker (DASHBOARD_URL / DASHBOARD_TOKEN, or the worker "
          "is not deployed yet): only myntra_session_ads.json here.")
    return 0 if saved else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
